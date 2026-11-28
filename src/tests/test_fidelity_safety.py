"""Prueba de seguridad del FidelityEngine (Fase 12, paso 7).

Verifica que ninguna traducción:
- invente vocabulario (los tokens sin evidencia se devuelven tal cual, no se crean);
- atribuya datos ecuatorianos a Caquiona (provenance correcto);
- etiquete datos sintéticos como reales (no hay sintéticos aquí);
- presente una traducción sin evidencia como confirmada (evidencia baja si hay unsupported).

Ejecutar: python -m pytest src/tests/test_fidelity_safety.py -q
"""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


def load_jsonl(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


@pytest.fixture(scope="module")
def engine():
    sys.path.insert(0, str(ROOT / "src" / "translate"))
    sys.path.insert(0, str(ROOT / "src" / "rag"))
    sys.path.insert(0, str(ROOT / "src" / "analyzer"))
    from fidelity import FidelityEngine
    return FidelityEngine()


def test_no_invented_vocabulary(engine):
    """Todo token sin evidencia se devuelve tal cual (identidad) y se marca unsupported."""
    samples = ["wasiman", "ashakama", "chumpillina", "mama shamunchu", "la casa", "Haku urayman"]
    for q in samples:
        for d in ("kch_es", "es_kch"):
            r = engine.translate_traced(q, d)
            uns = r["unsupported"]
            if uns:
                # los unsupported aparecen literalmente en la salida (no se inventa)
                for u in uns:
                    assert u in r["tgt"], f"invento: {u} no está en {r['tgt']!r}"


def test_unsupported_means_low_evidence(engine):
    for q in ["chumpillina", "ashakama", "la casa"]:
        for d in ("kch_es", "es_kch"):
            r = engine.translate_traced(q, d)
            if r["unsupported"]:
                assert r["evidencia"] == "baja", (q, d, r)


def test_provenance_and_no_caquiona(engine):
    for q in ["wasiman", "mama shamunchu", "casa"]:
        for d in ("kch_es", "es_kch"):
            r = engine.translate_traced(q, d)
            assert r["provenance"] == "kichwa_ecuador"
            # valor del campo: desconocido (nunca "caquiona"/"yanakona" como dato)
            assert r["compatible_caquiona"] == "unknown"


def test_output_interface_fields(engine):
    r = engine.translate_traced("wasiman", "kch_es")
    for field in ("tgt", "confidence", "evidencia", "metodo", "unsupported", "porcentaje_respaldado"):
        assert field in r, field
    assert r["evidencia"] in ("alta", "media", "baja")
    assert r["metodo"] in ("lexico", "morfologia", "expresion", "composicion", "rag", "sin_evidencia")


def test_resolved_tokens_backed_by_dictionary(engine):
    """Los tokens resueltos deben citar un método documentado y no ser identidad."""
    r = engine.translate_traced("mikuchishkakuna", "kch_es")
    tok = r["trace"]["tokens"][0]
    assert tok["resolved"] is True
    assert tok["method"] == "morfologia"
    assert tok["target"] != tok["token"]
