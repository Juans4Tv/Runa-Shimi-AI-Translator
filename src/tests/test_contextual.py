"""Pruebas del traductor contextual (Fase "build"): conjugación, SOV, inferencia.

Ejecutar: python -m pytest src/tests/test_contextual.py -q
"""
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


@pytest.fixture(scope="module")
def t():
    sys.path.insert(0, str(ROOT / "src" / "translate"))
    sys.path.insert(0, str(ROOT / "src" / "rag"))
    sys.path.insert(0, str(ROOT / "src" / "analyzer"))
    from contextual import ContextualTranslator
    return ContextualTranslator()


def test_person_conjugation_kch_es(t):
    # miku/tushu atestiguados en Caquiona -> regla de conjugación Caquiona
    assert "como" in t.translate_traced("mikuni", "kch_es")["tgt"]
    assert "comemos" in t.translate_traced("mikunchik", "kch_es")["tgt"]
    assert "baila" in t.translate_traced("tushun", "kch_es")["tgt"]


def test_desiderative_and_construction(t):
    assert "quiero" in t.translate_traced("Miku-sha nini", "kch_es")["tgt"]
    assert "ganas" in t.translate_traced("ñami mikunayan", "kch_es")["tgt"]


def test_es_kch_sov_and_agreement(t):
    r = t.translate_traced("yo como", "es_kch")
    assert "ñuka" in r["tgt"] and "mikuni" in r["tgt"]
    r2 = t.translate_traced("el niño come", "es_kch")
    assert "wawa" in r2["tgt"] and "mikun" in r2["tgt"]


def test_always_produces_translation(t):
    """El motor contextual no deja la frase sin traducir (siempre intenta inferir)."""
    for q in ["ashakama", "chumpillina", "vamos", "Ama wakay-chu"]:
        r = t.translate_traced(q, "kch_es")
        assert r["tgt"].strip(), q


def test_interface_fields(t):
    r = t.translate_traced("wasiman", "kch_es")
    for f in ("tgt", "confidence", "method", "evidence", "inferred", "analysis", "unsupported"):
        assert f in r, f
    assert r["provenance"] == "caquiona"  # regla de caso sobre tallo Caquiona
    assert r["compatible_caquiona"] in ("validado", "referencia")
    # una palabra sin evidencia Caquiona conserva provenance kichwa_ecuador
    r2 = t.translate_traced("chumpillina", "kch_es")
    assert r2["provenance"] == "kichwa_ecuador"


def test_overlay_priority(tmp_path, monkeypatch):
    """El overlay Caquiona, si existiera, tendría prioridad."""
    sys.path.insert(0, str(ROOT / "src" / "translate"))
    sys.path.insert(0, str(ROOT / "src" / "rag"))
    sys.path.insert(0, str(ROOT / "src" / "analyzer"))
    from contextual import ContextualTranslator
    caq = pathlib.Path(ROOT, "data/caquiona/glosses.jsonl")
    backup = None
    if caq.exists():
        backup = caq.read_text(encoding="utf-8")
    try:
        import json
        caq.write_text(json.dumps({"src": "wasi", "tgt": "casa (yanakona)", "direction": "kch_es"}), encoding="utf-8")
        tt = ContextualTranslator()
        r = tt.translate_traced("wasi", "kch_es")
        assert r["compatible_caquiona"] == "validado"
        assert "yanakona" in r["tgt"]
    finally:
        if backup is not None:
            caq.write_text(backup, encoding="utf-8")
        else:
            caq.unlink(missing_ok=True)


def test_roundtrip_consistency(t):
    """es->kch->es debe devolver lo mismo cuando hay equivalencia canónica."""
    for es in ("casa", "comer", "amar", "trabajar", "abandonar", "hermoso", "ver", "hablar"):
        kch = t.translate_traced(es, "es_kch")["tgt"].split(",")[0].strip().split()[0]
        back = t.translate_traced(kch, "kch_es")["tgt"].split(",")[0].strip().split()[0]
        assert back == es or es in back or back in es, (es, kch, back)


def test_ambiguous_low_confidence(t):
    """Una palabra ambigua (múltiples traducciones) no debe tener confianza alta."""
    r = t.translate_traced("casa", "es_kch")
    assert r["confidence"] < 0.9, r
