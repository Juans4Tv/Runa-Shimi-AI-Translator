"""Experimento 7 - ¿Pueden los sintéticos enseñar composición?

Componente compositivo: char-seq2seq (GRU) entrenado EXCLUSIVAMENTE con las
5.500 frases sintéticas controladas (provenance=sintetico), por dirección.
NO usa NLLB/LoRA/mT5. Las 167 oraciones reales quedan FUERA del entrenamiento
y se usan SOLO para evaluación.

Compara sobre las 167 reales (ambas direcciones):
  1) híbrido actual
  2) híbrido + sintéticos (RAG/índices aumentados)
  3) componente compositivo (seq2seq entrenado con sintéticos)
  4) ensamble seq2seq + híbrido

Métricas: chrF2, BLEU, exact-match; generalización (test real) y sobreajuste
(perf en sintéticos de entrenamiento vs test real).

Salida: data/eval/exp7/{results.json, examples.txt}
"""
from __future__ import annotations

import json
import pathlib
import random
import re
import sys

import torch
import torch.nn as nn

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
for p in ("src/translate", "src/rag", "src/analyzer", "src/eval"):
    sys.path.insert(0, str(ROOT / p))

import hybrid as hybrid_mod  # noqa: E402
import metrics as m  # noqa: E402

OUT = ROOT / "data" / "eval" / "exp7"
SEED = 7
PAD, SOS, EOS, UNK = 0, 1, 2, 3


