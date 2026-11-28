"""Evaluación del traductor híbrido sobre el MISMO test de Fase 7 + diagnóstico.

- preds híbridas para es_kch_test y kch_es_test.
- métricas BLEU/chrF2 (a nivel de oración) y exact match, vs baseline.
- diagnóstico de morfología: tasa de lematización sobre palabras reales
  flexionadas del corpus (ejemplos RK + gramática) -> raíz conocida.

Salida: data/eval/hybrid/{preds_*.jsonl, metrics.json, diagnostico_morfologia.txt}
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src" / "translate"))
sys.path.insert(0, str(ROOT / "src" / "rag"))
sys.path.insert(0, str(ROOT / "src" / "eval"))

import hybrid  # noqa: E402
import metrics as m  # noqa: E402

OUT = ROOT / "data" / "eval" / "hybrid"


def load(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    ht = hybrid.build()
    results = {}

    for name, direction in [("es_kch", "es_kch"), ("kch_es", "kch_es")]:
        test = load(f"data/eval/splits/{name}_test.jsonl")
        preds = []
        for p in test:
            r = ht.translate(p["src"], direction)
            preds.append({"src": p["src"], "tgt": p["tgt"], "pred": r["tgt"], "method": r["method"], "conf": r["confidence"]})
        (OUT / f"preds_{name}.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in preds), encoding="utf-8")
        sc = m.score_predictions(preds)
        exact = sum(1 for x in preds if x["pred"].lower() == x["tgt"].lower())
        methods = {}
        for x in preds:
            methods[x["method"]] = methods.get(x["method"], 0) + 1
        results[name] = {"n": len(preds), "exact_match_pct": round(exact / len(preds) * 100, 2),
                         "bleu": sc["bleu"], "chrf2": sc["chrF2"], "methods": methods}

    # diagnóstico de morfología sobre palabras flexionadas reales del corpus
    flex_words = []
    k2c = load("data/processed/clean/entries_kichwa_castellano.jsonl")
    for r in k2c:
        for ex in r.get("examples", []):
            for w in re.findall(r"[a-zñ]+", ex.lower()):
                if len(w) >= 5:
                    flex_words.append(w)
    # palabras con sufijo conocido (evidencia de flexión) y sin acentos
    from morphology import SUFFIXES  # noqa: E402
    suffixes = [s[0] for s in SUFFIXES]
    def flexed(w):
        return any(w.endswith(suf) and len(w) - len(suf) >= 3 for suf in suffixes)
    flex_set = [w for w in dict.fromkeys(flex_words) if flexed(w) and not re.search(r"[áéíóú]", w)]
    flex_set = flex_set[:2000]
    lemmatized = 0
    rooted = 0
    for w in flex_set:
        root, _ = ht.morph.segment(w)
        if root and (root in ht.k2c_head or root in ht.k2c_stem):
            rooted += 1
        if root and root in ht.k2c_stem:
            lemmatized += 1
    diag = {
        "n_palabras_flexionadas_muestreadas": len(flex_set),
        "raiz_conocida_pct": round(rooted / len(flex_set) * 100, 2),
        "lematizadas_a_headword_pct": round(lemmatized / len(flex_set) * 100, 2),
    }
    (OUT / "diagnostico_morfologia.json").write_text(json.dumps(diag, ensure_ascii=False, indent=2), encoding="utf-8")

    full = {"resultados": results, "diagnostico_morfologia": diag,
            "nota": "Los datos de origen son kichwa_ecuador (referencia). compatible_caquiona siempre unknown salvo overlay caquiona."}
    (OUT / "metrics.json").write_text(json.dumps(full, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(full, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
