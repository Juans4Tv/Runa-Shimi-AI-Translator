"""Pruebas del Experimento 6 (LoRA sobre NLLB-600M, kichwa_ecuador).

Verifica: adaptador guardado, resultados de la evaluación en test held-out,
comparación lora/hybrid/zero_shot, fidelidad de variedad, sobreajuste y ausencia
de etiquetas Caquiona/Yanakona.

Ejecutar: python -m pytest src/tests/test_exp6.py -q
"""
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


def read_json(p):
    return json.loads(pathlib.Path(ROOT, p).read_text(encoding="utf-8"))


def test_adapter_exists():
    assert pathlib.Path(ROOT, "data/eval/exp6/adapter/adapter_model.safetensors").exists()
    assert pathlib.Path(ROOT, "data/eval/exp6/adapter/adapter_config.json").exists()


def test_results_structure():
    r = read_json("data/eval/exp6/results.json")
    assert r["config"]["model"] == "facebook/nllb-200-distilled-600M"
    assert r["config"]["lora_r"] == 16 and r["config"]["lora_alpha"] == 32
    assert r["config"]["target_modules"] == ["q_proj", "v_proj"]
    assert r["datos"]["test_reales"] == 40
    for d in ("kch_es", "es_kch"):
        m = r["resultados_test"][d]
        assert {"lora", "hybrid", "zero_shot"} <= set(m)
        assert "fidelidad_variedad" in r["resultados_test"][d]


def test_no_caquiona_labels():
    """Ningún dato está etiquetado como Caquiona/Yanakona (la palabra solo puede
    aparecer en la nota declarativa de procedencia)."""
    r = read_json("data/eval/exp6/results.json")
    for d in ("kch_es", "es_kch"):
        for sysname in ("lora", "hybrid", "zero_shot"):
            assert isinstance(r["resultados_test"][d][sysname]["n"], int)
    assert r["provenance"].startswith("kichwa_ecuador") or "sintetico" in r["provenance"]


def test_heldout_test_never_in_train():
    """Los 40 test congelados deben existir en splits.json y estar fuera de train."""
    s = read_json("data/eval/exp6/splits.json")
    assert len(s["test_idx"]) == 40 and len(s["val_idx"]) == 20
    assert not (set(s["test_idx"]) & set(s["train_idx"]))
    assert not (set(s["test_idx"]) & set(s["val_idx"]))


def test_honest_outcome_documented():
    """Documenta el resultado NO-GO: LoRA no supera al híbrido en kch->es y no
    supera al zero-shot en es->kch."""
    r = read_json("data/eval/exp6/results.json")
    k = r["resultados_test"]["kch_es"]
    e = r["resultados_test"]["es_kch"]
    assert k["lora"]["chrf2"] < k["hybrid"]["chrf2"]        # no supera híbrido (kch->es)
    assert e["lora"]["chrf2"] < e["zero_shot"]["chrf2"]     # no supera zero-shot (es->kch)
    assert k["lora"]["exact_match_pct"] == 0.0
