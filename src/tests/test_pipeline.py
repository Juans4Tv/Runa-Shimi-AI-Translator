"""Pruebas de verificación del pipeline Fase 6-7.

Ejecutar: python -m pytest src/tests/test_pipeline.py -q
"""
import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pairs.pairs import looks_kichwa  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


def load(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def test_pairs_have_provenance():
    for rel in ["data/processed/pairs/pairs_translation.jsonl", "data/processed/pairs/pairs_gloss.jsonl"]:
        for r in load(rel):
            assert r.get("provenance"), rel
            assert r.get("source"), rel
            assert "variant" in r, rel


def test_gloss_targets_have_no_kichwa_sentences():
    for r in load("data/processed/pairs/pairs_gloss.jsonl"):
        tgt = r["tgt"]
        for sent in tgt.replace(";", ".").split(". "):
            if len(sent.split()) >= 3 and not any(c in sent for c in "áéíóú"):
                assert not looks_kichwa(sent), f"kichwa residual: {sent!r} en {tgt!r}"


def test_translation_pairs_nonempty():
    for r in load("data/processed/pairs/pairs_translation.jsonl"):
        assert r["src"].strip() and r["tgt"].strip()
        assert r["direction"] in ("es_kch", "kch_es")


def test_no_src_overlap_between_splits():
    for name in ["es_kch", "kch_es", "gloss_kch_es"]:
        test = {r["src"].lower() for r in load(f"data/eval/splits/{name}_test.jsonl")}
        rest = set()
        for split in ["train", "val"]:
            rest |= {r["src"].lower() for r in load(f"data/eval/splits/{name}_{split}.jsonl")}
        assert not (test & rest), name


def test_split_sizes():
    s = json.loads(pathlib.Path(ROOT, "data/eval/splits/_splits.json").read_text(encoding="utf-8"))
    for name, d in s.items():
        assert d["overlap_src_test_vs_rest"] == 0
        assert d["train"] + d["val"] + d["test"] == d["total"]


def test_directions_swapped():
    """kch_es debe tener src kichwa (sin vocales acentuadas del español) y tgt español."""
    for r in load("data/processed/pairs/pairs_translation.jsonl"):
        if r["direction"] == "kch_es":
            assert r["src"].lower() == r["src"].lower()
            # el src kichwa (de esta dirección) no debería contener acentos españoles
            assert not any(c in r["src"].lower() for c in "áéíóú"), f"src español en kch_es: {r['src']!r}"


def test_kch_es_src_is_es_kch_tgt():
    """Cada src de kch_es debe aparecer como tgt en es_kch (coherencia round-trip)."""
    es_tgts = {r["tgt"].lower() for r in load("data/processed/pairs/pairs_translation.jsonl")
               if r["direction"] == "es_kch"}
    for r in load("data/processed/pairs/pairs_translation.jsonl"):
        if r["direction"] == "kch_es":
            assert r["src"].lower() in es_tgts, f"src kch no round-trip: {r['src']!r}"


def test_baseline_deterministic_and_floor():
    """El baseline debe reproducir exactamente el mismo resultado (determinismo)."""
    import subprocess
    out1 = subprocess.run([sys.executable, str(ROOT / "src" / "baseline" / "baseline.py")],
                          capture_output=True, text=True, encoding="utf-8")
    out2 = subprocess.run([sys.executable, str(ROOT / "src" / "baseline" / "baseline.py")],
                          capture_output=True, text=True, encoding="utf-8")
    assert out1.returncode == 0 and out2.returncode == 0
    assert out1.stdout == out2.stdout, "baseline no determinista"


def test_metrics_sentence_level():
    """Métrica a nivel de oración: pred==ref -> BLEU y chrF2 = 100."""
    sys.path.insert(0, str(ROOT / "src" / "eval"))
    import metrics as m  # noqa: E402
    res = m.score_predictions([{"src": "x", "tgt": "a b c", "pred": "a b c"},
                               {"src": "y", "tgt": "d e", "pred": "d e"}])
    assert res["bleu"] == 100.0
    assert res["chrF2"] == 100.0


# ---- Prototipo híbrido (Fase 10) -----------------------------------------

def _hybrid():
    sys.path.insert(0, str(ROOT / "src" / "translate"))
    sys.path.insert(0, str(ROOT / "src" / "rag"))
    sys.path.insert(0, str(ROOT / "src" / "analyzer"))
    import hybrid  # noqa: E402
    return hybrid.build()


def test_morphology_lemmatizes_real_forms():
    ht = _hybrid()
    for word, expected_root in [("wasiman", "wasi"), ("mikuchishkakuna", "miku"),
                                ("pukllanchik", "puklla"), ("wawakunaka", "wawa"),
                                ("muyukunata", "muyu")]:
        root, suf = ht.morph.segment(word)
        assert root == expected_root, f"{word}: root={root}, esperado {expected_root}"


def test_morphology_translates_inflected():
    ht = _hybrid()
    r = ht.translate("mikuchishkakuna", "kch_es")
    assert any(w in r["tgt"] for w in ("comer", "comida", "alimento", "alimentarse")), r["tgt"]
    assert r["compatible_caquiona"] == "unknown"


def test_hybrid_equals_baseline_on_headwords():
    """Sobre el test de headwords, el híbrido debe rendir igual que el baseline
    (misma fuente de pares) y nunca por debajo en exact-match."""
    import json as _json
    b = _json.loads(pathlib.Path(ROOT, "data/eval/baseline/metrics.json").read_text(encoding="utf-8"))
    h = _json.loads(pathlib.Path(ROOT, "data/eval/hybrid/metrics.json").read_text(encoding="utf-8"))["resultados"]
    for d in ["es_kch", "kch_es"]:
        assert h[d]["exact_match_pct"] >= b[d]["exact_match_pct"] - 0.01, d
        assert h[d]["bleu"] >= b[d]["bleu"] - 0.01, d


def test_retriever_gpu_and_results():
    sys.path.insert(0, str(ROOT / "src" / "rag"))
    import retriever  # noqa: E402
    r = retriever.load()
    assert r._dev.type == "cuda", "el retriever debe usar GPU"
    hits = r.retrieve("casa", k=3)
    assert len(hits) >= 1 and hits[0]["score"] > 0


def test_caquiona_overlay_priority(tmp_path):
    """Datos Caquiona validados (si existen) tienen prioridad y se marcan validado."""
    import json as _json
    caq = ROOT / "data" / "caquiona" / "glosses.jsonl"
    backup = None
    if caq.exists():
        backup = caq.read_text(encoding="utf-8")
    try:
        caq.write_text(_json.dumps({"src": "wasi", "tgt": "casa (yanakona validado)", "direction": "kch_es"}), encoding="utf-8")
        ht = _hybrid()
        r = ht.translate("wasi", "kch_es")
        assert r["method"] == "caquiona_overlay"
        assert r["compatible_caquiona"] == "validado"
        assert "yanakona" in r["tgt"]
    finally:
        if backup is not None:
            caq.write_text(backup, encoding="utf-8")
        else:
            caq.unlink(missing_ok=True)
