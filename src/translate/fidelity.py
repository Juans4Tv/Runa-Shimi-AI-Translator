"""Motor híbrido mejorado - Fase 8/11 (fidelidad, trazabilidad, RAG en resolución).

Extiende HybridTranslator SIN modificar sus índices, añadiendo:
1. Análisis morfológico completo por token (raíz + morfemas con categoría).
2. Resolución de tokens: diccionario exacto -> morfología -> RAG (participa en
   resolución, no solo evidencia) -> sin evidencia (conservador).
3. Composición de frases con patrones DOCUMENTADOS (RK/Gramática Yunga):
   - kichwa [ADJ NOUN] -> español [NOUN ADJ]  (Yunga p40)
   - kichwa [NUM NOUN] -> español [NUM NOUN]  (Yunga p74)
4. Puntuación de confianza y traza de evidencia por token/frase.
5. Nunca inventa: si no hay evidencia, devuelve el token tal cual y lo marca.

Provenance: solo kichwa_ecuador; nunca caquiona/yanacona/sintetico.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field

import torch

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent.parent
for p in ("src/translate", "src/rag", "src/analyzer"):
    sys.path.insert(0, str(ROOT / p))

import hybrid as hybrid_mod  # noqa: E402

# Patrones documentados: (secuencia de POS detectada, orden en kichwa, regla, evidencia)
COMPOSE_RULES = {
    ("adj", "s"): ("invertir", "P_compose_adj_noun", "Yunga p40 (sumak hatun wasi = casa bonita grande)"),
    ("num", "s"): ("mismo", "P_compose_num_noun", "Yunga p74 (Ishkay wasi = Dos casas)"),
}

# Preposiciones de caso documentadas (RK p23): sufijo -> preposición
CASE_PREP = {"man": "hacia", "manta": "de", "pi": "en", "wan": "con", "pak": "para",
             "kama": "hasta", "pura": "entre", "rayku": "por", "shina": "como", "pa": "de"}
CASE_SUFS = set(CASE_PREP)


@dataclass
class TokenTrace:
    token: str
    resolved: bool
    confidence: float
    target: str = ""
    method: str = "sin_evidencia"          # diccionario_exacto | morfologia | rag | sin_evidencia
    found_words: list = field(default_factory=list)
    morphemes: list = field(default_factory=list)   # [(sufijo, categoría, significado)]
    rules_applied: list = field(default_factory=list)
    rag_evidence: list = field(default_factory=list)  # [doc_id]
    unsupported: bool = False


class FidelityEngine(hybrid_mod.HybridTranslator):
    def __init__(self, retriever=None):
        if retriever is None:
            import retriever as retriever_mod
            retriever = retriever_mod.load()
        super().__init__(retriever)

    @staticmethod
    def _overlap(tok: str, head: str) -> bool:
        """Coincidencia conservadora: prefijo u superposición clara."""
        if tok in head or head in tok:
            return True
        common = 0
        for i in range(min(len(tok), len(head))):
            if tok[i] == head[i]:
                common += 1
            else:
                break
        return common >= 4

    # ---- resolución de token kichwa -----------------------------------------
    def _resolve_kch(self, tok: str, prefer_verb: bool = False) -> TokenTrace:
        t = TokenTrace(token=tok, resolved=False, confidence=0.2)
        if tok in self.k2c_head:
            entries = self.k2c_head[tok]
            if prefer_verb:
                entries = [r for r in entries if "v" in (r.get("pos") or "")] or entries
            t.resolved = True
            t.target = self._clean_gloss(self._resolve_clean([r["gloss"] for r in entries]))
            t.confidence = 1.0
            t.method = "diccionario_exacto"
            t.found_words = [tok]
            return t
        root, suf = self.morph.segment(tok)
        stem = self._stem2(root)
        if stem and stem in self.k2c_stem:
            entries = self.k2c_stem[stem]
            if prefer_verb:
                entries = [r for r in entries if "v" in (r.get("pos") or "")] or entries
            t.resolved = True
            t.target = self._clean_gloss(self._resolve_clean([r["gloss"] for r in entries]))
            t.confidence = 0.8
            t.method = "morfologia"
            t.found_words = [stem]
            t.morphemes = list(self.morph_suffixes(tok))
            t.rules_applied = ["morfologia_segmentacion"]
            # preposición de caso (RK p23), desiderativo -naya (Yunga p81) o cortesía -pay
            for m, _ in t.morphemes:
                if m in CASE_PREP:
                    t.target = self._apply_case(t.target, t.morphemes)
                    break
                if m == "naya":
                    t.target = f"ganas de {FidelityEngine._short(t.target)}"
                    t.rules_applied.append("desiderativo_naya")
                    break
            if any(m == "pay" for m, _ in t.morphemes):
                t.target = f"{t.target} por favor"
                t.rules_applied.append("cortesia_pay")
            return t
        # RAG participa en la resolución (conservador: solo prefijo/superposición clara)
        if self.retriever is not None:
            for hit in self.retriever.retrieve(tok, k=6):
                if hit["kind"] not in ("diccionario_k2c", "diccionario_c2k"):
                    continue
                head = hit["headword"].lower()
                if hit["score"] > 0.32 and self._overlap(tok, head):
                    t.resolved = True
                    t.target = self._clean_gloss(self._gloss_from_hit(hit, tok))
                    t.confidence = 0.6
                    t.method = "rag"
                    t.rag_evidence = [hit["doc_id"]]
                    t.rules_applied = ["rag_resolucion"]
                    return t
        t.unsupported = True
        t.target = tok  # conservador: no inventar
        return t

    def _gloss_from_hit(self, hit: dict, tok: str) -> str:
        # usa la entrada del diccionario recuperada (k2c: glosa; c2k: traducción kichwa)
        import re
        m = re.match(r"KICHWA (\S+): (.+)", hit["text"])
        if m:
            return m.group(2)[:60]
        m2 = re.match(r"ESPAÑOL (\S+): (.+)", hit["text"])
        if m2:
            return m2.group(2)[:60]
        return tok

    def morph_suffixes(self, tok: str):
        root, _ = self.morph.segment(tok)
        # re-segmentar para obtener la cadena de morfemas con categorías
        return self.morph._segment_trials(tok)[0][1] if root else []

    # ---- composición de frase kichwa->es ------------------------------------
    @staticmethod
    def _clean_gloss(target: str) -> str:
        """Limpia glosas del diccionario: quita marcas POS/regionales iniciales
        (requieren punto: 's.', 'amz.', 'co.', ...) y oraciones kichwa incrustadas."""
        import re
        t = target.strip()
        t = re.sub(r"^((?:s|adj|adv|v|num|interj|con|det|pr|prep|conj|excl|pron|sn|snc|sncs|sc|amz|az|bo|chi|co|gua|im|lo|na)[.,]\s*)+", "", t)
        t = re.sub(r"\.\s*[A-Za-zñÑ].*$", ".", t)  # conservar solo la primera oración
        t = re.sub(r"\s+", " ", t).strip(" .,;")
        return t

    @staticmethod
    def _short(target: str) -> str:
        """Primer sentido de la glosa (evita definiciones largas en composición).
        No se fuerza concordancia de género en español: sería inventar una regla
        no documentada en el corpus."""
        import re
        t = FidelityEngine._clean_gloss(target)
        return re.split(r"[,;]", t)[0].strip()

    def _stem2(self, root: str) -> str | None:
        """Si la raíz no está indexada, probar raíz de infinitivo (-y) o -na."""
        if root in self.k2c_head or root in self.k2c_stem:
            return root
        for suf in ("y", "na"):
            if root.endswith(suf) and len(root) > 3 and root[:-len(suf)] in self.k2c_stem:
                return root[:-len(suf)]
        return None

    @staticmethod
    def _apply_case(target: str, morphemes: list) -> str:
        """Incorpora la preposición de un sufijo de caso documentado (RK p23)."""
        for suf, _ in morphemes:
            if suf in CASE_PREP:
                head = FidelityEngine._short(target)
                return f"{CASE_PREP[suf]} {head}"
        return target

    def _compose_kch(self, traces: list[TokenTrace]) -> tuple[str, list[str]]:
        # token único: mantener la glosa completa (no truncar)
        if len(traces) == 1:
            return traces[0].target, []
        glosses = [self._short(t.target) for t in traces]
        if len(traces) == 2:
            pos = [self._pos_of(t.token) for t in traces]
            key = tuple(pos)
            if key in COMPOSE_RULES:
                order, rule, ev = COMPOSE_RULES[key]
                if order == "invertir":
                    return f"{glosses[1]} {glosses[0]}", [rule]
                return f"{glosses[0]} {glosses[1]}", [rule]
        return " ".join(glosses), []

    def _pos_of(self, tok: str) -> str | None:
        if tok in self.k2c_head:
            pos = self.k2c_head[tok][0].get("pos") or ""
        else:
            root, _ = self.morph.segment(tok)
            entries = self.k2c_head.get(root) or self.k2c_stem.get(root)
            pos = entries[0].get("pos") or "" if entries else ""
        if "adj" in pos:
            return "adj"
        if pos.startswith("s.") or "s." in pos:
            return "s"
        if "num" in pos:
            return "num"
        return None

    # ---- construcciones documentadas -----------------------------------------
    @staticmethod
    def _niy_person(form: str) -> str:
        form = form.lower().strip(".,;")
        if form.startswith("ninkichik"):
            return "quieren"
        if form.startswith("nirkani"):
            return "quería"
        if form.startswith("nisha"):
            return "querré"
        if form.startswith("ninki"):
            return "quieres"
        if form.startswith("nini"):
            return "quiero"
        if form.startswith("nin"):
            return "quiere"
        return "querer"

    def _try_constructions(self, toks: list[str]) -> dict | None:
        """Construcciones documentadas:
        - X-sha + niy (querer/desear)  RK p231
        - X-y-ta + usha (poder/ser capaz)  RK p230
        Devuelve {tgt, reglas, confianza, cubre_indices} o None."""
        for i in range(len(toks) - 1):
            a, b = toks[i], toks[i + 1]
            # -sha + niy
            if (a.endswith("sha") or a.endswith("-sha")) and b.startswith("ni"):
                x = a.rstrip("-").replace("-sha", "").replace("sha", "").rstrip("-")
                if x:
                    xr = self._resolve_kch(x, prefer_verb=True)
                    if xr.resolved:
                        return {"tgt": f"{self._niy_person(b)} {FidelityEngine._short(xr.target)}",
                                "reglas": ["P_construccion_sha_niy"],
                                "confianza": 0.8, "cubre": {i, i + 1}}
            # -y-ta + usha
            if a.endswith("y-ta") and b.startswith("usha"):
                x = a[: -len("y-ta")].rstrip("-")
                if x:
                    xr = self._resolve_kch(x, prefer_verb=True)
                    if xr.resolved:
                        return {"tgt": f"poder {FidelityEngine._short(xr.target)}",
                                "reglas": ["P_construccion_yta_usha"],
                                "confianza": 0.8, "cubre": {i, i + 1}}
        return None

    # ---- traducción kch->es con traza ---------------------------------------
    def translate_kch_es_traced(self, text: str) -> dict:
        q = hybrid_mod.norm(text)
        # 0) prioridad de expresión completa documentada (headwords multi-palabra)
        if q in self.k2c_head:
            entries = self.k2c_head[q]
            tgt = self._clean_gloss(self._resolve_clean([r["gloss"] for r in entries]))
            tr = TokenTrace(token=q, resolved=True, confidence=1.0, target=tgt,
                            method="expresion", found_words=[q], rules_applied=["expresion_documentada"])
            return {"src": text, "tgt": tgt, "direction": "kch_es",
                    "confidence": 1.0, "provenance": "kichwa_ecuador",
                    "compatible_caquiona": "unknown",
                    "trace": {"tokens": [tr.__dict__], "reglas_composicion": ["expresion_documentada"],
                              "unsupported_parts": []}}
        toks = q.split()
        traces = [self._resolve_kch(t) for t in toks]
        cons = self._try_constructions(toks)
        if cons:
            # marca los tokens cubiertos por la construcción (resueltos, no unsupported)
            for j in cons["cubre"]:
                traces[j].resolved = True
                traces[j].method = "construccion"
                traces[j].unsupported = False
                traces[j].confidence = max(traces[j].confidence, 0.8)
                traces[j].rules_applied = cons["reglas"]
            tgt = cons["tgt"]
            reglas = cons["reglas"]
            conf = cons["confianza"]
        else:
            tgt, reglas = self._compose_kch(traces)
            conf = sum(t.confidence for t in traces) / max(len(traces), 1)
        unsupported = [t.token for t in traces if t.unsupported]
        return {
            "src": text, "tgt": tgt, "direction": "kch_es",
            "confidence": round(conf, 2), "provenance": "kichwa_ecuador",
            "compatible_caquiona": "unknown",
            "trace": {
                "tokens": [t.__dict__ for t in traces],
                "reglas_composicion": reglas,
                "unsupported_parts": unsupported,
            },
        }

    # ---- traducción es->kch con traza ---------------------------------------
    def translate_es_kch_traced(self, text: str) -> dict:
        q = hybrid_mod.norm(text)
        if q in self.c2k_head:
            entries = self.c2k_head[q]
            tgt = self._clean_gloss(self._resolve_clean([", ".join(r["translations_kichwa"]) for r in entries]))
            tr = TokenTrace(token=q, resolved=True, confidence=1.0, target=tgt,
                            method="expresion", found_words=[q], rules_applied=["expresion_documentada"])
            return {"src": text, "tgt": tgt, "direction": "es_kch",
                    "confidence": 1.0, "provenance": "kichwa_ecuador",
                    "compatible_caquiona": "unknown",
                    "trace": {"tokens": [tr.__dict__], "reglas_composicion": ["expresion_documentada"],
                              "unsupported_parts": []}}
        traces = []
        for t in q.split():
            tr = self._resolve_es(t)
            traces.append(tr)
        tgt = " ".join(tr.target for tr in traces)
        conf = sum(tr.confidence for tr in traces) / max(len(traces), 1)
        unsupported = [tr.token for tr in traces if tr.unsupported]
        return {
            "src": text, "tgt": tgt, "direction": "es_kch",
            "confidence": round(conf, 2), "provenance": "kichwa_ecuador",
            "compatible_caquiona": "unknown",
            "trace": {"tokens": [t.__dict__ for t in traces],
                      "reglas_composicion": [], "unsupported_parts": unsupported},
        }

    @staticmethod
    def _es_candidates(tok: str) -> list[str]:
        """Candidatos de lema español conservadores (sin inventar reglas nuevas):
        quitar plural/género y probar infinitivos -ar/-er/-ir."""
        cands = [tok]
        t = tok
        for suf in ("es", "as", "os", "s", "a", "o"):
            if len(t) - len(suf) >= 3 and t.endswith(suf):
                cands.append(t[:-len(suf)])
        if len(t) >= 3 and t.endswith(("a", "e", "o")):
            cands.append(t + "r")          # baila -> bailar, come -> comer
            cands.append(t[:-1] + "ir")    # baila -> bailir (fallback, sin garantía)
        if len(t) >= 4 and t.endswith(("an", "en", "on")):
            cands.append(t[:-1] + "r")     # bailan -> bailar
        out = []
        for c in cands:
            if c not in out:
                out.append(c)
        return out

    def _resolve_es(self, tok: str) -> TokenTrace:
        t = TokenTrace(token=tok, resolved=False, confidence=0.2)
        for cand in self._es_candidates(tok):
            if cand in self.es2kch:
                t.resolved = True
                t.target = self._clean_gloss(self._resolve_clean(self.es2kch[cand]))
                t.confidence = 1.0
                t.method = "diccionario_exacto"
                t.found_words = [cand]
                return t
            if cand in self.c2k_head:
                t.resolved = True
                t.target = self._clean_gloss(self._resolve_clean([", ".join(r["translations_kichwa"]) for r in self.c2k_head[cand]]))
                t.confidence = 0.95
                t.method = "diccionario_exacto"
                t.found_words = [cand]
                return t
        if self.retriever is not None:
            for cand in self._es_candidates(tok):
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

    def translate_traced(self, text: str, direction: str) -> dict:
        if direction == "kch_es":
            r = self.translate_kch_es_traced(text)
        else:
            r = self.translate_es_kch_traced(text)
        return self._summarize(r)

    @staticmethod
    def _summarize(r: dict) -> dict:
        """Interfaz de salida: traducción, confianza, evidencia, método, unsupported."""
        tokens = r["trace"]["tokens"]
        methods = {t["method"] for t in tokens}
        unsup = r["trace"]["unsupported_parts"]
        if any(t["method"] == "expresion" for t in tokens):
            metodo = "expresion"
        elif any(t["method"] == "construccion" for t in tokens):
            metodo = "composicion"
        elif all(t["method"] in ("diccionario_exacto", "expresion") for t in tokens):
            metodo = "lexico"
        elif any(t["method"] == "morfologia" for t in tokens):
            metodo = "morfologia"
        elif "rag" in methods:
            metodo = "rag"
        else:
            metodo = "sin_evidencia"
        n_tok = len(tokens) or 1
        backed = sum(1 for t in tokens if not t["unsupported"])
        pct = backed / n_tok
        evidencia = "alta" if pct >= 0.9 else ("media" if pct >= 0.7 else "baja")
        r["evidencia"] = evidencia
        r["metodo"] = metodo
        r["porcentaje_respaldado"] = round(pct * 100, 1)
        r["unsupported"] = unsup
        return r
