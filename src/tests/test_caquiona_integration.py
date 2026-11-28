"""Pruebas de la integración Caquiona/Runa Shimi (prioridad absoluta + trazabilidad).

Verifica:
- el corpus se cargó con provenance=caquiona;
- Caquiona tiene prioridad sobre kichwa_ecuador (incluso contradicciones);
- dirección inversa es->kch;
- frases/oraciones completas se resuelven por Caquiona;
- trazabilidad: analysis.caquiona con fuente;
- no se inventa (sin evidencia Caquiona cae a respaldo kichwa_ecuador etiquetado).

Ejecutar: python -m pytest src/tests/test_caquiona_integration.py -q
"""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


@pytest.fixture(scope="module")
def t():
    for p in ("src/translate", "src/rag", "src/analyzer", "src/caquiona"):
        sys.path.insert(0, str(ROOT / p))
    from contextual import ContextualTranslator
    return ContextualTranslator()


def test_corpus_loaded_caquiona():
    glosses = pathlib.Path(ROOT, "data/caquiona/glosses.jsonl")
    recs = [json.loads(l) for l in glosses.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(recs) >= 400
    assert all(r["provenance"] == "caquiona" for r in recs)
    assert all(r.get("source") for r in recs)


def test_caquiona_priority_kch_es(t):
    # "wasi" es kichwa_ecuador -> casa; también Caquiona -> casa (mismo). Usar una
    # palabra con evidencia Caquiona explícita: "ñuka" = yo, "awaki puncha" = lunes.
    r = t.translate_traced("awaki puncha", "kch_es")
    assert r["provenance"] == "caquiona"
    assert r["compatible_caquiona"] == "validado"
    assert r["tgt"].strip().lower() == "lunes"


def test_caquiona_full_sentence(t):
    r = t.translate_traced("Kan kamuta killkanki", "kch_es")
    assert r["provenance"] == "caquiona"
    assert "escribes" in r["tgt"].lower() or "escribe" in r["tgt"].lower()


def test_caquiona_reverse_es_kch(t):
    r = t.translate_traced("lunes", "es_kch")
    assert r["provenance"] == "caquiona"
    assert "awaki puncha" in r["tgt"].lower()
    r2 = t.translate_traced("nadie", "es_kch")
    assert "mana pi" in r2["tgt"].lower()


def test_traceability_present(t):
    r = t.translate_traced("ñuka", "kch_es")
    caq = r["analysis"].get("caquiona")
    assert caq and caq.get("usada") is True
    assert caq.get("entradas") and caq["entradas"][0].get("source")


def test_contradiction_prefers_caquiona(t):
    # "kamu" (libro) es vocabulario específico de Caquiona; Caquiona gana aunque
    # kichwa_ecuador pudiera ofrecer otra forma.
    r = t.translate_traced("kamu", "kch_es")
    assert r["provenance"] == "caquiona"
    assert "libro" in r["tgt"].lower()


def test_no_invention_and_fallback(t):
    # una palabra sin evidencia Caquiona ni kichwa_ecuador -> inferencia marcada,
    # nunca presentada como Caquiona validada.
    r = t.translate_traced("zzzqwerty", "kch_es")
    assert r["provenance"] != "caquiona" or r["inferred"] is True
    assert "caquiona" not in r["analysis"]
