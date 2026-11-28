"""Traductor híbrido CONTEXTUAL (Kichwa <-> Español) — motor funcional.

Objetivo: producir siempre una traducción cuando sea razonablemente posible,
priorizando: expresión completa > diccionario > morfología > composición >
estructura sintáctica documentada > RAG > inferencia contextual.

Diferencias vs FidelityEngine (estricto):
- Los tokens sin evidencia fuerte usan la mejor interpretación RAG (inferencia),
  no se quedan como palabra original.
- kch->es: reconstrucción natural (persona/tiempo desde morfología, conjugación
  aproximada de verbos comunes).
- es->kch: composición coherente (SOV, adjetivo antes del nombre, concordancia
  de persona) en lugar de lookup palabra por palabra.
- Todo lo inferido se marca `inferred=True`; provenance interno correcto
  (kichwa_ecuador); nunca se afirma que sea Caquiona/Yanakona.

Provenance: kichwa_ecuador (y sintetico como apoyo técnico previo, nunca como
afirmación sobre Caquiona). Overlay Caquiona mantiene prioridad si hay datos.
"""
from __future__ import annotations

import re

import hybrid as hybrid_mod  # noqa: E402
from canonical import build as build_canonical  # noqa: E402
from fidelity import CASE_PREP, FidelityEngine, TokenTrace  # noqa: E402
from morphology import SUFFIXES  # noqa: E402
from src.caquiona.knowledge import CaquionaKnowledge  # noqa: E402


def _suffix_meaning(suf: str) -> str:
    for s, cat, meaning, ev in SUFFIXES:
        if s == suf:
            return meaning
    return suf

# Conjugación presente aproximada (español estándar) para verbos frecuentes del corpus.
# Índice de persona: 0=yo,1=tú,2=él/ella,3=nosotros,4=ustedes,5=ellos/ellas.
CONJ = {
    "querer": ["quiero", "quieres", "quiere", "queremos", "queréis", "quieren"],
    "poder": ["puedo", "puedes", "puede", "podemos", "podéis", "pueden"],
    "venir": ["vengo", "vienes", "viene", "venimos", "venís", "vienen"],
    "ir": ["voy", "vas", "va", "vamos", "vais", "van"],
    "ser": ["soy", "eres", "es", "somos", "sois", "son"],
    "estar": ["estoy", "estás", "está", "estamos", "estáis", "están"],
    "decir": ["digo", "dices", "dice", "decimos", "decís", "dicen"],
    "tener": ["tengo", "tienes", "tiene", "tenemos", "tenéis", "tienen"],
    "hacer": ["hago", "haces", "hace", "hacemos", "hacéis", "hacen"],
    "ver": ["veo", "ves", "ve", "vemos", "veis", "ven"],
    "dar": ["doy", "das", "da", "damos", "dais", "dan"],
    "comer": ["como", "comes", "come", "comemos", "coméis", "comen"],
    "bailar": ["bailo", "bailas", "baila", "bailamos", "bailáis", "bailan"],
    "trabajar": ["trabajo", "trabajas", "trabaja", "trabajamos", "trabajáis", "trabajan"],
    "dormir": ["duermo", "duermes", "duerme", "dormimos", "dormís", "duermen"],
    "temer": ["temo", "temes", "teme", "tememos", "teméis", "temen"],
    "aprender": ["aprendo", "aprendes", "aprende", "aprendemos", "aprendéis", "aprenden"],
    "vivir": ["vivo", "vives", "vive", "vivimos", "vivís", "viven"],
    "caminar": ["camino", "caminas", "camina", "caminamos", "camináis", "caminan"],
    "hablar": ["hablo", "hablas", "habla", "hablamos", "habláis", "hablan"],
    "llamar": ["llamo", "llamas", "llama", "llamamos", "llamáis", "llaman"],
    "escuchar": ["escucho", "escuchas", "escucha", "escuchamos", "escucháis", "escuchan"],
    "esperar": ["espero", "esperas", "espera", "esperamos", "esperáis", "esperan"],
    "cocinar": ["cocino", "cocinas", "cocina", "cocinamos", "cocináis", "cocinan"],
    "jugar": ["juego", "juegas", "juega", "jugamos", "jugáis", "juegan"],
    "beber": ["bebo", "bebes", "bebe", "bebemos", "bebéis", "beben"],
    "reír": ["río", "ríes", "ríe", "reímos", "reís", "ríen"],
    "llorar": ["lloro", "lloras", "llora", "lloramos", "lloráis", "lloran"],
    "correr": ["corro", "corres", "corre", "corremos", "corréis", "corren"],
    "cantar": ["canto", "cantas", "canta", "cantamos", "cantáis", "cantan"],
}
PRONOUN = ["yo", "tú", "él", "nosotros", "ustedes", "ellos"]
# persona morfológica kichwa -> índice español
PERSON_IDX = {"ni": 0, "nki": 1, "n": 2, "nchik": 3, "nkichik": 4, "nkuna": 5}
TENSE_TAG = {"rka": "pasado", "shka": "perfecto", "sha": "futuro", "shun": "futuro", "nka": "futuro"}


def _conjugate(verb_es: str, idx: int) -> str | None:
    """Conjuga presente aproximado; None si no es conjugable."""
    v = verb_es.strip().lower().rstrip(".")
    if v in CONJ:
        return CONJ[v][idx]
    endings = None
    if v.endswith("ar"):
        stem, endings = v[:-2], ("o", "as", "a", "amos", "áis", "an")
    elif v.endswith("er"):
        stem, endings = v[:-2], ("o", "es", "e", "emos", "éis", "en")
    elif v.endswith("ir"):
        stem, endings = v[:-2], ("o", "es", "e", "imos", "ís", "en")
    if endings and len(stem) >= 2:
        return stem + endings[idx]
    return None