def load_jsonl(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def norm(s):
    return re.sub(r"\s+", " ", s.strip().lower())


def score(preds):
    sc = m.score_predictions(preds)
    exact = sum(1 for p in preds if norm(p["pred"]) == norm(p["tgt"]))
    return {"n": len(preds), "bleu": sc["bleu"], "chrf2": sc["chrF2"],
            "exact_match_pct": round(exact / len(preds) * 100, 2)}


class CharVocab:
    def __init__(self, texts):
        chars = set()
        for t in texts:
            chars.update(t)
        self.stoi = {c: i + 4 for i, c in enumerate(sorted(chars))}
        self.itos = {i: c for c, i in self.stoi.items()}
        self.itos[PAD], self.itos[SOS], self.itos[EOS], self.itos[UNK] = "<PAD>", "<SOS>", "<EOS>", "<UNK>"
        self.vsize = len(self.stoi) + 4

    def enc(self, s, maxlen=48):
        ids = [SOS] + [self.stoi.get(c, UNK) for c in s] + [EOS]
        return ids[:maxlen]

    def dec(self, ids):
        out = []
        for i in ids:
            c = self.itos.get(i, "<UNK>")
            if c in ("<PAD>", "<SOS>", "<EOS>"):
                continue
            out.append(c)
        return "".join(out)


class Seq2Seq(nn.Module):
    def __init__(self, vsize, emb=64, hid=256):
        super().__init__()
        self.emb = nn.Embedding(vsize, emb, padding_idx=PAD)
        self.enc = nn.GRU(emb, hid, batch_first=True)
        self.dec = nn.GRU(emb, hid, batch_first=True)
        self.out = nn.Linear(hid, vsize)

    def encode(self, x):
        e = self.emb(x)
        _, h = self.enc(e)
        return h

    def forward(self, x, y, teacher=0.8):
        h = self.encode(x)
        h = h.unsqueeze(0) if h.dim() == 2 else h
        batch = x.size(0)
        dec_in = torch.full((batch, 1), SOS, dtype=torch.long, device=x.device)
        logits, h_use = [], h
        for t in range(y.size(1)):
            e = self.emb(dec_in)
            o, h_use = self.dec(e, h_use)
            logits.append(self.out(o))
            nxt = y[:, t:t + 1] if torch.rand(1).item() < teacher and t < y.size(1) else logits[-1].argmax(-1)
            dec_in = nxt
        return torch.cat(logits, dim=1)

    def greedy(self, x, maxlen=48):
        self.eval()
        with torch.no_grad():
            h = self.encode(x)
            h = h.unsqueeze(0) if h.dim() == 2 else h
            dec_in = torch.full((x.size(0), 1), SOS, dtype=torch.long, device=x.device)
            out_ids = []
            for _ in range(maxlen):
                e = self.emb(dec_in)
                o, h = self.dec(e, h)
                tok = self.out(o).argmax(-1)
                out_ids.append(tok)
                dec_in = tok
                if (tok == EOS).all():
                    break
            return torch.cat(out_ids, dim=1)


def train_model(pairs, epochs=15, lr=1e-3, batch=128, seed=SEED):
    """pairs: lista (src, tgt). Devuelve (modelo, vocab, histórico, chrF val sintética)."""
    rng = random.Random(seed)
    texts = [s for p in pairs for s in p]
    vocab = CharVocab(texts)
    data = [(vocab.enc(s), vocab.enc(t)) for s, t in pairs]
    rng.shuffle(data)
    n_val = max(1, int(len(data) * 0.05))
    val = data[:n_val]
    train = data[n_val:]
    model = Seq2Seq(vocab.vsize).to("cuda")
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    lossf = nn.CrossEntropyLoss(ignore_index=PAD)
    history = []
    import sacrebleu
    for ep in range(epochs):
        model.train()
        rng.shuffle(train)
        tot = 0.0
        for i in range(0, len(train), batch):
            chunk = train[i:i + batch]
            xs = [c[0] for c in chunk]
            ys = [c[1] for c in chunk]
            mx = max(len(c) for c in xs); my = max(len(c) for c in ys)
            x = torch.tensor([c + [PAD] * (mx - len(c)) for c in xs], device="cuda")
            y = torch.tensor([c + [PAD] * (my - len(c)) for c in ys], device="cuda")
            opt.zero_grad()
            logits = model(x, y)
            loss = lossf(logits.reshape(-1, vocab.vsize), y.reshape(-1))
            loss.backward()
            opt.step()
            tot += float(loss)
        # chrF en val sintética
        model.eval()
        hyps = []
        refs = []
        with torch.no_grad():
            for s, t in val[:64]:
                x = torch.tensor([s], device="cuda")
                g = model.greedy(x)[0].tolist()
                hyps.append(vocab.dec(g))
                refs.append(vocab.dec(t))
        vc = sum(sacrebleu.sentence_chrf(h, [r]).score for h, r in zip(hyps, refs)) / max(len(hyps), 1)
        history.append({"epoch": ep, "loss": round(tot / max(len(train) // batch, 1), 3), "val_chrf": round(vc, 2)})
    return model, vocab, history


def decode_pair(model, vocab, src):
    x = torch.tensor([vocab.enc(src)], device="cuda")
    ids = model.greedy(x)[0].tolist()
    return vocab.dec(ids)


def build_hybrid_with_synthetics(synth):
    """Híbrido aumentado con sintéticos (RAG + índices exactos)."""
    ht = hybrid_mod.build()
    for s in synth:
        k, e = norm(s["kch"]), norm(s["es"])
        ht.kch2es.setdefault(k, []).append(e)
        ht.es2kch.setdefault(e, []).append(k)
    import retriever as retriever_mod
    docs = retriever_mod.build_documents()
    for i, s in enumerate(synth):
        docs.append({"id": f"sint7:{i}", "kind": "sintetico",
                     "headword": s["kch"], "text": f"SINTETICO {s['kch']} = {s['es']}"})
    from sklearn.feature_extraction.text import TfidfVectorizer
    texts = [d["text"] for d in docs]
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=1, sublinear_tf=True)
    mat = vec.fit_transform(texts).toarray()
    ht.retriever = retriever_mod.Retriever(docs, vec, mat)
    return ht


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    synth = load_jsonl("data/sintetico/synthetic_5500.jsonl")
    real = load_jsonl("data/eval/exp1/parteB_oraciones.jsonl")
    assert len(synth) == 5500

    kch_es = [(s["kch"], s["es"]) for s in synth]
    es_kch = [(s["es"], s["kch"]) for s in synth]

    print("entrenando seq2seq kch->es ...")
    m_ke, v_ke, h_ke = train_model(kch_es)
    print("entrenando seq2seq es->kch ...")
    m_ek, v_ek, h_ek = train_model(es_kch)

    ht = hybrid_mod.build()
    ht_syn = build_hybrid_with_synthetics(synth)

    def seq2seq_translate(src, direction):
        model, vocab = (m_ke, v_ke) if direction == "kch_es" else (m_ek, v_ek)
        return decode_pair(model, vocab, src)

    preds = {"hybrid": {"kch_es": [], "es_kch": []},
             "hybrid_sintetico": {"kch_es": [], "es_kch": []},
             "seq2seq": {"kch_es": [], "es_kch": []},
             "ensamble": {"kch_es": [], "es_kch": []}}
    for s in real:
        k, e = s["kch"], s["es"]
        for direction, src, tgt in [("kch_es", k, e), ("es_kch", e, k)]:
            p_hy = ht.translate(src, direction)["tgt"]
            p_hs = ht_syn.translate(src, direction)["tgt"]
            p_sq = seq2seq_translate(src, direction)
            # ensamble: seq2seq si es no-degenerada; si no, híbrido
            p_en = p_sq if (p_sq and norm(p_sq) != norm(src) and len(p_sq) >= 2) else p_hy
            preds["hybrid"][direction].append({"src": src, "tgt": tgt, "pred": p_hy})
            preds["hybrid_sintetico"][direction].append({"src": src, "tgt": tgt, "pred": p_hs})
            preds["seq2seq"][direction].append({"src": src, "tgt": tgt, "pred": p_sq})
            preds["ensamble"][direction].append({"src": src, "tgt": tgt, "pred": p_en})

    results = {}
    for direction in ("kch_es", "es_kch"):
        results[direction] = {k: score(v[direction]) for k, v in preds.items()}

    # sobreajuste / generalización: perf del seq2seq en sintéticos vs reales
    import sacrebleu
    def chrf_on(pairs, model, vocab):
        s = [sacrebleu.sentence_chrf(decode_pair(model, vocab, src), [tgt]).score for src, tgt in pairs[:100]]
        return round(sum(s) / len(s), 2)
    ov = {"seq2seq_chrf_sinteticos_kch_es": chrf_on(kch_es, m_ke, v_ke),
          "seq2seq_chrf_sinteticos_es_kch": chrf_on(es_kch, m_ek, v_ek),
          "seq2seq_chrf_reales_kch_es": results["kch_es"]["seq2seq"]["chrf2"],
          "seq2seq_chrf_reales_es_kch": results["es_kch"]["seq2seq"]["chrf2"]}

    summary = {
        "experimento": "Exp7 - composición con sintéticos",
        "provenance": "sintetico (train seq2seq y aumento) + kichwa_ecuador (167 reales eval, nunca entrenadas); nunca caquiona/yanacona",
        "sinteticas_train": len(synth),
        "reales_eval": len(real),
        "hist_kch_es": h_ke[-3:], "hist_es_kch": h_ek[-3:],
        "sobreajuste_generalizacion": ov,
        "resultados": results,
    }
    (OUT / "results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    # ejemplos
    lines = []
    for direction in ("kch_es", "es_kch"):
        chrf = {i: sacrebleu.sentence_chrf(p["pred"], [p["tgt"]]).score for i, p in enumerate(preds["seq2seq"][direction])}
        best = sorted(chrf, key=lambda i: -chrf[i])[:5]
        worst = sorted(chrf, key=lambda i: chrf[i])[:5]
        lines.append(f"=== {direction} MEJORES seq2seq ===")
        for i in best:
            p = preds["seq2seq"][direction][i]
            lines.append(f"  {p['src'][:32]} | ref {p['tgt'][:32]} | seq {p['pred'][:32]} | chrF {chrf[i]:.1f}")
        lines.append(f"=== {direction} PEORES seq2seq ===")
        for i in worst:
            p = preds["seq2seq"][direction][i]
            lines.append(f"  {p['src'][:32]} | ref {p['tgt'][:32]} | seq {p['pred'][:32]} | chrF {chrf[i]:.1f}")
    (OUT / "examples.txt").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if not str(k).startswith("hist")}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
