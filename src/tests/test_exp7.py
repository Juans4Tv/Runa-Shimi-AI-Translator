"""Pruebas del Experimento 7 (composición con 5.500 sintéticos, kichwa_ecuador).

Verifica: dataset sintético ampliado (5.500, provenance=sintetico, sin
contaminación), el componente seq2seq entrenado solo con sintéticos, la
comparación de 4 sistemas sobre las 167 reales y la decisión de NO escalar.

Ejecutar: python -m pytest src/tests/test_exp7.py -q
"""
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


def load(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def read_json(p):
    return json.loads(pathlib.Path(ROOT, p).read_text(encoding="utf-8"))


def test_5500_synthetic_clean():
    s = load("data/sintetico/synthetic_5500.jsonl")
    assert len(s) == 5500
    for r in s:
        assert r["provenance"] == "sintetico"
        assert "caquiona" not in json.dumps(r, ensure_ascii=False).lower()
        assert "yanakona" not in json.dumps(r, ensure_ascii=False).lower()
        assert r.get("rule_id") and r.get("evidence")
    keys = {(r["kch"], r["es"]) for r in s}
    assert len(keys) == 5500  # sin duplicados
    stats = read_json("data/sintetico/_stats_5500.json")
    assert stats["n_contaminacion"] == 0
    assert stats["n_tokens_fuera_vocab"] == 0


def test_no_overlap_with_real_eval():
    synth = load("data/sintetico/synthetic_5500.jsonl")
    real = load("data/eval/exp1/parteB_oraciones.jsonl")
    real_set = {r["kch"].strip().lower() for r in real} | {r["es"].strip().lower() for r in real}
    for s in synth:
        assert s["kch"].lower() not in real_set
        assert s["es"].lower() not in real_set


def test_results_four_systems():
    r = read_json("data/eval/exp7/results.json")
    assert r["sinteticas_train"] == 5500
    assert r["reales_eval"] == 167
    for d in ("kch_es", "es_kch"):
        systems = set(r["resultados"][d].keys())
        assert {"hybrid", "hybrid_sintetico", "seq2seq", "ensamble"} <= systems
    assert "sobreajuste_generalizacion" in r


def test_no_clear_improvement_stop_decision():
    """Documenta la decisión de NO escalar: el componente compositivo no mejora
    claramente al híbrido en las 167 reales."""
    r = read_json("data/eval/exp7/results.json")
    k = r["resultados"]["kch_es"]
    e = r["resultados"]["es_kch"]
    # kch->es: seq2seq muy por debajo del híbrido
    assert k["seq2seq"]["chrf2"] < k["hybrid"]["chrf2"]
    # es->kch: solo empate aproximado de chrF con BLEU 0/exact 0 (no es mejora clara)
    assert e["seq2seq"]["exact_match_pct"] == 0.0 and e["seq2seq"]["bleu"] == 0.0
    # sobreajuste en kch->es: sintéticos >> reales
    ov = r["sobreajuste_generalizacion"]
    assert ov["seq2seq_chrf_sinteticos_kch_es"] > ov["seq2seq_chrf_reales_kch_es"] + 15
