"""Experimento 4 - RAG + modelo generativo in-context (kichwa_ecuador).

Objetivo: evaluar si un modelo generativo pequeño (google/mt5-small, en caché HF)
puede usar contexto recuperado por el RAG para traducir oraciones completas,
atacando la brecha oracional de Exp1/1B.

Sin fine-tuning, sin LoRA, sin NLLB (excluido por instrucción). Provenance
kichwa_ecuador en todo. Datos: Parte B ampliada (167 pares verificados).

Comparación sobre el mismo conjunto (ambas direcciones):
  baseline · híbrido · RAG+generativo in-context

El RAG NO es decorativo: las referencias recuperadas (entradas léxicas,
morfología, ejemplos) se insertan en el prompt del modelo generativo.

Salida: data/eval/exp4/{results.json, examples.txt}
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
from retriever import load as load_retriever  # noqa: E402

OUT = ROOT / "data" / "eval" / "exp4"
MAX_REFS = 12


def load_jsonl(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


def fmt_ref(doc: dict) -> str:
    if doc["kind"] == "diccionario_k2c":
        text = doc["text"]
        m = re.match(r"KICHWA (\S+): (.+)", text)
        return f"{m.group(1)} = {m.group(2)}" if m else text[:80]
    if doc["kind"] == "diccionario_c2k":
        text = doc["text"]
        m = re.match(r"ESPAÑOL (\S+): (.+)", text)
        return f"{m.group(1)} = {m.group(2)}" if m else text[:80]
    if doc["kind"] == "morfologia":
        return re.sub(r"MORFOLOGIA ", "", doc["text"])[:80]
    return None


class RAGGen:
    def __init__(self, retriever, max_refs: int = MAX_REFS):
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        self.retriever = retriever
        self.max_refs = max_refs
        self.tok = AutoTokenizer.from_pretrained("google/mt5-small")
        self.model = AutoModelForSeq2SeqLM.from_pretrained("google/mt5-small").to("cuda")
        self.model.eval()

    def context(self, src: str, direction: str) -> list[str]:
        hits = self.retriever.retrieve(src, k=6)
        seen = {h["doc_id"] for h in hits}
        for tok in re.findall(r"[a-zñ]{3,}", src.lower()):
            for h in self.retriever.retrieve(tok, k=1):
                if h["doc_id"] not in seen:
                    hits.append(h)
                    seen.add(h["doc_id"])
        refs = []
        for h in hits:
            r = fmt_ref(h)
            if r:
                refs.append(r)
            if len(refs) >= self.max_refs:
                break
        return refs

    @torch.no_grad()
    def generate(self, src: str, direction: str) -> tuple[str, float]:
        refs = self.context(src, direction)
        if direction == "kch_es":
            prompt = ("Traduce del kichwa al español. Usa estas referencias:\n"
                      + "\n".join(f"- {r}" for r in refs)
                      + f"\nkichwa: {src}\nespañol:")
        else:
            prompt = ("Traduce del español al kichwa. Usa estas referencias:\n"
                      + "\n".join(f"- {r}" for r in refs)
                      + f"\nespañol: {src}\nkichwa:")
        t0 = time.time()
        inputs = self.tok(prompt, return_tensors="pt", truncation=True, max_length=512).to("cuda")
        out = self.model.generate(**inputs, max_new_tokens=64, num_beams=1, do_sample=False)
        pred = self.tok.decode(out[0], skip_special_tokens=True).strip()
        dt = time.time() - t0
        return pred, dt


def score(preds):
    sc = m.score_predictions(preds)
    exact = sum(1 for p in preds if norm(p["pred"]) == norm(p["tgt"]))
    return {"n": len(preds), "bleu": sc["bleu"], "chrf2": sc["chrF2"],
            "exact_match_pct": round(exact / len(preds) * 100, 2)}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    sents = load_jsonl("data/eval/exp1/parteB_oraciones.jsonl")
    pairs_all = load_jsonl("data/processed/pairs/pairs_translation.jsonl")
    ht = hybrid_mod.build()
    bl = bl_mod.Baseline(pairs_all)
    rag = RAGGen(load_retriever())

    lex = ["data/processed/pairs/pairs_translation.jsonl",
           "data/processed/clean/entries_kichwa_castellano.jsonl",
           "data/processed/clean/entries_castellano_kichwa.jsonl"]
    lex_paths = [pathlib.Path(ROOT, l) for l in lex]

    results = {}
    examples = []
    for direction, key_tgt in [("kch_es", "es"), ("es_kch", "kch")]:
        preds = {"baseline": [], "hybrid": [], "rag_gen": []}
        latencies = []
        for s in sents:
            src = s["kch"] if direction == "kch_es" else s["es"]
            tgt = s["es"] if direction == "kch_es" else s["kch"]
            preds["baseline"].append({"src": src, "tgt": tgt, "pred": bl.translate(src, direction)})
            preds["hybrid"].append({"src": src, "tgt": tgt, "pred": ht.translate(src, direction)["tgt"]})
            gen, dt = rag.generate(src, direction)
            latencies.append(dt)
            preds["rag_gen"].append({"src": src, "tgt": tgt, "pred": gen})

        met = {k: score(v) for k, v in preds.items()}
        cov = {}
        for k, v in preds.items():
            cov[k] = m.coverage(v, lex_paths)
        results[direction] = {
            "metrics": met,
            "coverage": cov,
            "latency_ms_avg_rag": round(sum(latencies) / len(latencies) * 1000, 1),
        }
        # ejemplos aciertos/errores (rag_gen por chrF)
        chrf = {i: sacrebleu_sent(p["pred"], p["tgt"]) for i, p in enumerate(preds["rag_gen"])}
        best = sorted(chrf, key=lambda i: -chrf[i])[:5]
        worst = sorted(chrf, key=lambda i: chrf[i])[:5]
        examples.append({"direction": direction,
                         "mejores": [{"src": preds["rag_gen"][i]["src"], "ref": preds["rag_gen"][i]["tgt"],
                                      "pred_rag": preds["rag_gen"][i]["pred"], "chrF": round(chrf[i], 1)} for i in best],
                         "peores": [{"src": preds["rag_gen"][i]["src"], "ref": preds["rag_gen"][i]["tgt"],
                                     "pred_rag": preds["rag_gen"][i]["pred"], "chrF": round(chrf[i], 1)} for i in worst]})

    vram = {"model_params_M": round(sum(p.numel() for p in rag.model.parameters()) / 1e6, 1),
            "max_mem_allocated_MB": round(torch.cuda.max_memory_allocated() / 1e6, 1)}
    summary = {"provenance": "kichwa_ecuador", "model": "google/mt5-small (caché HF)",
               "n_oraciones": len(sents), "vram": vram, "resultados": results, "ejemplos": examples}
    (OUT / "results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "ejemplos"}, ensure_ascii=False, indent=2))
    return 0


def sacrebleu_sent(pred: str, tgt: str) -> float:
    import sacrebleu
    return sacrebleu.sentence_chrf(pred, [tgt], char_order=2).score


if __name__ == "__main__":
    raise SystemExit(main())
