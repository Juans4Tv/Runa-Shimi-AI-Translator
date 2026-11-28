"""Experimento 3 - NLLB-200 distilled 600M zero-shot sobre kichwa_ecuador.

Objetivo: medir capacidad zero-shot de NLLB para oraciones del corpus de
referencia (Parte B ampliada, 167 pares). Comparación NLLB vs híbrido.

IMPORTANTE — incompatibilidad documentada:
- NLLB no tiene código para kichwa ecuatoriano. Se usa `quy_Latn` (quechua
  ayacuchano, Quechua II-C) como proxy: es la variedad quechua más cercana que
  NLLB conoce, pero NO es kichwa ecuatoriano (Quechua II-B) ni Yanakona.
- Esto NO valida NLLB para ninguna variedad; solo mide utilidad sobre el corpus
  de referencia usando el código más próximo disponible.

Sin fine-tuning, sin LoRA, sin datos sintéticos. provenance kichwa_ecuador.

Salida: data/eval/exp3/results.json
"""
from __future__ import annotations

import json
import pathlib
import re
import sys
import time

import torch

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
for p in ("src/translate", "src/rag", "src/analyzer", "src/eval", "src/baseline"):
    sys.path.insert(0, str(ROOT / p))

import baseline as bl_mod  # noqa: E402
import hybrid as hybrid_mod  # noqa: E402
import metrics as m  # noqa: E402

OUT = ROOT / "data" / "eval" / "exp3"
NLLB_ID = "facebook/nllb-200-distilled-600M"
SRC_QUY = "quy_Latn"      # quechua ayacuchano (proxy; NO kichwa ecuatoriano)
SRC_SPA = "spa_Latn"


def load_jsonl(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


def score(preds):
    sc = m.score_predictions(preds)
    exact = sum(1 for p in preds if norm(p["pred"]) == norm(p["tgt"]))
    return {"n": len(preds), "bleu": sc["bleu"], "chrf2": sc["chrF2"],
            "exact_match_pct": round(exact / len(preds) * 100, 2)}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    sents = load_jsonl("data/eval/exp1/parteB_oraciones.jsonl")
    pairs_all = load_jsonl("data/processed/pairs/pairs_translation.jsonl")
    ht = hybrid_mod.build()
    bl = bl_mod.Baseline(pairs_all)

    tok = AutoTokenizer.from_pretrained(NLLB_ID)
    model = AutoModelForSeq2SeqLM.from_pretrained(NLLB_ID).to("cuda")
    model.eval()

    tgt_spa_id = tok.convert_tokens_to_ids(SRC_SPA)
    tgt_quy_id = tok.convert_tokens_to_ids(SRC_QUY)

    results = {}
    for direction in ("kch_es", "es_kch"):
        src_lang = SRC_QUY if direction == "kch_es" else SRC_SPA
        tgt_lang = SRC_SPA if direction == "kch_es" else SRC_QUY
        tgt_id = tgt_spa_id if direction == "kch_es" else tgt_quy_id
        preds = {"nllb": [], "hybrid": []}
        lat = []
        for s in sents:
            src = s["kch"] if direction == "kch_es" else s["es"]
            tgt = s["es"] if direction == "kch_es" else s["kch"]
            preds["hybrid"].append({"src": src, "tgt": tgt, "pred": ht.translate(src, direction)["tgt"]})
            t0 = time.time()
            with torch.no_grad():
                ids = tok(src, return_tensors="pt", truncation=True, max_length=128,
                          src_lang=src_lang, tgt_lang=tgt_lang).to("cuda")
                out = model.generate(
                    **ids, forced_bos_token_id=tgt_id,
                    max_new_tokens=64, num_beams=2, do_sample=False,
                )
            pred = tok.decode(out[0], skip_special_tokens=True).strip()
            lat.append(time.time() - t0)
            preds["nllb"].append({"src": src, "tgt": tgt, "pred": pred})

        results[direction] = {
            "metrics": {k: score(v) for k, v in preds.items()},
            "latency_ms_avg_nllb": round(sum(lat) / len(lat) * 1000, 1),
        }
        # ejemplos 5 mejores/peores de NLLB
        import sacrebleu
        chrf = {i: sacrebleu.sentence_chrf(p["pred"], [p["tgt"]]).score for i, p in enumerate(preds["nllb"])}
        best = sorted(chrf, key=lambda i: -chrf[i])[:5]
        worst = sorted(chrf, key=lambda i: chrf[i])[:5]
        results[direction]["ejemplos"] = {
            "mejores": [{"src": preds["nllb"][i]["src"], "ref": preds["nllb"][i]["tgt"],
                         "pred": preds["nllb"][i]["pred"], "chrF": round(chrf[i], 1)} for i in best],
            "peores": [{"src": preds["nllb"][i]["src"], "ref": preds["nllb"][i]["tgt"],
                        "pred": preds["nllb"][i]["pred"], "chrF": round(chrf[i], 1)} for i in worst],
        }

    summary = {
        "provenance": "kichwa_ecuador",
        "model": NLLB_ID,
        "codigos": {"kichwa_ecuador": "NO DISPONIBLE", "usado_proxy": "quy_Latn (quechua ayacuchano, II-C)",
                    "espanol": "spa_Latn"},
        "incompatibilidad": "NLLB no incluye kichwa ecuatoriano (II-B); se usó quy_Latn (ayacuchano, II-C) como proxy. "
                            "Este experimento NO valida NLLB para Yanakona ni para kichwa ecuatoriano; solo mide cero-shot "
                            "con el código más cercano disponible.",
        "n_oraciones": len(sents),
        "vram_max_MB": round(torch.cuda.max_memory_allocated() / 1e6, 1),
        "resultados": results,
    }
    (OUT / "results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    # imprimir métricas compactas
    for d, r in results.items():
        print(d, {k: v for k, v in r["metrics"].items()}, "lat_ms:", r["latency_ms_avg_nllb"])
    print("vram_MB:", summary["vram_max_MB"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
