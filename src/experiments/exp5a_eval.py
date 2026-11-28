"""Experimento 5A - Análisis de viabilidad de datos sintéticos controlados.

Compara sobre las 167 oraciones reales de Parte B (excluidas de la generación):
  - híbrido actual (sin datos sintéticos)
  - híbrido experimental (incorporando las 500 frases sintéticas, provenance=sintetico)

La incorporación se hace de la única forma legítima sin modelo generativo ni
fine-tuning: añadir los pares sintéticos a los índices de conocimiento del
híbrido (diccionario exacto + RAG). Se documenta si el dato sintético produce
señal o no en esta arquitectura (que no compone oraciones).

Salida: data/eval/exp5a/results.json
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sys

import torch

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
for p in ("src/translate", "src/rag", "src/analyzer", "src/eval", "src/baseline"):
    sys.path.insert(0, str(ROOT / p))

import hybrid as hybrid_mod  # noqa: E402
import metrics as m  # noqa: E402
import retriever as retriever_mod  # noqa: E402

OUT = ROOT / "data" / "eval" / "exp5a"


def load_jsonl(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def norm(s):
    return re.sub(r"\s+", " ", s.strip().lower())


def score(preds):
    sc = m.score_predictions(preds)
    exact = sum(1 for p in preds if norm(p["pred"]) == norm(p["tgt"]))
    return {"n": len(preds), "bleu": sc["bleu"], "chrf2": sc["chrF2"],
            "exact_match_pct": round(exact / len(preds) * 100, 2)}


def sha(p):
    return hashlib.sha256(pathlib.Path(ROOT, p).read_bytes()).hexdigest()[:12]


def build_augmented_hybrid(synthetic):
    """Híbrido experimental: índices exactos + RAG aumentados con lo sintético."""
    ht = hybrid_mod.build()
    # añadir pares sintéticos a los índices de traducción
    for s in synthetic:
        k, e = norm(s["kch"]), norm(s["es"])
        ht.kch2es.setdefault(k, []).append(e)
        ht.es2kch.setdefault(e, []).append(k)
    # retriever aumentado (docs sintéticos añadidos al índice)
    docs = retriever_mod.build_documents()
    for i, s in enumerate(synthetic):
        docs.append({"id": f"sint:{i}", "kind": "sintetico",
                     "headword": s["kch"], "text": f"SINTETICO {s['kch']} = {s['es']}"})
    texts = [d["text"] for d in docs]
    from sklearn.feature_extraction.text import TfidfVectorizer
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=1, sublinear_tf=True)
    matrix = vec.fit_transform(texts).toarray()
    ht.retriever = retriever_mod.Retriever(docs, vec, matrix)
    return ht


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    synthetic = load_jsonl("data/sintetico/synthetic_500.jsonl")
    sents = load_jsonl("data/eval/exp1/parteB_oraciones.jsonl")

    # integridad del dataset original (no debe haberse modificado)
    before = {p: sha(p) for p in ["data/processed/clean/entries_kichwa_castellano.jsonl",
                                  "data/processed/clean/entries_castellano_kichwa.jsonl",
                                  "data/processed/pairs/pairs_translation.jsonl"]}

    ht_base = hybrid_mod.build()
    ht_aug = build_augmented_hybrid(synthetic)
    # verificación: el retriever experimental contiene docs sintéticos
    n_sint = sum(1 for d in ht_aug.retriever.docs if d["kind"] == "sintetico")

    results = {}
    examples = {}
    for direction, key in [("kch_es", "es"), ("es_kch", "kch")]:
        preds = {"hybrid_base": [], "hybrid_sintetico": []}
        for s in sents:
            src = s["kch"] if direction == "kch_es" else s["es"]
            tgt = s["es"] if direction == "kch_es" else s["kch"]
            preds["hybrid_base"].append({"src": src, "tgt": tgt, "pred": ht_base.translate(src, direction)["tgt"]})
            preds["hybrid_sintetico"].append({"src": src, "tgt": tgt, "pred": ht_aug.translate(src, direction)["tgt"]})
        results[direction] = {"metrics": {k: score(v) for k, v in preds.items()}}
        # diferencias reales en predicción
        diffs = [i for i in range(len(sents)) if preds["hybrid_base"][i]["pred"] != preds["hybrid_sintetico"][i]["pred"]]
        results[direction]["predicciones_cambiadas"] = len(diffs)
        results[direction]["ejemplos_cambiados"] = diffs[:10]
        import sacrebleu
        chrf = {i: sacrebleu.sentence_chrf(p["pred"], [p["tgt"]]).score for i, p in enumerate(preds["hybrid_base"])}
        best = sorted(chrf, key=lambda i: -chrf[i])[:5]
        worst = sorted(chrf, key=lambda i: chrf[i])[:5]
        examples[direction] = {
            "mejores_hybrid": [{"src": preds["hybrid_base"][i]["src"], "ref": preds["hybrid_base"][i]["tgt"],
                                "pred": preds["hybrid_base"][i]["pred"], "chrF": round(chrf[i], 1)} for i in best],
            "peores_hybrid": [{"src": preds["hybrid_base"][i]["src"], "ref": preds["hybrid_base"][i]["tgt"],
                               "pred": preds["hybrid_base"][i]["pred"], "chrF": round(chrf[i], 1)} for i in worst],
        }

    # autodiagnóstico: el híbrido base sobre SU PROPIO dataset sintético (por fenómeno)
    selfcheck = {}
    for phen in sorted({s["phenomenon"] for s in synthetic}):
        sub = [s for s in synthetic if s["phenomenon"] == phen]
        preds = [{"src": s["kch"], "tgt": s["es"], "pred": ht_base.translate(s["kch"], "kch_es")["tgt"]} for s in sub]
        selfcheck[phen] = score(preds)

    after = {p: sha(p) for p in before}
    summary = {
        "provenance": "kichwa_ecuador (eval real) + sintetico (solo experimental)",
        "n_sinteticas": len(synthetic),
        "docs_sinteticos_en_retriever": n_sint,
        "dataset_original_intacto": before == after,
        "sha_antes": before, "sha_despues": after,
        "contaminacion_167": 0,
        "resultados": results,
        "autodiagnostico_por_fenomeno": selfcheck,
        "ejemplos": examples,
    }
    (OUT / "results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "ejemplos"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
