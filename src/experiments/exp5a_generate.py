"""Experimento 5A - Generación sintética CONTROLADA (500 frases).

Reglas estrictas:
- provenance="sintetico" en todo; jamás caquiona/yanacona/humano.
- Solo vocabulario/pares/ejemplos/reglas documentados en kichwa_ecuador.
- No se usan las 167 oraciones reales de evaluación (Parte B) como insumo.
- No se modifica el dataset original kichwa_ecuador (solo lectura).

Fenómenos generados (cada uno con regla + evidencia del corpus):
  P1 combos léxicos (adj+nombre)     - Yunga p40 (orden adj-nombre); RK k2c
  P2 plural (-kuna)                   - Yunga p40 (wasi->wasikuna, casas)
  P3 flexión verbal (persona/número)  - Yunga p28 (sufijos persona); p54-58 (paradigmas)
  P4 negación (ama ... -chu)          - RK p34; Yunga p31/79 (ama tushuychu=no bailes)
  P5 interrogativas (-chu / -tak)     - Yunga p44 (mama shamunchu=¿viene mamá?); p76-78
  P6 casos (sufijos de caso)          - RK p23 (-man=hacia, -manta=de, -pi=en, ...)
  P7 numeral + nombre                 - Yunga p74 (Ishkay wasi = Dos casas)

Salida: data/sintetico/synthetic_500.jsonl + _rules.json + _stats.json
"""
from __future__ import annotations

import json
import pathlib
import random
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "data" / "sintetico"
SEED = 42


