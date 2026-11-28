"""Pruebas del Experimento 3 (NLLB-200 distilled 600M zero-shot, kichwa_ecuador).

Verifica el pipeline NLLB zero-shot sobre un subconjunto pequeño y la
documentación de incompatibilidad (quy_Latn como proxy; NLLB no cubre kichwa
ecuatoriano ni Yanakona).

Ejecutar: python -m pytest src/tests/test_exp3.py -q
"""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
for p in ("src/translate", "src/rag", "src/analyzer", "src/eval", "src/baseline", "src/experiments"):
    sys.path.insert(0, str(ROOT / p))


@pytest.fixture(scope="module")
def exp3():
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    sents = [json.loads(l) for l in
             pathlib.Path(ROOT, "data/eval/exp1/parteB_oraciones.jsonl")
             .read_text(encoding="utf-8").splitlines()][:5]
    tok = AutoTokenizer.from_pretrained("facebook/nllb-200-distilled-600M")
    model = AutoModelForSeq2SeqLM.from_pretrained("facebook/nllb-200-distilled-600M").to("cuda")
    model.eval()
    tgt_spa = tok.convert_tokens_to_ids("spa_Latn")
    tgt_quy = tok.convert_tokens_to_ids("quy_Latn")
    out = {}
    import torch
    for direction in ("kch_es", "es_kch"):
        src_lang = "quy_Latn" if direction == "kch_es" else "spa_Latn"
        tgt_lang = "spa_Latn" if direction == "kch_es" else "quy_Latn"
        tgt_id = tgt_spa if direction == "kch_es" else tgt_quy
        preds = []
        for s in sents:
            src = s["kch"] if direction == "kch_es" else s["es"]
            tgt = s["es"] if direction == "kch_es" else s["kch"]
            with torch.no_grad():
                ids = tok(src, return_tensors="pt", src_lang=src_lang, tgt_lang=tgt_lang).to("cuda")
                o = model.generate(**ids, forced_bos_token_id=tgt_id, max_new_tokens=32, num_beams=1)
            pred = tok.decode(o[0], skip_special_tokens=True).strip()
            preds.append({"src": src, "tgt": tgt, "pred": pred})
        out[direction] = preds
    return out


def test_nllb_produces_output(exp3):
    for d in ("kch_es", "es_kch"):
        assert len(exp3[d]) == 5
        for p in exp3[d]:
            assert isinstance(p["pred"], str) and p["pred"]


def test_inputs_are_kichwa_ecuador(exp3):
    blob = ""
    for d in ("kch_es", "es_kch"):
        blob += " ".join(p["src"] + " " + p["tgt"] for p in exp3[d])
    assert "caquiona" not in blob.lower() and "yanakona" not in blob.lower()


def test_results_file_documents_incompatibility():
    p = pathlib.Path(ROOT, "data/eval/exp3/results.json")
    assert p.exists()
    r = json.loads(p.read_text(encoding="utf-8"))
    assert r["model"] == "facebook/nllb-200-distilled-600M"
    assert r["codigos"]["kichwa_ecuador"] == "NO DISPONIBLE"
    assert "quy_Latn" in r["codigos"]["usado_proxy"]
    assert "incompatibilidad" in r
    assert r["provenance"] == "kichwa_ecuador"
    for d in ("kch_es", "es_kch"):
        assert "metrics" in r["resultados"][d]
        assert "nllb" in r["resultados"][d]["metrics"]
        assert "hybrid" in r["resultados"][d]["metrics"]
