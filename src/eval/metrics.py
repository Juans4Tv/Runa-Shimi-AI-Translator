"""Fase 7 - Harness de métricas de evaluación.

Métricas:
- chrF2 (sacrebleu): adecuada para lenguas aglutinantes.
- BLEU (sacrebleu).
- coverage: % de tokens del lado fuente (kichwa o español) cubiertos por un
  vocabulario de referencia (diccionario). Útil para medir cobertura léxica.

Uso:
  python src/eval/metrics.py --predictions path/to/preds.jsonl
      (formato: {"src": ..., "tgt": ..., "pred": ...})
  python src/eval/metrics.py --coverage data/eval/splits/es_kch_test.jsonl --lexicon data/processed/clean/entries_castellano_kichwa.jsonl
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re

import sacrebleu

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent

TOKEN_RE = re.compile(r"[a-zñáéíóúü]+")


def tokenize(s: str) -> list[str]:
    return TOKEN_RE.findall(s.lower())


def load_jsonl(path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def score_predictions(preds: list[dict]) -> dict:
    # sacrebleu corpus_* devuelve 0/100 espurios con este dataset (2.4.0);
    # se usa agregación a nivel de oración (media), robusta y estándar.
    bleus = [sacrebleu.sentence_bleu(p["pred"], [p["tgt"]]).score for p in preds]
    chrf2 = [sacrebleu.sentence_chrf(p["pred"], [p["tgt"]], char_order=2).score for p in preds]
    return {
        "n": len(preds),
        "bleu": round(sum(bleus) / len(bleus), 2) if bleus else 0.0,
        "chrF2": round(sum(chrf2) / len(chrf2), 2) if chrf2 else 0.0,
    }


def coverage(pairs, lexicon_paths: list[pathlib.Path]) -> dict:
    vocab = set()
    for lp in lexicon_paths:
        for r in load_jsonl(lp):
            for k in ("headword", "headword_es"):
                if k in r:
                    vocab.add(r[k].lower())
            for t in r.get("translations_kichwa", []):
                vocab.add(t.lower())
            # esquema de pares (src/tgt): se añaden ambos lados
            for k in ("src", "tgt"):
                if k in r:
                    vocab.add(r[k].lower())
    # tokens del lado fuente
    covered = 0
    total = 0
    per = {}
    for p in pairs:
        toks = tokenize(p["src"])
        total += len(toks)
        for t in toks:
            if t in vocab:
                covered += 1
    per["src_tokens"] = total
    per["src_covered"] = covered
    per["coverage"] = round(covered / total * 100, 2) if total else 0.0
    # tokens del lado objetivo (para referencia)
    tgt_covered = 0
    tgt_total = 0
    for p in pairs:
        for t in tokenize(p["tgt"]):
            tgt_total += 1
            if t in vocab:
                tgt_covered += 1
    per["tgt_tokens"] = tgt_total
    per["tgt_covered"] = tgt_covered
    per["tgt_coverage"] = round(tgt_covered / tgt_total * 100, 2) if tgt_total else 0.0
    return per


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--predictions", type=str, help="JSONL con src/tgt/pred")
    ap.add_argument("--coverage", type=str, help="JSONL de pares para medir cobertura")
    ap.add_argument("--lexicon", type=str, nargs="*", default=[])
    args = ap.parse_args()

    result = {}
    if args.predictions:
        preds = load_jsonl(pathlib.Path(args.predictions))
        result["predictions"] = score_predictions(preds)
    if args.coverage:
        pairs = load_jsonl(pathlib.Path(args.coverage))
        lex = [pathlib.Path(l) for l in args.lexicon]
        result["coverage"] = coverage(pairs, lex)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