def load(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def first_es(gloss: str) -> str | None:
    """Primera palabra española limpia de una glosa."""
    g = gloss.split(".")[0].strip()
    g = re.split(r"[;,]", g)[0].strip()
    g = re.sub(r"^((s|adj|adv|v|num|interj|con|det|pr|prep|conj|excl|pron|sn|sc|amz|az|bo|chi|co|gua|im|lo|na)\.?\s*)+", "", g)
    if not re.match(r"^[a-záéíóúüñ]{2,}[a-záéíóúüñ-]*$", g):
        return None
    if any(c in g for c in "?¿¡!()*<>"):
        return None
    return g


def es_trans_map(k2c, skip_words: set) -> dict[str, str]:
    m = {}
    for r in k2c:
        h = r["headword"].lower()
        e = first_es(r.get("gloss", ""))
        if e and h not in skip_words:
            m.setdefault(h, e)
    return m


# Sufijos de caso documentados (RK p23): sufijo -> preposición/glosa española.
CASE_SUFFIXES = [("-man", "hacia"), ("-manta", "de"), ("-pi", "en"), ("-wan", "con"),
                 ("-pak", "para"), ("-kama", "hasta"), ("-pura", "entre"), ("-rayku", "por"),
                 ("-shina", "como"), ("-pa", "de")]

# Nombres con género español conocido (para casos/numerales sin errores de concordancia).
GENDERED_NOUNS = [  # (kichwa, español, género)
    ("wasi", "casa", "f"), ("mayu", "río", "m"), ("ñan", "camino", "m"),
    ("yaku", "agua", "f"), ("llakta", "pueblo", "m"), ("chakra", "chacra", "f"),
    ("urku", "cerro", "m"), ("pampa", "pampa", "f"), ("sisa", "flor", "f"),
    ("kuchu", "rincón", "m"), ("punku", "puerta", "f"), ("kawsay", "vida", "f"),
    ("allpa", "tierra", "f"), ("wawa", "niño", "m"), ("mama", "madre", "f"),
    ("yaya", "padre", "m"), ("runa", "persona", "f"), ("warmi", "mujer", "f"),
    ("kari", "hombre", "m"), ("pishku", "pájaro", "m"),
]

# Numerales documentados (Yunga p50/RK): (kichwa, español) -> uso 2-10 (invariantes en género).
NUMERALS = [("ishkay", "dos"), ("kimsa", "tres"), ("chusku", "cuatro"), ("pichka", "cinco"),
            ("sukta", "seis"), ("kanchis", "siete"), ("pusak", "ocho"), ("iskun", "nueve"),
            ("chunka", "diez"), ("shuk", "un")]

# Verbos con paradigma de presente DOCUMENTADO (Yunga p28/p54-58): (st, es inf)
VERB_PERSON = {
    # (raíz kichwa, significado español)
    "llamka": "trabajar", "mancha": "temer", "puñu": "dormir",
    "miku": "comer", "tushu": "bailar", "yacha": "aprender",
}
# (sufijo persona, pronombre español, verbo conjugado por cada verbo)
PERSON_SUFFIX = [("ni", "yo"), ("nki", "tú"), ("n", "él/ella"),
                 ("nchik", "nosotros"), ("nkichik", "ustedes"), ("nkuna", "ellos/ellas")]
SPANISH_CONJ = {  # verbo -> conjugaciones por persona (yo,tú,él,nosotros,ustedes,ellos)
    "llamka": ["trabajo", "trabajas", "trabaja", "trabajamos", "trabajan", "trabajan"],
    "mancha": ["temo", "temes", "teme", "tememos", "temen", "temen"],
    "puñu": ["duermo", "duermes", "duerme", "dormimos", "duermen", "duermen"],
    "miku": ["como", "comes", "come", "comemos", "comen", "comen"],
    "tushu": ["bailo", "bailas", "baila", "bailamos", "bailan", "bailan"],
    "yacha": ["aprendo", "aprendes", "aprende", "aprendemos", "aprenden", "aprenden"],
    "kawsa": ["vivo", "vives", "vive", "vivimos", "viven", "viven"],
    "puri": ["camino", "caminas", "camina", "caminamos", "caminan", "caminan"],
    "rima": ["hablo", "hablas", "habla", "hablamos", "hablan", "hablan"],
}


def load_vocab() -> set:
    k2c = load("data/processed/clean/entries_kichwa_castellano.jsonl")
    c2k = load("data/processed/clean/entries_castellano_kichwa.jsonl")
    sys.path.insert(0, str(ROOT / "src" / "analyzer"))
    from morphology import vocab
    return vocab(k2c, c2k)


def main() -> int:
    import sys
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    k2c = load("data/processed/clean/entries_kichwa_castellano.jsonl")
    vocab_roots = load_vocab()

    # --- es_trans limpio para adjetivos y nombres -----------------------------
    es_trans = es_trans_map(k2c, set())

    def simple(h):
        h = h.lower()
        if h not in vocab_roots:
            return False
        if len(h) > 9:
            return False
        if h.endswith(("shka", "kuna", "chik", "manta", "kpi", "pash")):
            return False
        return True

    adjs = [r for r in k2c if r["pos"] and "adj" in r["pos"] and simple(r["headword"]) and r["headword"].lower() in es_trans]
    nouns = [r for r in k2c if r["pos"] and re.match(r"^s\.", r["pos"]) and simple(r["headword"]) and r["headword"].lower() in es_trans]
    adj_pool = [(r["headword"].lower(), es_trans[r["headword"].lower()]) for r in adjs]
    noun_pool = [(r["headword"].lower(), es_trans[r["headword"].lower()]) for r in nouns]
    gendered = list(GENDERED_NOUNS)  # tienen (kichwa, español, género) explícito

    TARGETS = {"combos": 130, "plural": 100, "flexion_verbal": 36, "negacion": 6,
               "interrogativa": 44, "caso": 100, "numeral": 64}
    synthetic = []
    rules = {}
    seen = set()

    def add(kch, es, phen, rule_id, evidence):
        if len(synthetic) >= 500:
            return
        key = (kch, es)
        if key in seen:
            return
        seen.add(key)
        synthetic.append({"kch": kch, "es": es, "provenance": "sintetico",
                          "source": "sintetico_controlado", "phenomenon": phen,
                          "rule_id": rule_id, "evidence": evidence})
        rules[rule_id] = rules.get(rule_id, 0) + 1

    def count(phen):
        return sum(1 for s in synthetic if s["phenomenon"] == phen)

    # P1 combos léxicos adj+nombre
    rng.shuffle(adj_pool); rng.shuffle(noun_pool)
    for (a, ae), (n, ne) in zip(adj_pool, noun_pool):
        if count("combos") >= TARGETS["combos"] or len(synthetic) >= 500:
            break
        if a != n:
            add(f"{a} {n}", f"{ne} {ae}", "combos", "P1", "Yunga p40 (orden adj-nombre); RK k2c")

    # P2 plural (-kuna)
    for n, ne in noun_pool:
        if count("plural") >= TARGETS["plural"] or len(synthetic) >= 500:
            break
        plural = ne + ("s" if ne.endswith(("a", "e", "i", "o", "u")) else "es")
        add(f"{n}kuna", plural, "plural", "P2", "Yunga p40 (wasi->wasikuna, casas)")

    # P3 flexión verbal persona/número
    for stem, sverb in VERB_PERSON.items():
        conj = SPANISH_CONJ[stem]
        for idx, (suf, pron) in enumerate(PERSON_SUFFIX):
            if count("flexion_verbal") >= TARGETS["flexion_verbal"] or len(synthetic) >= 500:
                break
            add(f"{stem}{suf}", f"{conj[idx]}", "flexion_verbal", "P3", "Yunga p28 (sufijos persona); p54-58 (paradigmas)")

    # P4 negación ama...-chu
    neg_imper = {"llamka": "trabajes", "mancha": "temas", "puñu": "duermas",
                 "miku": "comas", "tushu": "bailes", "yacha": "aprendas"}
    for stem, imp in neg_imper.items():
        if count("negacion") >= TARGETS["negacion"] or len(synthetic) >= 500:
            break
        add(f"ama {stem}y-chu", f"no {imp}", "negacion", "P4", "RK p34 (ama wakay-chu); Yunga p31/79")

    # P5 interrogativas (combinaciones documentadas)
    ig = [("mama", "madre"), ("wawa", "niño"), ("yaya", "padre"), ("warmi", "mujer"),
          ("runa", "persona"), ("pishku", "pájaro")]
    iv_3sg = {"shamu": "viene", "miku": "come", "tushu": "baila", "puñu": "duerme"}
    for (n, ne), (v, c) in zip(ig, iv_3sg.items()):
        if count("interrogativa") >= TARGETS["interrogativa"] or len(synthetic) >= 500:
            break
        add(f"{n} {v}n-chu", f"¿{c} {ne}?", "interrogativa", "P5", "Yunga p44 (mama shamunchu=¿viene mamá?)")
    tak = [("Maypitak", "¿dónde"), ("Maymantatak", "¿de dónde"), ("Imashina", "¿cómo"), ("Imatak", "¿qué")]
    for pro, qes in tak:
        for v in ["kawsa", "puri", "miku", "yacha", "rima"]:
            if count("interrogativa") >= TARGETS["interrogativa"] or len(synthetic) >= 500:
                break
            add(f"{pro} {v}nki", f"{qes} {SPANISH_CONJ[v][1]}?", "interrogativa", "P5b", "Yunga p76-77 (Maypitak kawsanki=¿dónde vives?)")

    # P6 casos
    art = {"f": "la", "m": "el"}
    for w, e, g in gendered:
        for suf, prep in CASE_SUFFIXES:
            if count("caso") >= TARGETS["caso"] or len(synthetic) >= 500:
                break
            a = art[g]
            add(f"{w}{suf}", f"{prep} {a} {e}", "caso", "P6", f"RK p23 (-{suf[1:]}={prep})")

    # P7 numeral + nombre
    for num, ne in NUMERALS:
        for w, e, g in gendered:
            if count("numeral") >= TARGETS["numeral"] or len(synthetic) >= 500:
                break
            ne_s = ("una" if g == "f" else "un") if num == "shuk" else ne
            add(f"{num} {w}", f"{ne_s} {e}", "numeral", "P7", "Yunga p74 (Ishkay wasi = Dos casas)")

    # --- filtro de contaminación (excluye pares idénticos a la eval real) -----
    real = [json.loads(l) for l in (ROOT / "data" / "eval" / "exp1" / "parteB_oraciones.jsonl")
            .read_text(encoding="utf-8").splitlines()]
    real_set = {s["kch"].strip().lower() for s in real} | {s["es"].strip().lower() for s in real}
    dropped = []
    keep = []
    for s in synthetic:
        if s["kch"].lower() in real_set or s["es"].lower() in real_set:
            dropped.append((s["kch"], s["es"]))
        else:
            keep.append(s)
    synthetic = keep

    # relleno desde combos hasta 500 (si hace falta)
    if len(synthetic) < 500:
        rng.shuffle(adj_pool); rng.shuffle(noun_pool)
        for (a, ae) in adj_pool:
            for (n, ne) in noun_pool[:40]:
                if len(synthetic) >= 500:
                    break
                if a == n:
                    continue
                add(f"{a} {n}", f"{ne} {ae}", "combos", "P1", "Yunga p40; RK k2c")
            if len(synthetic) >= 500:
                break
    synthetic = synthetic[:500]

    # --- validaciones de seguridad -----------------------------------------
    sys.path.insert(0, str(ROOT / "src" / "analyzer"))
    from morphology import SUFFIXES
    suffix_tokens = {s[0] for s in SUFFIXES}
    # interrogativos/adverbios documentados en la gramática
    doc_words = {"maypitak", "maymantatak", "imashina", "imatak", "maymanta", "maypi",
                 "ima", "pi", "may", "maykan", "maykantak", "mashna", "maymanta"}

    def tokens(s):
        return re.findall(r"[a-zñ]+", s.lower())

    def safe(t):
        if t in vocab_roots or t in suffix_tokens or t in doc_words:
            return True
        if t.endswith(("tak", "chu")) or t.startswith("may") or t.startswith("ima"):
            return True
        # stripping de sufijos documentados: base debe ser una raíz conocida
        for suf in ("nkichik", "nkuna", "nchik", "kuna", "nki", "ni", "chik", "shka", "chu",
                    "pash", "tak", "y", "na", "mi", "shi", "cha", "lla", "n", "k"):
            if len(t) > len(suf) + 3 and t.endswith(suf) and t[: -len(suf)] in vocab_roots:
                return True
        return False

    errs = []
    for s in synthetic:
        for t in tokens(s["kch"]):
            if not safe(t):
                errs.append((t, s["kch"]))
    contam = [f"{s['kch']} | {s['es']}" for s in synthetic if s["kch"].lower() in real_set
              or s["es"].lower() in real_set]
    dups = len(synthetic) - len({(s["kch"], s["es"]) for s in synthetic})

    (OUT / "synthetic_500.jsonl").write_text(
        "\n".join(json.dumps(s, ensure_ascii=False) for s in synthetic), encoding="utf-8")
    (OUT / "_rules.json").write_text(json.dumps(rules, ensure_ascii=False, indent=2), encoding="utf-8")
    phen = {}
    for s in synthetic:
        phen[s["phenomenon"]] = phen.get(s["phenomenon"], 0) + 1
    stats = {"total": len(synthetic), "por_fenomeno": phen,
             "tokens_fuera_vocab": errs[:20], "n_tokens_fuera_vocab": len(errs),
             "contaminacion_167": contam, "n_contaminacion": len(contam),
             "duplicados": dups,
             "nota": "provenance=sintetico; jamás caquiona/yanacona/humano. No modifica el dataset original."}
    (OUT / "_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
