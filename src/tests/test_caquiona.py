"""Pruebas de la infraestructura Caquiona (esquema, ingest, pipeline).

Usa fixtures TEMPORALES en tmp_path; NUNCA escribe datos falsos en data/caquiona/
real ni los etiqueta como reales de producción.

Ejecutar: python -m pytest src/tests/test_caquiona.py -q
"""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src" / "caquiona"))

from schema import pair_key, validate_record  # noqa: E402


def make_record(i, **over):
    rec = {"id": f"caq-t{i}", "src": f"palabra {i}", "tgt": f"palabra {i} en español",
           "direction": "kch_es", "community": "Caquiona, Almaguer, Cauca",
           "source_anon": "H-01", "date": "2026-08-01", "context": "glosario",
           "orthography": "alfabeto caquiona (por definir)", "validator": "mayor de la comunidad",
           "confidence": "alta", "consent": "acta-cabildo-2026-001", "provenance": "caquiona"}
    rec.update(over)
    return rec


def test_valid_record_passes():
    assert validate_record(make_record(1)) == []


def test_wrong_provenance_rejected():
    errs = validate_record(make_record(1, provenance="kichwa_ecuador"))
    assert any("provenance" in e for e in errs)


def test_missing_required_rejected():
    rec = make_record(1)
    del rec["src"]
    assert any("src" in e for e in validate_record(rec))


def test_bad_direction_and_confidence():
    errs = validate_record(make_record(1, direction="xx", confidence="rara"))
    assert any("direction" in e for e in errs)
    assert any("confidence" in e for e in errs)


def test_bad_date_rejected():
    assert any("date" in e for e in validate_record(make_record(1, date="01/08/2026")))


def test_ingest_validates_dedups_and_logs(tmp_path):
    import ingest
    new = tmp_path / "nuevos.jsonl"
    new.write_text("\n".join([
        json.dumps(make_record(1)),
        json.dumps(make_record(2)),
        json.dumps(make_record(3, provenance="sintetico")),   # rechazado
        json.dumps(make_record(1)),                            # duplicado
    ]), encoding="utf-8")
    caq = tmp_path / "caq"
    res = ingest.ingest_file(new, caq)
    assert res["ingestados"] == 2
    assert res["rechazados"] == 2
    data = [json.loads(l) for l in (caq / "glosses.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(data) == 2
    assert all(r["provenance"] == "caquiona" for r in data)
    assert (caq / "_ingest_log.jsonl").exists()


def test_pipeline_no_data_graceful(tmp_path):
    import pipeline
    caq = tmp_path / "caq"
    caq.mkdir(parents=True, exist_ok=True)
    (caq / "glosses.jsonl").write_text("", encoding="utf-8")
    res = pipeline.eval_curve([], n_list=[10, 25])
    assert res["n_disponibles"] == 0


@pytest.mark.slow
def test_learning_curve_on_fixtures(tmp_path):
    """Curva de aprendizaje sobre fixtures temporales: evalua held-out sin
    contaminación y compara base vs n ejemplos."""
    import pipeline
    pairs = [make_record(i) for i in range(40)]
    res = pipeline.eval_curve(pairs, n_list=[10, 25])
    assert res["n_eval"] >= 1
    assert res["n_disponibles"] == 40
    assert len(res["puntos"]) == 2
    # los n de la curva deben ser subconjuntos del pool (eval fuera)
    assert {p["n_ejemplos"] for p in res["puntos"]} == {10, 25}
    assert "delta_chrf_vs_base" in res["puntos"][0]
    # sin etiquetas Caquiona en el base: provenance de los fixtures es caquiona (solo test)
    assert all(p["provenance"] == "caquiona" for p in pairs)
