"""Pipeline de evaluación con datos reales Caquiona (cuando existan).

Funciones:
- load_caquiona: carga registros válidos de data/caquiona/glosses.jsonl.
- build_overlay: overlay {(src, direction): tgt} para el híbrido.
- augment_retriever: retriever RAG que incluye docs caquiona (kind='caquiona').
- eval_curve: crea splits sin contaminación y mide mejora del híbrido con
  overlay+RAG a tamaños n = 10, 25, 50, 100 (y todos los que el dato permita).

El motor de producción (src/translate/hybrid.py) NO se modifica: la inyección
(overlay + retriever) se hace en tiempo de ejecución por composición.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import sys

import torch

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
for p in ("src/caquiona", "src/translate", "src/rag", "src/analyzer", "src/eval"):
    sys.path.insert(0, str(ROOT / p))

import hybrid as hybrid_mod  # noqa: E402
import metrics as m  # noqa: E402
import retriever as retriever_mod  # noqa: E402
from schema import validate_record  # noqa: E402


def load_caquiona(data_dir: pathlib.Path) -> list[dict]:
    p = data_dir / "glosses.jsonl"
    if not p.exists() or p.stat().st_size == 0:
        return []
    out = []
    for l in p.read_text(encoding="utf-8").splitlines():
        if not l.strip():
            continue
        rec = json.loads(l)
        if validate_record(rec):
            out.append(rec)
    return out


def build_overlay(pairs: list[dict]) -> dict:
    ov = {}
    for r in pairs:
        if r["direction"] == "kch_es":
            ov[(_norm(r["src"]), "kch_es")] = r["tgt"]
        else:
            ov[(_norm(r["tgt"]), "es_kch")] = r["src"]
    return ov


def augment_retriever(pairs: list[dict], base_retriever) -> object:
    docs = retriever_mod.build_documents()
    for i, r in enumerate(pairs):
        kch, es = r["src"], r["tgt"]
        docs.append({"id": f"caq:{i}", "kind": "caquiona",
                     "headword": kch, "text": f"CAQUIONA {kch} = {es}"})
    from sklearn.feature_extraction.text import TfidfVectorizer
    texts = [d["text"] for d in docs]
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=1, sublinear_tf=True)
    matrix = vec.fit_transform(texts).toarray()
    return retriever_mod.Retriever(docs, vec, matrix)


def _norm(s: str) -> str:
    import re
    return re.sub(r"\s+", " ", s.strip().lower())


def _metrics(preds):
    if not preds:
        return {"n": 0, "bleu": 0.0, "chrf2": 0.0, "exact_match_pct": 0.0}
    sc = m.score_predictions(preds)
    exact = sum(1 for p in preds if _norm(p["pred"]) == _norm(p["tgt"]))
    return {"n": len(preds), "bleu": round(sc["bleu"], 2), "chrf2": sc["chrF2"],
            "exact_match_pct": round(exact / len(preds) * 100, 2)}


def _eval_pairs(ht, pairs):
    preds = []
    for r in pairs:
        if r["direction"] == "kch_es":
            preds.append({"src": r["src"], "tgt": r["tgt"],
                          "pred": ht.translate(r["src"], "kch_es")["tgt"]})
        else:
            preds.append({"src": r["tgt"], "tgt": r["src"],
                          "pred": ht.translate(r["tgt"], "es_kch")["tgt"]})
    return preds


def eval_curve(pairs: list[dict], n_list=(10, 25, 50, 100), seed: int = 42, eval_frac: float = 0.2) -> dict:
    """Mide mejora del híbrido (overlay+RAG) con n ejemplos, sobre eval held-out."""
    rng = random.Random(seed)
    shuffled = list(pairs)
    rng.shuffle(shuffled)
    n_eval = max(1, min(int(len(pairs) * eval_frac), 20))
    eval_set = shuffled[:n_eval]
    pool = shuffled[n_eval:]

    base = hybrid_mod.build()
    base_metrics = _metrics(_eval_pairs(base, eval_set))

    curve = {"base": base_metrics, "n_eval": len(eval_set), "n_disponibles": len(pairs),
             "puntos": []}
    for n in sorted(n_list):
        if n > len(pool):
            continue
        sample = pool[:n]
        overlay = build_overlay(sample)
        ret = augment_retriever(sample, None)
        ht = hybrid_mod.build()
        ht.caquiona = overlay
        ht.retriever = ret
        met = _metrics(_eval_pairs(ht, eval_set))
        curve["puntos"].append({"n_ejemplos": n, **met,
                                "delta_chrf_vs_base": round(met["chrf2"] - base_metrics["chrf2"], 2)})
    return curve


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", default="10,25,50,100", help="tamaños de la curva")
    ap.add_argument("--caquiona-dir", default=str(ROOT / "data" / "caquiona"))
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    pairs = load_caquiona(pathlib.Path(args.caquiona_dir))
    if len(pairs) < 20:
        print(json.dumps({"mensaje": "sin datos Caquiona reales suficientes",
                          "n_datos": len(pairs),
                          "nota": "se necesita >=20 registros válidos (provenance=caquiona) para la curva"},
                         ensure_ascii=False, indent=2))
        return 0
    n_list = [int(x) for x in args.n.split(",")]
    res = eval_curve(pairs, n_list=n_list, seed=args.seed)
    out = ROOT / pathlib.Path(args.caquiona_dir) / "eval" / "learning_curve.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
