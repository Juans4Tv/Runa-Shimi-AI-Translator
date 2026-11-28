"""Pruebas del Experimento 5A (datos sintéticos controlados, kichwa_ecuador).

Verifica: generación de 500 frases con provenance=sintetico, sin etiquetas
Caquiona/Yanakona/humanas, sin contaminación con las 167 reales, tokens seguros,
dataset original intacto y resultados del análisis.

Ejecutar: python -m pytest src/tests/test_exp5a.py -q
"""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


def load(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def read_json(p):
    return json.loads(pathlib.Path(ROOT, p).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def synth():
    return load("data/sintetico/synthetic_500.jsonl")


def test_500_with_correct_provenance(synth):
    assert len(synth) == 500
    for s in synth:
        assert s["provenance"] == "sintetico"
        assert s["source"] == "sintetico_controlado"
        assert "caquiona" not in json.dumps(s, ensure_ascii=False).lower()
        assert "yanakona" not in json.dumps(s, ensure_ascii=False).lower()


def test_no_contamination_with_eval(synth):
    real = load("data/eval/exp1/parteB_oraciones.jsonl")
    real_set = {s["kch"].strip().lower() for s in real} | {s["es"].strip().lower() for s in real}
    for s in synth:
        assert s["kch"].lower() not in real_set, s["kch"]
        assert s["es"].lower() not in real_set, s["es"]


def test_all_tokens_safe(synth):
    stats = read_json("data/sintetico/_stats.json")
    assert stats["n_tokens_fuera_vocab"] == 0
    assert stats["duplicados"] == 0


def test_phenomena_documented(synth):
    phen = {s["phenomenon"] for s in synth}
    expected = {"combos", "plural", "flexion_verbal", "negacion", "interrogativa", "caso", "numeral"}
    assert phen == expected
    for s in synth:
        assert s.get("rule_id") and s.get("evidence"), "cada frase debe citar regla+evidencia"


def test_eval_results_and_integrity():
    r = read_json("data/eval/exp5a/results.json")
    assert r["dataset_original_intacto"] is True
    assert r["contaminacion_167"] == 0
    assert r["docs_sinteticos_en_retriever"] == 500
    for d in ("kch_es", "es_kch"):
        assert "hybrid_base" in r["resultados"][d]["metrics"]
        assert "hybrid_sintetico" in r["resultados"][d]["metrics"]


def test_no_meaningful_signal_in_lexical_architecture():
    """Los 500 sintéticos no deben alterar materialmente la eval real en esta
    arquitectura (híbrido léxico sin composición). Documenta la viabilidad."""
    r = read_json("data/eval/exp5a/results.json")
    base = r["resultados"]["kch_es"]["metrics"]["hybrid_base"]["chrf2"]
    aug = r["resultados"]["kch_es"]["metrics"]["hybrid_sintetico"]["chrf2"]
    assert abs(base - aug) < 1.0  # sin cambio relevante en kch->es