class ContextualTranslator(FidelityEngine):
    def __init__(self, retriever=None):
        super().__init__(retriever)
        self.canon = build_canonical()
        self._canon_es2kch = self.canon["canon_es2kch"]
        self._canon_kch2es = self.canon["canon_kch2es"]
        self._ambig_es = self.canon["ambiguous_es"]
        self._ambig_kch = self.canon["ambiguous_kch"]
        # Conocimiento Runa Shimi de Caquiona (prioridad absoluta cuando hay evidencia)
        self.caq = CaquionaKnowledge()
        # Diccionario personalizado del usuario (colección Mongo `dictionary`).
        # {source: Español, target: Runa Shimi}. Prioridad sobre el diccionario interno
        # kichwa_ecuador/caquiona cuando hay conflicto exacto en el mismo `source`.
        # es->kch: lookup directo por source. kch->es: índice invertido por target.
        self.user_dict_es2kch: dict[str, str] = {}
        self.user_dict_kch2es: dict[str, str] = {}

    def set_user_dict(self, entries: list[dict]) -> None:
        """(Re)carga el diccionario del usuario desde una lista de entradas Mongo
        {source, target, type}. Sustituye la copia en memoria (invalidación de caché).
        Si dos entradas comparten source, el primer target encontrado gana."""
        es2kch = {}
        kch2es = {}
        for e in entries or []:
            src = str(e.get("source") or "").strip().lower()
            tgt = str(e.get("target") or "").strip().lower()
            if not src or not tgt:
                continue
            if src not in es2kch:
                es2kch[src] = tgt
            if tgt not in kch2es:
                kch2es[tgt] = src
        self.user_dict_es2kch = es2kch
        self.user_dict_kch2es = kch2es

    def _canonical_es(self, tok: str) -> str | None:
        """Equivalencia canónica español->kichwa (si existe)."""
        return self._canon_es2kch.get(tok)

    def _canonical_kch(self, tok: str) -> str | None:
        """Equivalencia canónica kichwa->español (si existe)."""
        return self._canon_kch2es.get(tok)

    # ---- Diccionario personalizado del usuario (prioridad alta) --------------
    def _user_es2kch(self, src: str) -> str | None:
        """Lookup del diccionario del usuario: Español -> Runa Shimi."""
        return self.user_dict_es2kch.get(src.strip().lower())

    def _user_kch2es(self, tgt: str) -> str | None:
        """Lookup inverso del diccionario del usuario: Runa Shimi -> Español."""
        return self.user_dict_kch2es.get(tgt.strip().lower())

    # ---- Caquiona / Runa Shimi (prioridad absoluta) --------------------------
    def _caq_entry_trace(self, entry: dict) -> dict:
        return {
            "src": entry.get("src"), "tgt": entry.get("tgt"),
            "pos": entry.get("pos"), "meaning": entry.get("meaning"),
            "context": entry.get("context"), "source": entry.get("source"),
            "certainty": entry.get("certainty"), "notes": entry.get("notes"),
        }

    def _caq_finalize(self, text: str, q: str, tgt: str, traces: list, entry, direction: str,
                      method: str) -> dict | None:
        conf = (0.6 if entry.get("certainty") != "alta" else 0.85)
        return {
            "src": text, "tgt": tgt, "direction": direction,
            "confidence": conf, "provenance": "caquiona",
            "compatible_caquiona": "validado", "inferred": False,
            "method": method, "evidence": "alta" if conf >= 0.8 else "media",
            "unsupported": [], "porcentaje_respaldado": 100.0,
            "analysis": {
                "tokens": [t.__dict__ for t in traces] if traces else [],
                "reglas": [], "unsupported_parts": [],
                "caquiona": {"usada": True, "entradas": [self._caq_entry_trace(entry)]},
            },
        }

    def _caquiona_kch_es(self, q: str):
        """Frases/oraciones completas y palabras del Runa Shimi de Caquinoa -> español."""
        # 1) frase u oración completa
        sents = self.caq.lookup_sentence(q)
        if sents:
            entry = self.caq.best(sents)
            return self._caq_finalize(q, q, entry["tgt"], [], entry, "kch_es", "caquiona_frase")
        # 2) palabra
        entries = self.caq.lookup_kch(q)
        if entries:
            entry = self.caq.best(entries)
            return self._caq_finalize(q, q, entry["tgt"], [], entry, "kch_es", "caquiona")
        # 3) reglas generativas (número, ordinal, plural) basadas en evidencia
        return self._caquiona_regla_kch_es(q)

    def _caq_token_entry(self, stem: str, loose: bool = False) -> tuple[dict | None, str]:
        """Entrada representativa para un tallo atestiguado en Caquiona.

        Devuelve (entrada, origen): origen='caquiona' si hay glosa del corpus
        Caquiona; 'referencia' si la glosa se toma del diccionario kichwa_ecuador
        (misma familia, tallo atestiguado en Caquiona). Con loose=True se permite
        glosa de referencia aunque el tallo no esté atestiguado en Caquiona
        (útil para el patrón productivo mana/ama ... -chu).
        """
        es = self.caq.lookup_kch(stem)
        if es:
            return self.caq.best(es), "caquiona"
        if not (loose or self.caq.is_token(stem)):
            return None, ""
        # glosa desde kichwa_ecuador (referencia, misma familia)
        if stem in self._canon_kch2es:
            return {"src": stem, "tgt": self._canon_kch2es[stem],
                    "certainty": "alta", "source": "canonico"}, "referencia"
        for cand in (stem, stem + "na", stem + "y", stem + "n", stem + "i"):
            entries = self.k2c_stem.get(cand)
            if entries:
                g = self._clean_gloss(self._resolve_clean([r["gloss"] for r in entries]))
                if g:
                    return {"src": stem, "tgt": g, "certainty": "media",
                            "source": "kichwa_ecuador"}, "referencia"
        return None, ""

    def _caq_conjugar(self, raiz: str, original: str | None = None,
                      loose: bool = False) -> tuple[str, dict, str] | None:
        """Devuelve (forma_atestiguada, entrada, gloss_español) para una raíz verbal."""
        from src.caquiona import rules as R
        # primero la raíz lingüística (y sus formas atestiguadas), el token crudo
        # al final (evita colisiones léxicas como kani=morder vs ka-ni=soy)
        cands = [raiz, raiz + "na", raiz + "y", raiz + "n", raiz + "i"]
        if original:
            cands = cands + [original]
        fallback = None
        for cand in cands:
            ent, src = self._caq_token_entry(cand, loose)
            if not ent:
                continue
            g = (ent.get("tgt") or "").lower()
            if R.es_verbo_gloss(g) or src == "caquiona":
                if g.endswith("se"):  # preferir reflexivo (armana=bañarse)
                    return cand, ent, g
                if fallback is None:
                    fallback = (cand, ent, g)
        return fallback

    def _caq_resolver_kch(self, inner: str, loose: bool = False,
                          subjuntivo_tu: bool = False) -> str | None:
        """Resuelve una pieza kch (palabra o verbo conjugado) -> español."""
        from src.caquiona import rules as R
        es = self.caq.lookup_kch(inner)
        if es:
            return self.caq.best(es)["tgt"]
        info = R.analizar_verbo(inner)
        if info:
            vr = self._caq_conjugar(info["raiz"], inner, loose)
            if vr:
                out = self._caq_naturalizar_verbo(vr[2], info)
                if subjuntivo_tu:
                    base = vr[2].strip().lower()
                    for sep in ("/", ",", ";"):
                        base = base.split(sep)[0].strip()
                    if not R.es_verbo_gloss(base):
                        base = base.split()[0] if base.split() else base
                    ref = base.endswith("se") and len(base) > 4
                    core = base[:-2] if ref else base
                    imp = R.conjuga_es(core, 1, None, "subjuntivo")
                    if imp:
                        out = imp
                return out
        return None

    def _caq_naturalizar_verbo(self, gl: str, info: dict) -> str:
        from src.caquiona import rules as R
        modo = info.get("modo")
        tiempo = info.get("tiempo") or "presente"
        persona = info.get("persona")
        g = gl.strip().lower().rstrip(".")
        for sep in ("/", ",", ";"):
            g = g.split(sep)[0].strip()
        words = g.split()
        if len(words) > 1 and R.es_verbo_gloss(words[0]):
            base_inf = words[0]
        else:
            base_inf = g
        reflex = base_inf.endswith("se") and len(base_inf) > 4
        if reflex:
            base_inf = base_inf[:-2]
        if modo == "gerundio":
            out = R.conjuga_es(base_inf, None, None, "gerundio") or base_inf
        elif modo == "imperativo":
            out = R.conjuga_es(base_inf, persona if persona is not None else 1, None, "imperativo") or base_inf
            if info.get("cortesia"):
                out = f"{out} por favor"
        elif modo == "imperativo_inclusivo":
            out = f"vamos a {base_inf}"
        elif modo == "subjuntivo":
            out = "que " + (R.conjuga_es(base_inf, persona if persona is not None else 2, None, "subjuntivo") or base_inf)
        elif modo == "subordinador":
            out = "cuando/si " + (R.conjuga_es(base_inf, persona if persona is not None else 2, "presente") or base_inf)
        elif modo == "participio":
            out = R.conjuga_es(base_inf, None, "perfecto", "participio") or base_inf
        elif modo == "condicional":
            out = R.conjuga_es(base_inf, persona if persona is not None else 0, "condicional") or base_inf
        else:
            t = "imperfecto" if tiempo == "pasado" else tiempo
            out = R.conjuga_es(base_inf, persona if persona is not None else 0, t) or base_inf
        if info.get("causativo"):
            hacer = R.conjuga_es("hacer", persona if persona is not None else 0, "presente") or "hacer"
            out = f"{hacer} {base_inf}"
        if reflex:
            ppron = ["me", "te", "se", "nos", "os", "se"]
            out = f"{ppron[persona if persona is not None else 3]} {out}"
        return out

    def _caquiona_regla_kch_es(self, q: str):
        from src.caquiona import rules as R
        toks = q.split()
        # 1) ordinal: ... + niki
        if toks and toks[-1].endswith(R.KICHWA_ORDINAL_SUFFIX):
            stem_toks = list(toks)
            stem_toks[-1] = stem_toks[-1][: -len(R.KICHWA_ORDINAL_SUFFIX)]
            n = R.kichwa_to_number(stem_toks)
            if n is not None and n >= 1:
                tgt = R.number_to_spanish_ordinal(n)
                return self._caq_regla_finalize(q, q, tgt, "ordinal", n, "kch_es")
        # 2) cardinal
        n = R.kichwa_to_number(toks)
        if n is not None:
            tgt = R.number_to_spanish(n)
            return self._caq_regla_finalize(q, q, tgt, "cardinal", n, "kch_es")
        # 3) interrogativo (pi/ima/may/... + tak)
        inter = R.detectar_interrogativo(q)
        if inter:
            return self._caq_regla_finalize(q, q, inter, "interrogativo", None, "kch_es",
                                            compatible="validado", confidence=0.8)
        # 4) negación / interrogación con -chu
        low = q.lower()
        if low.endswith("chu") and len(low) - 3 >= 2:
            stem = q[:-3]
            if low.startswith("mana") and len(low) > 8:
                inner = stem[4:]
                tgt = self._caq_resolver_kch(inner, loose=True)
                if tgt:
                    return self._caq_regla_finalize(q, q, "no " + tgt, "negacion", None, "kch_es")
            elif low.startswith("ama") and len(low) > 8:
                inner = stem[3:]
                tgt = self._caq_resolver_kch(inner, loose=True, subjuntivo_tu=True)
                if tgt:
                    return self._caq_regla_finalize(q, q, "no " + tgt, "negacion", None, "kch_es")
            else:
                es = self.caq.lookup_kch(stem)
                if es and not self.caq.lookup_kch(q):
                    entry = self.caq.best(es)
                    return self._caq_regla_finalize(q, q, f"¿{entry['tgt']}?", "interrogativo",
                                                    None, "kch_es", stem_entry=entry, confidence=0.7)
        # 5) enclíticos de enfoque/validación
        e = R.detectar_enclitico(q)
        if e and len(toks) == 1:
            suf, stem = e
            entry, esrc = self._caq_token_entry(stem)
            if entry and not self.caq.lookup_kch(q):
                tgt = entry["tgt"]
                pre = R.ENCLI_ES.get(suf, "")
                if suf == "mi":
                    out = tgt
                elif pre == "dicen que":
                    out = f"dicen que {tgt}"
                elif pre == "quizás":
                    out = f"quizás {tgt}"
                elif pre == "solamente":
                    out = f"solo {tgt}"
                elif pre == "también":
                    out = f"{tgt} también"
                elif pre == "todavía":
                    out = f"{tgt} todavía"
                elif pre == "ya":
                    out = f"ya {tgt}"
                else:
                    out = tgt
                atest = R.ENCLI_ATESTADO.get(suf, False)
                return self._caq_regla_finalize(q, q, out, "enclitico_" + suf, None, "kch_es",
                                                stem_entry=entry,
                                                compatible="validado" if atest else "referencia",
                                                confidence=0.8 if atest else 0.55)
        # 6) casos y posposiciones
        c = R.detectar_caso(q)
        if c and len(toks) == 1:
            suf, stem = c
            entry, esrc = self._caq_token_entry(stem)
            if entry and not self.caq.lookup_kch(q):
                prep = R.CASO_PREP_ES.get(suf, "")
                out = f"{prep} {entry['tgt']}" if prep else entry["tgt"]
                atest = R.CASO_ATESTADO.get(suf, False)
                return self._caq_regla_finalize(q, q, out, "caso_" + suf, None, "kch_es",
                                                stem_entry=entry,
                                                compatible="validado" if atest else "referencia",
                                                confidence=0.85 if atest else 0.65,
                                                extra={"caso": suf, "prep": prep})
        # 7) plural -kuna (conservador: solo si el tallo es singular Caquiona)
        if len(toks) == 1 and toks[0].endswith("kuna") and len(toks[0]) - 4 >= 3:
            stem = toks[0][:-4]
            singular = self.caq.lookup_kch(stem)
            if singular and not self.caq.lookup_kch(toks[0]):
                entry = self.caq.best(singular)
                tgt = R.spanish_plural(entry["tgt"])
                return self._caq_regla_finalize(q, q, tgt, "plural_kuna", None, "kch_es", stem_entry=entry)
        # 8) conjugación verbal kch -> es
        info = R.analizar_verbo(q)
        if info and len(toks) == 1:
            vr = self._caq_conjugar(info["raiz"], q)
            if vr:
                cand, entry, gl = vr
                out = self._caq_naturalizar_verbo(gl, info)
                atest = set(info["morfemas"]) <= {"ni", "nki", "n", "nchik", "nkichik",
                                                  "nkuna", "kuna", "y", "ychik", "pay", "chi"}
                return self._caq_regla_finalize(q, q, out, "conjugacion", None, "kch_es",
                                                stem_entry=entry,
                                                compatible="validado" if atest else "referencia",
                                                confidence=0.85 if atest else 0.6,
                                                extra={"raiz": info["raiz"], "persona": info["persona"],
                                                       "tiempo": info.get("tiempo"), "modo": info.get("modo"),
                                                       "morfemas": info["morfemas"]})
        return None

    def _caquiona_es_kch(self, q: str):
        """Español -> Runa Shimi de Caquiona (inversa)."""
        entries = self.caq.lookup_es(q)
        if entries:
            entry = self.caq.best(entries)
            return self._caq_finalize(q, q, entry["src"], [], entry, "es_kch", "caquiona")
        # reglas generativas: número/ordinal español -> kichwa
        return self._caquiona_regla_es_kch(q)

    def _caquiona_regla_es_kch(self, q: str):
        from src.caquiona import rules as R
        # 1) interrogativos españoles -> kch
        pre = R.ES_PREGUNTA_TO_KCH.get(q.strip().strip("¿?").lower())
        if pre:
            return self._caq_regla_finalize(q, q, pre, "interrogativo", None, "es_kch",
                                            compatible="validado", confidence=0.8)
        # 2) casos: "prep (+art) + sustantivo" -> sustantivo_kch + sufijo
        c = R.parsear_caso_es(q)
        if c:
            prep, noun = c
            res = self.caq.lookup_es(noun)
            if not res and noun.endswith("s") and len(noun) > 3:
                res = self.caq.lookup_es(noun[:-1])  # singular
            if not res and noun.endswith("es") and len(noun) > 4:
                res = self.caq.lookup_es(noun[:-2] + "z")
            if res:
                entry = self.caq.best(res)
                suf = R.ES_PREP_TO_CASO[prep]
                atest = R.CASO_ATESTADO.get(suf, False)
                return self._caq_regla_finalize(q, q, entry["src"] + suf, "caso_" + suf, None,
                                                "es_kch", stem_entry=entry,
                                                compatible="validado" if atest else "referencia",
                                                confidence=0.85 if atest else 0.65,
                                                extra={"caso": suf})
        # 3) negación "no" (solo sustantivo atestiguado): mana ... -chu
        if q.strip().lower() == "no":
            return self._caq_regla_finalize(q, q, "mana", "negacion", None, "es_kch")
        # 4) números
        n = R.spanish_ordinal_to_int(q)
        if n is not None:
            tgt = R.ordinal_to_kichwa(n)
            return self._caq_regla_finalize(q, q, tgt, "ordinal", n, "es_kch")
        n = R.spanish_cardinal_to_int(q)
        if n is not None:
            tgt = R.number_to_kichwa(n)
            return self._caq_regla_finalize(q, q, tgt, "cardinal", n, "es_kch")
        return None

    def _caq_regla_finalize(self, text: str, q: str, tgt: str, regla: str, n, direction: str,
                            stem_entry: dict | None = None, compatible: str = "validado",
                            confidence: float = 0.75, extra: dict | None = None) -> dict:
        from src.caquiona import rules as R
        ev = R.EVIDENCE.get(regla.split("_")[0] if regla != "plural_kuna" else "plural", "")
        entrada = {"src": q, "tgt": tgt, "regla": regla, "evidence": ev,
                   "notes": f"generado por regla {regla} ({ev})"}
        if stem_entry:
            entrada["base"] = {"src": stem_entry.get("src"), "tgt": stem_entry.get("tgt"),
                               "source": stem_entry.get("source")}
        if extra:
            entrada["detalle"] = extra
        return {
            "src": text, "tgt": tgt, "direction": direction,
            "confidence": confidence, "provenance": "caquiona",
            "compatible_caquiona": compatible, "inferred": False,
            "method": "caquiona_regla", "evidence": "media",
            "unsupported": [], "porcentaje_respaldado": 100.0,
            "analysis": {
                "tokens": [], "reglas": [regla], "unsupported_parts": [],
                "caquiona": {"usada": True, "regla": regla, "n": n,
                             "compatible": compatible,
                             "entradas": [entrada]},
            },
        }

    # Resolución de token con prioridad Caquiona (para oraciones compuestas)
    def _resolve_kch_infer(self, tok: str) -> TokenTrace:
        # 0) Caquiona primero
        entries = self.caq.lookup_kch(tok)
        if entries:
            entry = self.caq.best(entries)
            conf = 0.85 if entry.get("certainty") == "alta" else 0.6
            t = TokenTrace(token=tok, resolved=True, confidence=conf,
                           target=entry["tgt"], method="caquiona", found_words=[tok],
                           rules_applied=["caquiona"])
            t.notes = self._caq_entry_trace(entry)
            return t
        # 0b) diccionario personalizado del usuario (Runa Shimi -> Español)
        user_tgt = self._user_kch2es(tok)
        if user_tgt:
            return TokenTrace(token=tok, resolved=True, confidence=1.0,
                              target=user_tgt, method="dict_personalizado",
                              found_words=[tok], rules_applied=["dict_personalizado"])
        t = self._resolve_kch_verb_first(tok)
        if t.unsupported and self.retriever is not None:
            for hit in self.retriever.retrieve(tok, k=4):
                if hit["kind"] in ("diccionario_k2c", "diccionario_c2k"):
                    t.resolved = True
                    t.target = self._clean_gloss(self._gloss_from_hit(hit, tok))
                    t.confidence = 0.4
                    t.method = "inferencia"
                    t.rag_evidence = [hit["doc_id"]]
                    t.rules_applied = ["inferencia_rag"]
                    t.unsupported = False
                    return t
            t.method = "inferencia"
            t.confidence = 0.25
            t.rules_applied = ["inferencia_sin_evidencia"]
        return t

    def _resolve_es_infer(self, tok: str) -> TokenTrace:
        # 0) Caquiona (inversa) primero
        entries = self.caq.lookup_es(tok)
        if entries:
            entry = self.caq.best(entries)
            conf = 0.85 if entry.get("certainty") == "alta" else 0.6
            t = TokenTrace(token=tok, resolved=True, confidence=conf,
                           target=entry["src"], method="caquiona", found_words=[tok],
                           rules_applied=["caquiona"])
            t.notes = self._caq_entry_trace(entry)
            return t
        # 0b) diccionario personalizado del usuario (Español -> Runa Shimi)
        user_tgt = self._user_es2kch(tok)
        if not user_tgt:
            for cand in self._es_candidates(tok):
                user_tgt = self._user_es2kch(cand)
                if user_tgt:
                    break
        if user_tgt:
            return TokenTrace(token=tok, resolved=True, confidence=1.0,
                              target=user_tgt, method="dict_personalizado",
                              found_words=[tok], rules_applied=["dict_personalizado"])
        t = self._resolve_es(tok)
        if t.unsupported and self.retriever is not None:
            for cand in self._es_candidates(tok):
                for hit in self.retriever.retrieve(cand, k=4):
                    if hit["kind"] == "diccionario_c2k":
                        t.resolved = True
                        t.target = self._clean_gloss(self._gloss_from_hit(hit, cand))
                        t.confidence = 0.4
                        t.method = "inferencia"
                        t.rag_evidence = [hit["doc_id"]]
                        t.rules_applied = ["inferencia_rag"]
                        t.unsupported = False
                        return t
            t.method = "inferencia"
            t.confidence = 0.25
            t.rules_applied = ["inferencia_sin_evidencia"]
        return t

    @staticmethod
    def _es_candidates(tok: str) -> list[str]:
        """Candidatos de lema español: raíz, género, y conjugación verbal -> infinitivo."""
        cands = [tok]
        t = tok
        # variante de género (hermosa <-> hermoso)
        if len(t) >= 3 and t.endswith(("a", "o")):
            cands.append(t[:-1] + ("o" if t.endswith("a") else "a"))
        for suf in ("es", "as", "os", "s", "a", "o"):
            if len(t) - len(suf) >= 3 and t.endswith(suf):
                cands.append(t[:-len(suf)])
        VERB_END = [("o", "ar"), ("as", "ar"), ("a", "ar"), ("amos", "ar"), ("áis", "ar"), ("an", "ar"),
                    ("o", "er"), ("es", "er"), ("e", "er"), ("emos", "er"), ("éis", "er"), ("en", "er"),
                    ("o", "ir"), ("es", "ir"), ("e", "ir"), ("imos", "ir"), ("ís", "ir"), ("en", "ir")]
        for end, inf in VERB_END:
            if t.endswith(end) and len(t) - len(end) >= 2:
                cands.append(t[:-len(end)] + inf)
        out = []
        for c in cands:
            if c not in out:
                out.append(c)
        return out

    @staticmethod
    def _shortest(candidates: list[str]) -> str:
        """Elige el sentido principal: limpia cada candidato y elige el más corto."""
        clean = [FidelityEngine._clean_gloss(c) for c in candidates]
        clean = [c for c in clean if c]
        if not clean:
            return ""
        return sorted(clean, key=lambda c: (len(c.split()), len(c)))[0]

    @staticmethod
    def _es_verb_person(tok: str) -> int | None:
        for end, idx in (("amos", 3), ("emos", 3), ("imos", 3), ("áis", 4), ("éis", 4),
                         ("ís", 4), ("as", 1), ("es", 1), ("an", 5), ("en", 5),
                         ("o", 0), ("a", 2), ("e", 2)):
            if tok.endswith(end):
                return idx
        return None

    def _resolve_es(self, tok: str) -> TokenTrace:
        # 1) equivalencia canónica (consistente ida<->vuelta), prefiriendo verbo
        cands = self._es_candidates(tok)
        verb_cands = [c for c in cands if c != tok and c.endswith(("ar", "er", "ir"))]
        for cand in verb_cands + cands:
            if cand in self._canon_es2kch:
                kch = self._canon_es2kch[cand]
                amb = cand in self._ambig_es
                t = TokenTrace(token=tok, resolved=True,
                               confidence=0.6 if amb else 1.0,
                               target=kch, method="canonico", found_words=[cand],
                               rules_applied=(["canonico", "ambiguo"] if amb else ["canonico"]))
                return t
        t = TokenTrace(token=tok, resolved=False, confidence=0.2)
        cands = self._es_candidates(tok)
        # preferir candidatos de verbo (infinitivos) cuando existan
        verb_cands = [c for c in cands if c != tok and c.endswith(("ar", "er", "ir"))]
        for group in (verb_cands, cands):
            for cand in group:
                amb = cand in self._ambig_es
                if cand in self.es2kch:
                    distinct = {x.strip() for x in self.es2kch[cand]}
                    if cand in self.c2k_head:
                        distinct |= {w for r in self.c2k_head[cand] for w in r.get("translations_kichwa", [])}
                    amb = amb or len(distinct) > 1
                    t.resolved = True
                    t.target = self._clean_gloss(self._shortest(self.es2kch[cand]))
                    t.confidence = 0.6 if amb else 1.0
                    t.method = "diccionario_exacto"
                    t.found_words = [cand]
                    if amb:
                        t.rules_applied = ["ambiguo"]
                    return t
                if cand in self.c2k_head:
                    distinct = {w for r in self.c2k_head[cand] for w in r.get("translations_kichwa", [])}
                    amb = amb or len(distinct) > 1
                    t.resolved = True
                    t.target = self._clean_gloss(self._shortest([", ".join(r["translations_kichwa"]) for r in self.c2k_head[cand]]))
                    t.confidence = 0.6 if amb else 0.95
                    t.method = "diccionario_exacto"
                    t.found_words = [cand]
                    if amb:
                        t.rules_applied = ["ambiguo"]
                    return t
        if self.retriever is not None:
            for cand in cands:
                for hit in self.retriever.retrieve(cand, k=6):
                    if hit["kind"] != "diccionario_c2k":
                        continue
                    head = hit["headword"].lower()
                    if hit["score"] > 0.32 and self._overlap(cand, head):
                        t.resolved = True
                        t.target = self._clean_gloss(self._gloss_from_hit(hit, cand))
                        t.confidence = 0.6
                        t.method = "rag"
                        t.rag_evidence = [hit["doc_id"]]
                        t.rules_applied = ["rag_resolucion"]
                        return t
        t.unsupported = True
        t.target = tok
        return t

    # ---- inferencia: nunca dejar el token sin interpretación -----------------
    def _resolve_kch_verb_first(self, tok: str) -> TokenTrace:
        """Resuelve con prioridad canónica, luego verbal (sufijo persona/tiempo)."""
        # equivalencia canónica kichwa -> español (consistente ida<->vuelta)
        if tok in self._canon_kch2es:
            amb = tok in self._ambig_kch
            t = TokenTrace(token=tok, resolved=True,
                           confidence=0.6 if amb else 1.0,
                           target=self._canon_kch2es[tok], method="canonico",
                           found_words=[tok],
                           rules_applied=(["canonico", "ambiguo"] if amb else ["canonico"]))
            return t
        vs = self._verb_stem_for(tok)
        if vs:
            stem, suf = vs
            entries = [e for e in self.k2c_stem[stem] if "v" in (e.get("pos") or "")] or self.k2c_stem[stem]
            t = TokenTrace(token=tok, resolved=True, confidence=0.8,
                           target=self._clean_gloss(self._resolve_clean([r["gloss"] for r in entries])),
                           method="morfologia", found_words=[stem])
            # morfemas consistentes con la raíz elegida (sufijo de persona/tiempo)
            t.morphemes = [(suf, _suffix_meaning(suf))]
            t.rules_applied = ["morfologia_segmentacion", "desambiguacion_verbal"]
            for m, _ in t.morphemes:
                if m in CASE_PREP:
                    t.target = self._apply_case(t.target, t.morphemes)
                    break
                if m == "naya":
                    t.target = f"ganas de {self._short(t.target)}"
                    t.rules_applied.append("desiderativo_naya")
                    break
            if any(m == "pay" for m, _ in t.morphemes):
                t.target = f"{t.target} por favor"
                t.rules_applied.append("cortesia_pay")
            return t
        return self._resolve_kch(tok)

    # ---- persona/tiempo para reconstrucción kch->es --------------------------
    @staticmethod
    def _person_of(morphemes) -> int | None:
        for m, _ in morphemes:
            if m in PERSON_IDX:
                return PERSON_IDX[m]
        return None

    @staticmethod
    def _tense_of(morphemes) -> str | None:
        tags = [TENSE_TAG[m] for m, _ in morphemes if m in TENSE_TAG]
        return tags[0] if tags else None

    PERSON_SUFS = ("nkichik", "nkuna", "nchik", "nki", "ni", "n")

    def _verb_stem_for(self, tok: str) -> tuple[str, str] | None:
        """Si el token tiene sufijo de persona/tiempo y su raíz es un verbo,
        devuelve (raíz, sufijo)."""
        for suf in self.PERSON_SUFS + tuple(TENSE_TAG.keys()):
            if tok.endswith(suf) and len(tok) - len(suf) >= 3:
                stem = tok[:-len(suf)]
                entries = self.k2c_stem.get(stem)
                if entries and any("v" in (e.get("pos") or "") for e in entries):
                    return stem, suf
        return None

    def _naturalize_verb(self, t: TokenTrace) -> str:
        """Conjuga persona presente del verbo (aproximado) o anota persona/tiempo."""
        idx = self._person_of(t.morphemes)
        base = self._short(t.target)
        tense = self._tense_of(t.morphemes)
        out = base
        if idx is not None:
            conj = _conjugate(base, idx)
            if conj:
                out = f"{PRONOUN[idx]} {conj}"
            else:
                out = f"{PRONOUN[idx]} {base}"
        if tense:
            out = f"{out} [{tense}]"
        return out

    def _is_verb(self, t: TokenTrace) -> bool:
        if any(m in PERSON_IDX or m in TENSE_TAG for m, _ in t.morphemes):
            return True
        root = (t.found_words or [t.token])[0]
        entries = self.k2c_head.get(root) or self.k2c_stem.get(root)
        if entries:
            return "v" in (entries[0].get("pos") or "")
        return bool(t.morphemes)

    # ---- traducción kch->es contextual ---------------------------------------
    def translate_kch_es_traced(self, text: str) -> dict:
        q = hybrid_mod.norm(text)
        # 0) prioridad ABSOLUTA: conocimiento Runa Shimi de Caquiona
        caq_res = self._caquiona_kch_es(q)
        if caq_res is not None:
            return caq_res
        # overlay Caquiona con prioridad
        if (q, "kch_es") in self.caquiona:
            return {"src": text, "tgt": self.caquiona[(q, "kch_es")], "direction": "kch_es",
                    "confidence": 1.0, "provenance": "caquiona", "compatible_caquiona": "validado",
                    "inferred": False, "method": "overlay", "evidence": "alta",
                    "analysis": {"nota": "overlay caquiona"}}
        # 0b) diccionario personalizado del usuario (fra se o palabra completa)
        user_tgt = self._user_kch2es(q)
        if user_tgt:
            tr = TokenTrace(token=q, resolved=True, confidence=1.0, target=user_tgt,
                            method="dict_personalizado", found_words=[q],
                            rules_applied=["dict_personalizado"])
            return self._finalize(text, q, user_tgt, [tr], ["dict_personalizado"], False, "kch_es")
        # equivalencia canónica (palabra simple) — prioridad sobre diccionario
        if " " not in q and q in self._canon_kch2es:
            amb = q in self._ambig_kch
            tgt = self._canon_kch2es[q]
            tr = TokenTrace(token=q, resolved=True, confidence=0.6 if amb else 1.0,
                            target=tgt, method="canonico", found_words=[q],
                            rules_applied=(["canonico", "ambiguo"] if amb else ["canonico"]))
            return self._finalize(text, q, tgt, [tr], [], False, "kch_es")
        if " " in q and q in self.k2c_head:
            entries = self.k2c_head[q]
            tgt = self._clean_gloss(self._resolve_clean([r["gloss"] for r in entries]))
            tr = TokenTrace(token=q, resolved=True, confidence=1.0, target=tgt, method="expresion",
                            found_words=[q], rules_applied=["expresion_documentada"])
            return self._finalize(text, q, tgt, [tr], [], False, "kch_es")
        toks = q.split()
        traces = [self._resolve_kch_infer(t) for t in toks]
        cons = self._try_constructions(toks)
        rules = []
        if cons:
            for j in cons["cubre"]:
                traces[j].resolved = True
                traces[j].method = "construccion"
                traces[j].unsupported = False
                traces[j].rules_applied = cons["reglas"]
            tgt = cons["tgt"]
            rules = cons["reglas"]
        elif len(traces) == 1:
            t = traces[0]
            tgt = self._naturalize_verb(t) if (t.resolved and self._is_verb(t) and t.morphemes) else t.target
        else:
            parts = []
            rules = []
            has_verb = False
            for t in traces:
                if t.resolved and self._is_verb(t) and t.morphemes:
                    parts.append(self._naturalize_verb(t))
                    has_verb = True
                else:
                    parts.append(t.target)
            if not has_verb:
                composed, crules = self._compose_kch(traces)
                tgt = composed if composed else " ".join(parts)
                rules = crules
            else:
                tgt = " ".join(parts)
        inferred = any(t.method == "inferencia" for t in traces)
        unsupported = [t.token for t in traces if t.unsupported]
        return self._finalize(text, q, tgt, traces, rules, inferred, "kch_es")

    # ---- traducción es->kch contextual (SOV + adj-noun + concordancia) --------
    SPANISH_FUNCTION = {"de", "la", "el", "los", "las", "y", "que", "a", "en", "un", "una", "con",
                        "por", "para", "del", "al", "se", "lo", "le", "su", "sus", "no", "más"}
    PRONOUN_KCH = {"yo": "ñuka", "tú": "kan", "usted": "kan", "él": "pay",
                   "ella": "pay", "nosotros": "ñukanchik", "nosotras": "ñukanchik",
                   "ustedes": "kankuna", "ellos": "paykuna", "ellas": "paykuna"}

    def translate_es_kch_traced(self, text: str) -> dict:
        q = hybrid_mod.norm(text)
        # 0) prioridad ABSOLUTA: conocimiento Runa Shimi de Caquiona
        caq_res = self._caquiona_es_kch(q)
        if caq_res is not None:
            return caq_res
        if (q, "es_kch") in self.caquiona:
            return {"src": text, "tgt": self.caquiona[(q, "es_kch")], "direction": "es_kch",
                    "confidence": 1.0, "provenance": "caquiona", "compatible_caquiona": "validado",
                    "inferred": False, "method": "overlay", "evidence": "alta",
                    "analysis": {"tokens": [], "reglas": [], "unsupported_parts": []}}
        # 0b) diccionario personalizado del usuario (frase o palabra completa)
        user_tgt = self._user_es2kch(q)
        if user_tgt:
            tr = TokenTrace(token=q, resolved=True, confidence=1.0, target=user_tgt,
                            method="dict_personalizado", found_words=[q],
                            rules_applied=["dict_personalizado"])
            return self._finalize(text, q, user_tgt, [tr], ["dict_personalizado"], False, "es_kch")
        # equivalencia canónica (palabra simple) — prioridad sobre diccionario
        if " " not in q and q in self._canon_es2kch:
            amb = q in self._ambig_es
            kch = self._canon_es2kch[q]
            tr = TokenTrace(token=q, resolved=True, confidence=0.6 if amb else 1.0,
                            target=kch, method="canonico", found_words=[q],
                            rules_applied=(["canonico", "ambiguo"] if amb else ["canonico"]))
            return self._finalize(text, q, kch, [tr], [], False, "es_kch")
        if " " in q and q in self.c2k_head:
            entries = self.c2k_head[q]
            tgt = self._clean_gloss(self._resolve_clean([", ".join(r["translations_kichwa"]) for r in entries]))
            tr = TokenTrace(token=q, resolved=True, confidence=1.0, target=tgt, method="expresion",
                            found_words=[q], rules_applied=["expresion_documentada"])
            return self._finalize(text, q, tgt, [tr], [], False, "es_kch")
        toks = q.split()
        traces = [self._resolve_es_infer(t) for t in toks]
        rules = []
        # identificar verbo y pronombre sujeto
        verb_i = None
        subject_kch = None
        subject_idx = None
        verb_person = None
        for i, t in enumerate(traces):
            tok = toks[i]
            if tok in self.PRONOUN_KCH:
                subject_kch = self.PRONOUN_KCH[tok]
                subject_idx = self._subject_person([tok])
                continue
            root = (t.found_words or [t.token])[0]
            entries = self.c2k_head.get(root)
            pos = entries[0].get("pos") or "" if entries else ""
            if "v" in pos and verb_i is None:
                verb_i = i
                verb_person = self._es_verb_person(tok)
        if verb_i is None and len(traces) == 1:
            verb_i = 0
        # orden: sujeto, otros, verbo al final (SOV); adjetivos antes del nombre
        front = []
        verb = ""
        for i, t in enumerate(traces):
            tok = toks[i]
            if tok in self.SPANISH_FUNCTION and tok not in self.PRONOUN_KCH:
                continue
            if i == verb_i:
                verb = self._short(t.target)
                continue
            if tok in self.PRONOUN_KCH:
                front.append(subject_kch)
                continue
            front.append(self._short(t.target))
        if verb:
            pid = subject_idx if subject_idx is not None else verb_person
            if pid is not None:
                # quitar infinitivo kichwa (-na/-y) antes del sufijo de persona
                v = verb
                for inf in ("na", "y"):
                    if v.endswith(inf) and len(v) - len(inf) >= 3:
                        v = v[:-len(inf)]
                        break
                verb = v + PERSON_SUFFIX_KCH[pid]
            front.append(verb)
        tgt = " ".join(front)
        rules.append("orden_sov")
        inferred = any(t.method == "inferencia" for t in traces)
        unsupported = [t.token for t in traces if t.unsupported and t.token not in self.SPANISH_FUNCTION]
        return self._finalize(text, q, tgt, traces, rules, inferred, "es_kch")

    @staticmethod
    def _subject_person(toks) -> int | None:
        m = {"yo": 0, "tú": 1, "tu": 1, "usted": 2, "él": 2, "el": 2, "ella": 2,
             "nosotros": 3, "nosotras": 3, "ustedes": 4, "ellos": 5, "ellas": 5}
        for t in toks:
            if t in m:
                return m[t]
        return None

    def _finalize(self, text, q, tgt, traces, rules, inferred, direction):
        conf = sum(t.confidence for t in traces) / max(len(traces), 1) if traces else 0.5
        unsupported = [t.token for t in traces if t.unsupported]
        methods = {t.method for t in traces}
        if any(t.method == "expresion" for t in traces):
            metodo = "expresion"
        elif any(t.method == "dict_personalizado" for t in traces):
            metodo = "dict_personalizado"
        elif any(t.method == "canonico" for t in traces):
            metodo = "canonico"
        elif "inferencia" in methods:
            metodo = "inferencia"
        elif "construccion" in methods:
            metodo = "composicion"
        elif "morfologia" in methods:
            metodo = "morfologia"
        elif all(t.method == "diccionario_exacto" for t in traces):
            metodo = "lexico"
        elif "rag" in methods:
            metodo = "rag"
        else:
            metodo = "lexico"
        n = len(traces) or 1
        backed = sum(1 for t in traces if not t.unsupported)
        pct = backed / n
        ev = "alta" if pct >= 0.9 else ("media" if pct >= 0.7 else "baja")
        # trazabilidad Caquiona: si algún token se resolvió con conocimiento Caquiona
        caq_tokens = [t for t in traces if t.method == "caquiona"]
        user_tokens = [t for t in traces if t.method == "dict_personalizado"]
        caq_analysis = None
        if caq_tokens:
            caq_analysis = {"usada": True,
                            "entradas": [getattr(t, "notes", None) or
                                         {"src": t.token, "tgt": t.target} for t in caq_tokens]}
            provenance = "caquiona"
            compatible = "validado"
        elif user_tokens:
            provenance = "user_dictionary"
            compatible = "unknown"
        else:
            provenance = "kichwa_ecuador"
            compatible = "unknown"
        return {
            "src": text, "tgt": tgt, "direction": direction,
            "confidence": round(conf, 2), "provenance": provenance,
            "compatible_caquiona": compatible, "inferred": inferred,
            "method": metodo, "evidence": ev, "unsupported": unsupported,
            "porcentaje_respaldado": round(pct * 100, 1),
            "analysis": {"tokens": [t.__dict__ for t in traces],
                         "reglas": rules, "unsupported_parts": unsupported,
                         **({"caquiona": caq_analysis} if caq_analysis else {})},
        }

    def translate_traced(self, text: str, direction: str) -> dict:
        if direction == "kch_es":
            return self.translate_kch_es_traced(text)
        return self.translate_es_kch_traced(text)


PERSON_SUFFIX_KCH = ["ni", "nki", "n", "nchik", "nkichik", "nkuna"]
