"""Auditoría de consistencia ida<->vuelta (antes vs después de la canonicalización)."""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
for p in ("src/translate", "src/rag", "src/analyzer"):
    sys.path.insert(0, str(ROOT / p))

from canonical import build, norm, first_es, load_jsonl  # noqa: E402


def main():
    c = build()
    canon_es2kch, canon_kch2es = c["canon_es2kch"], c["canon_kch2es"]

    # --- resolución ANTES (sin canonical): es->kch más corta, kch->es primer sentido
    pairs = [json.loads(l) for l in
             pathlib.Path(ROOT, "data/processed/pairs/pairs_translation.jsonl")
             .read_text(encoding="utf-8").splitlines() if l.strip()]
    old_es2kch = {}
    for p in pairs:
        if p["direction"] == "es_kch":
            old_es2kch.setdefault(norm(p["src"]), []).append(p["tgt"])
    k2c = load_jsonl("data/processed/clean/entries_kichwa_castellano.jsonl")
    old_kch2es = {}
    for r in k2c:
        old_kch2es.setdefault(norm(r["headword"]), []).append(first_es(r.get("gloss", "")))

    def shortest(vals):
        vals = [v for v in vals if v and v.strip()]
        if not vals:
            return None
        tok = sorted(vals, key=lambda x: (len(x.split()), len(x)))[0].split()[0]
        return tok.strip(".,;:")

    c2k = load_jsonl("data/processed/clean/entries_castellano_kichwa.jsonl")
    es_headwords = sorted({norm(r["headword_es"]) for r in c2k if " " not in norm(r["headword_es"])})

    fixed = 0
    examples = []
    for es in es_headwords:
        kch = canon_es2kch.get(es)
        if not kch:
            continue
        back = canon_kch2es.get(kch)
        consistent = back and (back == es or back in es or es in back)
        if not consistent:
            continue
        # ahora consistente; ¿antes era inconsistente?
        old_k = shortest(old_es2kch.get(es, []))
        old_back = shortest(old_kch2es.get(old_k, [])) if old_k else None
        old_consistent = old_back and (old_back == es or old_back in es or es in old_back)
        if old_k and not old_consistent:
            fixed += 1
            if len(examples) < 20:
                examples.append((es, old_k, old_back or "?", kch, back))

    print("== ESTADÍSTICAS ==")
    print("headwords españoles (1 palabra):", len(es_headwords))
    print("equivalencias canónicas es->kch:", len(canon_es2kch))
    print("equivalencias canónicas kch->es:", len(canon_kch2es))
    print("palabras españolas ambiguas (confianza reducida):", len(c["ambiguous_es"]))
    print("palabras kichwas ambiguas (confianza reducida):", len(c["ambiguous_kch"]))
    print("inconsistencias ida->vuelta corregidas:", fixed)
    print()
    print("== 20 EJEMPLOS (antes -> después) ==")
    for es, old_k, old_back, kch, back in examples:
        print(f"  {es:16} antes: {old_k:12} (vuelta: {old_back:12}) -> ahora: {kch:12} (vuelta: {back})")


if __name__ == "__main__":
    main()
