"""Pruebas del Experimento 4 (RAG + generativo in-context, kichwa_ecuador).

Ejecuta la comparación sobre un subconjunto pequeño (6 oraciones, ambas
direcciones) y verifica el pipeline, las métricas y la procedencia.

Ejecutar: python -m pytest src/tests/test_exp4.py -q
"""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
for p in ("src/translate", "src/rag", "src/analyzer", "src/eval", "src/baseline", "src/experiments"):
    sys.path.insert(0, str(ROOT / p))


@pytest.fixture(scope="module")
def exp4():
    from exp4_rag_gen import RAGGen, score
    import baseline as bl_mod
    import hybrid as hybrid_mod
    import metrics as m  # noqa: F401
    from retriever import load as load_retriever

    sents = [json.loads(l) for l in
             pathlib.Path(ROOT, "data/eval/exp1/parteB_oraciones.jsonl")
             .read_text(encoding="utf-8").splitlines()][:6]
    pairs_all = [json.loads(l) for l in
                 pathlib.Path(ROOT, "data/processed/pairs/pairs_translation.jsonl")
                 .read_text(encoding="utf-8").splitlines()]
    ht = hybrid_mod.build()
    bl = bl_mod.Baseline(pairs_all)
    rag = RAGGen(load_retriever())

    out = {}
    for direction in ("kch_es", "es_kch"):
        preds = {"baseline": [], "hybrid": [], "rag_gen": []}
        for s in sents:
            src = s["kch"] if direction == "kch_es" else s["es"]
            tgt = s["es"] if direction == "kch_es" else s["kch"]
            preds["baseline"].append({"src": src, "tgt": tgt, "pred": bl.translate(src, direction)})
            preds["hybrid"].append({"src": src, "tgt": tgt, "pred": ht.translate(src, direction)["tgt"]})
            pred, _ = rag.generate(src, direction)
            preds["rag_gen"].append({"src": src, "tgt": tgt, "pred": pred})
        out[direction] = {k: score(v) for k, v in preds.items()}
    return {"sents": sents, "metrics": out}


def test_pipeline_computes_metrics(exp4):
    for direction, mets in exp4["metrics"].items():
        for sysname, sc in mets.items():
            assert sc["n"] == 6
            assert "bleu" in sc and "chrf2" in sc and "exact_match_pct" in sc


def test_provenance_kiwchwa_ecuador(exp4):
    # los datos de entrada (Parte B) siguen siendo kichwa_ecuador
    blob = "\n".join(s["kch"] + " " + s["es"] for s in exp4["sents"]).lower()
    assert "caquiona" not in blob and "yanakona" not in blob


def test_raggen_produces_output(exp4):
    # la generación no debe fallar (puede ser de baja calidad, pero no vacía crasheando)
    for direction in ("kch_es", "es_kch"):
        assert exp4["metrics"][direction]["rag_gen"]["n"] == 6


def test_results_file_exists():
    assert pathlib.Path(ROOT, "data/eval/exp4/results.json").exists()
    r = json.loads(pathlib.Path(ROOT, "data/eval/exp4/results.json").read_text(encoding="utf-8"))
    assert r["provenance"] == "kichwa_ecuador"
    assert r["model"] == "google/mt5-small (caché HF)"
    assert "vram" in r and "resultados" in r
