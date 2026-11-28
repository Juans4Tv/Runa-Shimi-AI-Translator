"""Experimento 6 - LoRA sobre facebook/nllb-200-distilled-600M (kichwa_ecuador).

Objetivo: comprobar si LoRA puede redirigir el prior de quechua de NLLB hacia
kichwa ecuatoriano y aprender composición con pocos datos.

Configuración:
- Base: facebook/nllb-200-distilled-600M (caché HF), LoRA fp16.
- LoraConfig r=16, alpha=32, target_modules=[q_proj, v_proj], lr=1e-4.
- Early stopping por chrF2 en validación.

Datos (solo kichwa_ecuador / sintetico):
- train: ~127 reales (Parte B) + 500 sintéticas (Exp5A)  -> 627
- val: ~20 reales congeladas
- test: ~40 reales congeladas (NUNCA en train ni en la generación sintética)

Evaluación (test held-out, ambas direcciones):
- chrF2, BLEU, exact-match vs híbrido y NLLB zero-shot.
- sobreajuste: chrF en train vs test.
- fidelidad al kichwa ecuatoriano (detecta ayacuchano: iskay/hamuy/ñuqa...).

Sin presentar como Yanakona; provenance kichwa_ecuador / sintetico.

Salida: data/eval/exp6/{splits.json, adapter/, results.json, examples.txt}
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import re
import sys
import time

import torch

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
for p in ("src/translate", "src/rag", "src/analyzer", "src/eval", "src/baseline"):
    sys.path.insert(0, str(ROOT / p))

OUT = ROOT / "data" / "eval" / "exp6"
MODEL_ID = "facebook/nllb-200-distilled-600M"
QUY, SPA = "quy_Latn", "spa_Latn"   # quy_Latn = tokenizador quechua más próximo (documentado)
SEED = 42


def load_jsonl(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def norm(s):
    return re.sub(r"\s+", " ", s.strip().lower())


# Marcadores de variedad (superficie): ecuatoriano vs ayacuchano
ECU = ["ishkay", "shamu", "ñuka", "shuk", "kawsay", "-rka", "nchik", "chu", "shina", "lla"]
AYA = ["iskay", "hamu", "ñuqa", "suk", "kawsay", "-rqan", "nchis", "chu", "hina", "lla"]


def variety_fidelity(texts: list[str]) -> dict:
    ecu = aya = 0
    for t in texts:
        low = t.lower()
        e = sum(1 for m in ECU if m in low)
        a = sum(1 for m in AYA if m in low)
        if e > a:
            ecu += 1
        elif a > e:
            aya += 1
    n = len(texts) or 1
    return {"salidas_con_marcador_ecuatoriano_pct": round(ecu / n * 100, 1),
            "salidas_con_marcador_ayacuchano_pct": round(aya / n * 100, 1)}


def score(preds):
    import metrics as m
    sc = m.score_predictions(preds)
    exact = sum(1 for p in preds if norm(p["pred"]) == norm(p["tgt"]))
    return {"n": len(preds), "bleu": sc["bleu"], "chrf2": sc["chrF2"],
            "exact_match_pct": round(exact / len(preds) * 100, 2)}


def build_splits() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    real = load_jsonl("data/eval/exp1/parteB_oraciones.jsonl")
    rng = random.Random(SEED)
    idx = list(range(len(real)))
    rng.shuffle(idx)
    n_test, n_val = 40, 20
    test_i = idx[:n_test]
    val_i = idx[n_test:n_test + n_val]
    train_i = idx[n_test + n_val:]
    splits = {
        "train": [real[i] for i in train_i],
        "val": [real[i] for i in val_i],
        "test": [real[i] for i in test_i],
        "train_idx": train_i, "val_idx": val_i, "test_idx": test_i,
    }
    splits["sinteticas_train"] = load_jsonl("data/sintetico/synthetic_500.jsonl")
    (OUT / "splits.json").write_text(json.dumps(
        {k: v for k, v in splits.items() if k not in ("train", "val", "test", "sinteticas_train")},
        ensure_ascii=False, indent=2), encoding="utf-8")
    return splits


def tokenize_pair(tok, src, tgt, src_lang, tgt_lang):
    tok.src_lang = src_lang
    tok.tgt_lang = tgt_lang
    enc = tok(src, text_target=tgt, return_tensors="pt", padding=True,
              truncation=True, max_length=128)
    return enc["input_ids"], enc["labels"]


def build_train_examples(splits) -> list[dict]:
    """Devuelve ejemplos (src, tgt, src_lang, tgt_lang). Direcciones duplicadas."""
    ex = []
    def add(real_list, tag):
        for s in real_list:
            ex.append({"src": s["kch"], "tgt": s["es"], "src_lang": QUY, "tgt_lang": SPA, "tag": tag})
            ex.append({"src": s["es"], "tgt": s["kch"], "src_lang": SPA, "tgt_lang": QUY, "tag": tag})
    add(splits["train"], "real")
    for s in splits["sinteticas_train"]:
        ex.append({"src": s["kch"], "tgt": s["es"], "src_lang": QUY, "tgt_lang": SPA, "tag": "sintetico"})
        ex.append({"src": s["es"], "tgt": s["kch"], "src_lang": SPA, "tgt_lang": QUY, "tag": "sintetico"})
    return ex


def train_loop(model, tok, train_ex, val_ex, epochs=8, lr=1e-4, batch=8, patience=3):
    from torch.optim import AdamW
    opt = AdamW(model.parameters(), lr=lr)
    # separar por dirección para batches homogéneos de idioma
    dirs = {}
    for be in train_ex:
        dirs.setdefault((be["src_lang"], be["tgt_lang"]), []).append(be)
    best_chrf, best_state, no_improve = -1, None, 0
    history = []
    for ep in range(epochs):
        model.train()
        rng = random.Random(SEED + ep)
        batches = []
        for key, items in dirs.items():
            rng.shuffle(items)
            batches += [(key, items[i:i + batch]) for i in range(0, len(items), batch)]
        rng.shuffle(batches)
        total_loss, n = 0.0, 0
        t0 = time.time()
        for (sl, tl), b in batches:
            tok.src_lang, tok.tgt_lang = sl, tl
            enc = tok([x["src"] for x in b], text_target=[x["tgt"] for x in b],
                      return_tensors="pt", padding=True, truncation=True, max_length=128)
            input_ids, labels = enc["input_ids"].to(model.device), enc["labels"].to(model.device)
            with torch.autocast("cuda", dtype=torch.float16):
                out = model(input_ids=input_ids, labels=labels)
            loss = out.loss
            total_loss += float(loss.detach())
            n += 1
            opt.zero_grad()
            loss.backward()
            opt.step()
        avg_loss = total_loss / max(n, 1)
        val_chrf = eval_chrf(model, tok, val_ex)
        history.append({"epoch": ep, "loss": round(avg_loss, 4), "val_chrf": round(val_chrf, 2)})
        print(f"epoch {ep}: loss={avg_loss:.4f} val_chrf={val_chrf:.2f} ({time.time()-t0:.0f}s)")
        if val_chrf > best_chrf:
            best_chrf = val_chrf
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            no_improve = 0
        else:
            no_improve += 1
            if no_improve >= patience:
                print("early stopping")
                break
    if best_state:
        model.load_state_dict(best_state)
    (OUT / "history.json").write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
    return history


def eval_chrf(model, tok, val_ex, sample=None):
    import sacrebleu
    model.eval()
    if sample is not None:
        val_ex = val_ex[:sample]
    hyps, refs = [], []
    with torch.no_grad():
        for be in val_ex:
            tok.src_lang, tok.tgt_lang = be["src_lang"], be["tgt_lang"]
            ids = tok(be["src"], return_tensors="pt", truncation=True, max_length=128).to(model.device)
            out = model.generate(**ids, forced_bos_token_id=tok.convert_tokens_to_ids(be["tgt_lang"]),
                                 max_new_tokens=64, num_beams=1, do_sample=False)
            hyps.append(tok.decode(out[0], skip_special_tokens=True))
            refs.append(be["tgt"])
    scores = [sacrebleu.sentence_chrf(h, [r]).score for h, r in zip(hyps, refs)]
    return sum(scores) / len(scores) if scores else 0.0


def predict(model, tok, src, src_lang, tgt_lang):
    model.eval()
    with torch.no_grad():
        tok.src_lang, tok.tgt_lang = src_lang, tgt_lang
        ids = tok(src, return_tensors="pt", truncation=True, max_length=128).to(model.device)
        out = model.generate(**ids, forced_bos_token_id=tok.convert_tokens_to_ids(tgt_lang),
                             max_new_tokens=64, num_beams=1, do_sample=False)
        return tok.decode(out[0], skip_special_tokens=True).strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--r", type=int, default=16)
    ap.add_argument("--alpha", type=int, default=32)
    ap.add_argument("--train", action="store_true", help="ejecutar entrenamiento LoRA")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    splits = build_splits()
    train_ex = build_train_examples(splits)
    val_ex = []
    for s in splits["val"]:
        val_ex.append({"src": s["kch"], "tgt": s["es"], "src_lang": QUY, "tgt_lang": SPA})
        val_ex.append({"src": s["es"], "tgt": s["kch"], "src_lang": SPA, "tgt_lang": QUY})
    print(f"train={len(train_ex)} (reales+sinteticas), val={len(val_ex)}, test_reales={len(splits['test'])}")

    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    from peft import LoraConfig, get_peft_model, PeftModel

    tok = AutoTokenizer.from_pretrained(MODEL_ID)

    adapter_dir = OUT / "adapter"
    if args.train:
        base = AutoModelForSeq2SeqLM.from_pretrained(MODEL_ID).to("cuda")
        cfg = LoraConfig(task_type="SEQ_2_SEQ_LM", r=args.r, lora_alpha=args.alpha,
                         target_modules=["q_proj", "v_proj"], lora_dropout=0.05)
        model = get_peft_model(base, cfg)
        model.print_trainable_parameters()
        history = train_loop(model, tok, train_ex, val_ex, epochs=args.epochs, lr=args.lr, batch=args.batch)
        model.save_pretrained(adapter_dir)
        tok.save_pretrained(adapter_dir)
        print("adapter guardado en", adapter_dir)
    else:
        history = json.loads((OUT / "history.json").read_text(encoding="utf-8"))
        print("adapter cargado desde", adapter_dir)

    # IMPORTANTE: para una comparación limpia se cargan DOS modelos base
    # INDEPENDIENTES (get_peft_model/from_pretrained comparten el objeto base en
    # memoria, lo que invalidaría el zero-shot). LoRA se fusiona con merge_and_unload.
    zero_base = AutoModelForSeq2SeqLM.from_pretrained(MODEL_ID).to("cuda").eval()
    lora_base = AutoModelForSeq2SeqLM.from_pretrained(MODEL_ID).to("cuda").eval()
    lora_model = PeftModel.from_pretrained(lora_base, adapter_dir).merge_and_unload().to("cuda").eval()
    base = zero_base  # referencia zero-shot

    # ---------------- evaluación en test held-out ---------------------------
    test = splits["test"]
    # híbrido (referencia)
    import hybrid as hybrid_mod
    ht = hybrid_mod.build()
    # NLLB zero-shot (base sin LoRA)
    preds = {"lora": {"kch_es": [], "es_kch": []}, "hybrid": {"kch_es": [], "es_kch": []},
             "zero_shot": {"kch_es": [], "es_kch": []}}
    for s in test:
        k, e = s["kch"], s["es"]
        preds["hybrid"]["kch_es"].append({"src": k, "tgt": e, "pred": ht.translate(k, "kch_es")["tgt"]})
        preds["hybrid"]["es_kch"].append({"src": e, "tgt": k, "pred": ht.translate(e, "es_kch")["tgt"]})
        preds["lora"]["kch_es"].append({"src": k, "tgt": e, "pred": predict(lora_model, tok, k, QUY, SPA)})
        preds["lora"]["es_kch"].append({"src": e, "tgt": k, "pred": predict(lora_model, tok, e, SPA, QUY)})
        preds["zero_shot"]["kch_es"].append({"src": k, "tgt": e, "pred": predict(base, tok, k, QUY, SPA)})
        preds["zero_shot"]["es_kch"].append({"src": e, "tgt": k, "pred": predict(base, tok, e, SPA, QUY)})

    results = {}
    for direction in ("kch_es", "es_kch"):
        results[direction] = {k: score(v[direction]) for k, v in preds.items()}
        results[direction]["fidelidad_variedad"] = {
            "lora": variety_fidelity([p["pred"] for p in preds["lora"][direction]]),
            "zero_shot": variety_fidelity([p["pred"] for p in preds["zero_shot"][direction]]),
        }
    # sobreajuste: chrF en train (muestra) vs test para LoRA
    sample_train = train_ex[:60]
    train_chrf = eval_chrf(lora_model, tok, sample_train)
    results["sobreajuste"] = {"chrF_train_muestra_60": round(train_chrf, 2),
                              "chrF_test_kch_es": results["kch_es"]["lora"]["chrf2"],
                              "chrF_test_es_kch": results["es_kch"]["lora"]["chrf2"]}

    # ejemplos
    lines = []
    for direction in ("kch_es", "es_kch"):
        import sacrebleu
        chrf = {i: sacrebleu.sentence_chrf(p["pred"], [p["tgt"]]).score
                for i, p in enumerate(preds["lora"][direction])}
        best = sorted(chrf, key=lambda i: -chrf[i])[:5]
        worst = sorted(chrf, key=lambda i: chrf[i])[:5]
        lines.append(f"=== {direction} ACIERTOS (LoRA) ===")
        for i in best:
            lines.append(f"  {preds['lora'][direction][i]['src'][:38]} | ref: {preds['lora'][direction][i]['tgt'][:38]} | lora: {preds['lora'][direction][i]['pred'][:38]} | chrF {chrf[i]:.1f}")
        lines.append(f"=== {direction} ERRORES (LoRA) ===")
        for i in worst:
            lines.append(f"  {preds['lora'][direction][i]['src'][:38]} | ref: {preds['lora'][direction][i]['tgt'][:38]} | lora: {preds['lora'][direction][i]['pred'][:38]} | chrF {chrf[i]:.1f}")
    (OUT / "examples.txt").write_text("\n".join(lines), encoding="utf-8")

    summary = {
        "config": {"model": MODEL_ID, "lora_r": args.r, "lora_alpha": args.alpha,
                   "target_modules": ["q_proj", "v_proj"], "lr": args.lr, "epochs": len(history),
                   "fp16": True, "codigo_kichwa": "quy_Latn (proxy, documentado)"},
        "datos": {"train": len(train_ex), "val": len(val_ex), "test_reales": len(test)},
        "provenance": "kichwa_ecuador (reales) + sintetico (train sintéticas); nunca caquiona/yanacona",
        "history": history[-3:],
        "resultados_test": results,
    }
    (OUT / "results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "history"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
