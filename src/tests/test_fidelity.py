"""Pruebas de la Fase 8/11 (motor de fidelidad: morfología + composición + RAG).

Verifica: motor mejorado con traza, RAG participando en resolución, mejora de
chrF respecto al híbrido original sobre las 167 congeladas, y procedencias.

Ejecutar: python -m pytest src/tests/test_fidelity.py -q
"""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


def read_json(p):
    return json.loads(pathlib.Path(ROOT, p).read_text(encoding="utf-8"))


def load_jsonl(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def test_engine_produces_trace():
    sys.path.insert(0, str(ROOT / "src" / "translate"))
    sys.path.insert(0, str(ROOT / "src" / "rag"))
    sys.path.insert(0, str(ROOT / "src" / "analyzer"))
    from fidelity import FidelityEngine
    e = FidelityEngine()
    r = e.translate_traced("wasiman", "kch_es")
    assert r["tgt"]
    assert r["provenance"] == "kichwa_ecuador"
    assert r["compatible_caquiona"] == "unknown"
    tok = r["trace"]["tokens"][0]
    assert tok["method"] == "morfologia"
    assert tok["confidence"] == 0.8
    assert isinstance(tok["morphemes"], list)


def test_report_metrics_improve():
    rep = read_json("data/eval/fidelity/report.json")
    for d in ("kch_es", "es_kch"):
        antes = rep["metricas"][d]["antes"]["chrf2"]
        despues = rep["metricas"][d]["despues"]["chrf2"]
        assert despues > antes, d


def test_rag_participates_in_resolution():
    rep = read_json("data/eval/fidelity/report.json")
    for d in ("kch_es", "es_kch"):
        cov = rep["cobertura_real"][d]
        assert cov.get("rag_pct", 0) > 0, d
        assert cov["total_tokens"] > 0


def test_traces_have_evidence_fields():
    traces = load_jsonl("data/eval/fidelity/traces.jsonl")
    assert len(traces) == 334  # 167 x 2 direcciones
    for row in traces:
        assert row["direction"] in ("kch_es", "es_kch")
        for t in row["trace"]["tokens"]:
            for f in ("token", "method", "confidence", "unsupported", "morphemes", "found_words", "rag_evidence"):
                assert f in t


def test_no_caquiona_labels():
    rep = read_json("data/eval/fidelity/report.json")
    assert rep["provenance"].startswith("kichwa_ecuador")
    assert "nunca caquiona/yanacona/sintetico" in rep["provenance"]


def test_eval_set_intact():
    real = load_jsonl("data/eval/exp1/parteB_oraciones.jsonl")
    assert len(real) == 167
    # cada fuente sin etiquetas Caquiona
    blob = "\n".join(s["kch"] + s["es"] for s in real).lower()
    assert "caquiona" not in blob and "yanakona" not in blob
