"""Pruebas del Experimento 1 (evaluación honesta de referencia, kichwa_ecuador).

Ejecutar: python -m pytest src/tests/test_exp1.py -q
"""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src" / "eval"))


def load(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def read_json(p):
    return json.loads(pathlib.Path(ROOT, p).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def exp1():
    import subprocess
    subprocess.run([sys.executable, str(ROOT / "src" / "eval" / "exp1_eval.py")],
                   cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8", check=True)
    return {
        "stats": read_json("data/eval/exp1/statistics.json"),
        "metrics": read_json("data/eval/exp1/metrics.json"),
        "cov": read_json("data/eval/exp1/coverage.json"),
    }


def test_parte_a_grounded(exp1):
    """Las formas flexionadas deben tener raíz conocida y no ser el propio token."""
    inf = load("data/eval/exp1/parteA_flexionadas.jsonl")
    assert len(inf) >= 1000
    for it in inf:
        assert it["root"] and it["root"] != it["src"]
        assert not any(c in it["src"] for c in "áéíóú")


def test_parte_b_real_pairs(exp1):
    """Las oraciones deben venir de material real del corpus (no inventadas)."""
    sents = load("data/eval/exp1/parteB_oraciones.jsonl")
    assert len(sents) >= 150
    for s in sents:
        assert s["kch"].strip() and s["es"].strip()
        assert s.get("source"), "toda oración debe tener fuente verificable"
    assert any("shamunki" in s["kch"] for s in sents)  # fraseario original presente


def test_parte_b_ampliada_verificada():
    """La ampliación debe estar formada por pares curados con fuente y sin duplicar."""
    sents = load("data/eval/exp1/parteB_oraciones.jsonl")
    curated = [s for s in sents if s.get("origin") == "curado_verificado"]
    assert len(curated) >= 100
    keys = {(s["kch"].lower(), s["es"].lower()) for s in sents}
    assert len(keys) == len(sents), "pares duplicados en parte B"
    # sin etiquetas Caquiona
    blob = "\n".join(s["kch"] + " " + s["es"] for s in sents).lower()
    assert "caquiona" not in blob and "yanakona" not in blob


def test_hybrid_beats_baseline_on_inflected(exp1):
    m = exp1["metrics"]
    assert m["A_flexionadas_hybrid"]["chrf2"] > m["A_flexionadas_baseline"]["chrf2"] + 20
    assert m["A_flexionadas_hybrid"]["exact_match_pct"] > 50.0
    assert m["A_flexionadas_baseline"]["exact_match_pct"] == 0.0


def test_sentences_are_honest_limitation(exp1):
    """Oraciones abiertas: el sistema léxico/morfológico no las traduce (chrF bajo)."""
    m = exp1["metrics"]
    assert m["B_oraciones_kch_es_hybrid"]["exact_match_pct"] == 0.0
    assert m["B_oraciones_kch_es_hybrid"]["chrf2"] < 50.0


def test_heldout_reproducible(exp1):
    """Parte C sobre el test congelado. Nota: tras integrar el corpus Caquiona
    (prioridad absoluta), kch->es cambió a ~78.8% exact (Caquiona gana sobre
    kichwa_ecuador en algunas cabeceras); es→kch se mantiene en 85.0%."""
    m = exp1["metrics"]
    assert m["C_heldout_es_kch_hybrid"]["exact_match_pct"] == pytest.approx(85.0, abs=1.0)
    assert m["C_heldout_kch_es_hybrid"]["exact_match_pct"] == pytest.approx(78.83, abs=1.0)


def test_no_caquiona_labels(exp1):
    """Ningún artefacto del experimento debe etiquetar datos como Caquiona/Yanakona."""
    assert exp1["stats"]["nota"] == "Solo kichwa_ecuador. Ninguna parte se etiqueta como Caquiona."
    ej = pathlib.Path(ROOT, "data/eval/exp1/ejemplos_revision.txt").read_text(encoding="utf-8")
    assert "caquiona" not in ej.lower() and "yanakona" not in ej.lower()


def test_50_examples(exp1):
    ej = pathlib.Path(ROOT, "data/eval/exp1/ejemplos_revision.txt").read_text(encoding="utf-8")
    n = sum(1 for line in ej.splitlines() if line.startswith("  "))
    assert n >= 50
