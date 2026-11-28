"""Experimento 7 - Generación de 5.500 sintéticos CONTROLADOS (5.000 nuevos + 500 Exp5A).

Mismas reglas documentadas que Exp5A (P1-P7), ampliadas por combinatoria.
- provenance="sintetico" siempre; nunca caquiona/yanacona/humano.
- Cada ejemplo lleva phenomenon, rule_id y evidence.
- Validación: 0 tokens fuera de vocabulario, 0 contaminación con las 167 reales,
  0 duplicados.

Salida: data/sintetico/synthetic_5500.jsonl + _rules.json + _stats.json
"""
from __future__ import annotations

import json
import pathlib
import random
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "analyzer"))
import exp5a_generate as g  # noqa: E402

ROOT = g.ROOT
OUT = g.OUT
SEED = 7  # semilla distinta para ampliar el pool

TARGETS = {"combos": 4500, "plural": 400, "flexion_verbal": 48, "negacion": 8,
           "interrogativa": 44, "caso": 300, "numeral": 200}
TOTAL = sum(TARGETS.values())  # 5500


def load_jsonl(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    k2c = load_jsonl("data/processed/clean/entries_kichwa_castellano.jsonl")
    from morphology import vocab  # noqa: E402
    vocab_roots = vocab(k2c, load_jsonl("data/processed/clean/entries_castellano_kichwa.jsonl"))

    es_trans = g.es_trans_map(k2c, set())

    def simple(h):
        h = h.lower()
        if h not in vocab_roots or len(h) > 9:
            return False
        if h.endswith(("shka", "kuna", "chik", "manta", "kpi", "pash")):
            return False
        return True

    adjs = [r for r in k2c if r["pos"] and "adj" in r["pos"] and simple(r["headword"]) and r["headword"].lower() in es_trans]
    nouns = [r for r in k2c if r["pos"] and re.match(r"^s\.", r["pos"]) and simple(r["headword"]) and r["headword"].lower() in es_trans]
    adj_pool = [(r["headword"].lower(), es_trans[r["headword"].lower()]) for r in adjs]
    noun_pool = [(r["headword"].lower(), es_trans[r["headword"].lower()]) for r in nouns]
    gendered = list(g.GENDERED_NOUNS)

    synthetic = []
    rules = {}
    seen = set()

    def add(kch, es, phen, rule_id, evidence):
        if len(synthetic) >= TOTAL:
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

    # P1 combos (gran volumen)
    rng.shuffle(adj_pool); rng.shuffle(noun_pool)
    for a, ae in adj_pool:
        for n, ne in noun_pool:
            if count("combos") >= TARGETS["combos"] or len(synthetic) >= TOTAL:
                break
            if a != n:
                add(f"{a} {n}", f"{ne} {ae}", "combos", "P1", "Yunga p40 (orden adj-nombre); RK k2c")
        if count("combos") >= TARGETS["combos"] or len(synthetic) >= TOTAL:
            break

    # P2 plural
    rng.shuffle(noun_pool)
    for n, ne in noun_pool:
        if count("plural") >= TARGETS["plural"] or len(synthetic) >= TOTAL:
            break
        plural = ne + ("s" if ne.endswith(("a", "e", "i", "o", "u")) else "es")
        add(f"{n}kuna", plural, "plural", "P2", "Yunga p40 (wasi->wasikuna, casas)")

    # P3 flexión verbal
    for stem in g.VERB_PERSON:
        conj = g.SPANISH_CONJ[stem]
        for idx, (suf, pron) in enumerate(g.PERSON_SUFFIX):
            if count("flexion_verbal") >= TARGETS["flexion_verbal"] or len(synthetic) >= TOTAL:
                break
            add(f"{stem}{suf}", f"{conj[idx]}", "flexion_verbal", "P3", "Yunga p28; p54-58 (paradigmas)")

    # P4 negación
    neg_imper = {"llamka": "trabajes", "mancha": "temas", "puñu": "duermas",
                 "miku": "comas", "tushu": "bailes", "yacha": "aprendas",
                 "kawsa": "vivas", "puri": "camines"}
    for stem, imp in neg_imper.items():
        if count("negacion") >= TARGETS["negacion"] or len(synthetic) >= TOTAL:
            break
        add(f"ama {stem}y-chu", f"no {imp}", "negacion", "P4", "RK p34; Yunga p31/79")

    # P5 interrogativas
    ig = [("mama", "madre"), ("wawa", "niño"), ("yaya", "padre"), ("warmi", "mujer"),
          ("runa", "persona"), ("pishku", "pájaro")]
    iv_3sg = {"shamu": "viene", "miku": "come", "tushu": "baila", "puñu": "duerme",
              "kawsa": "vive", "puri": "camina"}
    for (n, ne), (v, c) in zip(ig, iv_3sg.items()):
        if count("interrogativa") >= TARGETS["interrogativa"] or len(synthetic) >= TOTAL:
            break
        add(f"{n} {v}n-chu", f"¿{c} {ne}?", "interrogativa", "P5", "Yunga p44 (mama shamunchu=¿viene mamá?)")
    tak = [("Maypitak", "¿dónde"), ("Maymantatak", "¿de dónde"), ("Imashina", "¿cómo"), ("Imatak", "¿qué")]
    for pro, qes in tak:
        for v in ["kawsa", "puri", "miku", "yacha", "rima"]:
            if count("interrogativa") >= TARGETS["interrogativa"] or len(synthetic) >= TOTAL:
                break
            add(f"{pro} {v}nki", f"{qes} {g.SPANISH_CONJ[v][1]}?", "interrogativa", "P5b", "Yunga p76-77")

    # P6 casos
    art = {"f": "la", "m": "el"}
    for w, e, gen in gendered:
        for suf, prep in g.CASE_SUFFIXES:
            if count("caso") >= TARGETS["caso"] or len(synthetic) >= TOTAL:
                break
            add(f"{w}{suf}", f"{prep} {art[gen]} {e}", "caso", "P6", f"RK p23 (-{suf[1:]}={prep})")

    # P7 numeral
    for num, ne in g.NUMERALS:
        for w, e, gen in gendered:
            if count("numeral") >= TARGETS["numeral"] or len(synthetic) >= TOTAL:
                break
            ne_s = ("una" if gen == "f" else "un") if num == "shuk" else ne
            add(f"{num} {w}", f"{ne_s} {e}", "numeral", "P7", "Yunga p74 (Ishkay wasi = Dos casas)")

    synthetic = synthetic[:TOTAL]

    # --- validación ----------------------------------------------------------
    from morphology import SUFFIXES
    suffix_tokens = {s[0] for s in SUFFIXES}
    doc_words = {"maypitak", "maymantatak", "imashina", "imatak", "maymanta", "maypi",
                 "ima", "pi", "may", "maykan", "mashna", "ama"}

    def tokens(s):
        return re.findall(r"[a-zñ]+", s.lower())

    def safe(t):
        if t in vocab_roots or t in suffix_tokens or t in doc_words:
            return True
        if t.endswith(("tak", "chu")) or t.startswith("may") or t.startswith("ima"):
            return True
        for suf in ("nkichik", "nkuna", "nchik", "kuna", "nki", "ni", "chik", "shka",
                    "chu", "pash", "tak", "y", "na", "mi", "shi", "cha", "lla", "n", "k"):
            if len(t) > len(suf) + 3 and t.endswith(suf) and t[: -len(suf)] in vocab_roots:
                return True
        return False

    errs = [(t, s["kch"]) for s in synthetic for t in tokens(s["kch"]) if not safe(t)]
    bad_tokens = {t for t, _ in errs}
    real = load_jsonl("data/eval/exp1/parteB_oraciones.jsonl")
    real_set = {s["kch"].strip().lower() for s in real} | {s["es"].strip().lower() for s in real}

    # filtro: descarta contaminados y con tokens fuera de vocabulario
    kept = []
    dropped = []
    for s in synthetic:
        if s["kch"].lower() in real_set or s["es"].lower() in real_set:
            dropped.append(s["kch"])
            continue
        if any(t in bad_tokens for t in tokens(s["kch"])):
            dropped.append(s["kch"])
            continue
        kept.append(s)
    synthetic = kept

    # relleno por combos hasta TOTAL
    if len(synthetic) < TOTAL:
        rng.shuffle(adj_pool); rng.shuffle(noun_pool)
        for a, ae in adj_pool:
            for n, ne in noun_pool:
                if len(synthetic) >= TOTAL:
                    break
                if a == n:
                    continue
                kch = f"{a} {n}"
                if kch.lower() in real_set:
                    continue
                if any(t in bad_tokens for t in tokens(kch)):
                    continue
                add(f"{a} {n}", f"{ne} {ae}", "combos", "P1", "Yunga p40; RK k2c")
            if len(synthetic) >= TOTAL:
                break
    synthetic = synthetic[:TOTAL]

    contam = [f"{s['kch']} | {s['es']}" for s in synthetic if s["kch"].lower() in real_set or s["es"].lower() in real_set]
    errs2 = [(t, s["kch"]) for s in synthetic for t in tokens(s["kch"]) if not safe(t)]
    dups = len(synthetic) - len({(s["kch"], s["es"]) for s in synthetic})

    (OUT / "synthetic_5500.jsonl").write_text(
        "\n".join(json.dumps(s, ensure_ascii=False) for s in synthetic), encoding="utf-8")
    (OUT / "_rules.json").write_text(json.dumps(rules, ensure_ascii=False, indent=2), encoding="utf-8")
    phen = {}
    for s in synthetic:
        phen[s["phenomenon"]] = phen.get(s["phenomenon"], 0) + 1
    stats = {"total": len(synthetic), "por_fenomeno": phen,
             "n_tokens_fuera_vocab": len(errs2), "tokens_fuera_vocab": errs2[:10],
             "n_contaminacion": len(contam), "contaminacion": contam[:10],
             "duplicados": dups, "descartados": len(dropped)}
    (OUT / "_stats_5500.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
