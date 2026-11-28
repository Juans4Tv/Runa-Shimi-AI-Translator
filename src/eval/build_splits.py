"""Fase 7 - Splits train/val/test con semilla fija y sin solape.

Los splits se hacen por FUENTE (src) para evitar que una misma cabecera
aparezca en train y test (sin solape léxico). Se generan splits para:
- translation es_kch
- translation kch_es (invertido)
- gloss kch_es

Salida: data/eval/splits/<set>_{train,val,test}.jsonl + _splits.json
"""
from __future__ import annotations

import json
import pathlib
import random

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
PAIRS = ROOT / "data" / "processed" / "pairs"
OUT = ROOT / "data" / "eval" / "splits"

SEED = 42
TRAIN = 0.8
VAL = 0.1


def load(path: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def split_by_src(items: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    rng = random.Random(SEED)
    # agrupar por src
    by_src: dict[str, list[dict]] = {}
    for it in items:
        by_src.setdefault(it["src"].lower(), []).append(it)
    srcs = list(by_src.keys())
    rng.shuffle(srcs)
    n = len(srcs)
    n_train = int(n * TRAIN)
    n_val = int(n * VAL)
    train_srcs = set(srcs[:n_train])
    val_srcs = set(srcs[n_train:n_train + n_val])
    test_srcs = set(srcs[n_train + n_val:])
    train = [it for s in train_srcs for it in by_src[s]]
    val = [it for s in val_srcs for it in by_src[s]]
    test = [it for s in test_srcs for it in by_src[s]]
    return train, val, test


def save(path: pathlib.Path, items: list[dict]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    translation = load(PAIRS / "pairs_translation.jsonl")
    gloss = load(PAIRS / "pairs_gloss.jsonl")

    es_kch = [p for p in translation if p["direction"] == "es_kch"]
    kch_es = [p for p in translation if p["direction"] == "kch_es"]

    summary = {}
    for name, items in [("es_kch", es_kch), ("kch_es", kch_es), ("gloss_kch_es", gloss)]:
        train, val, test = split_by_src(items)
        save(OUT / f"{name}_train.jsonl", train)
        save(OUT / f"{name}_val.jsonl", val)
        save(OUT / f"{name}_test.jsonl", test)
        summary[name] = {"train": len(train), "val": len(val), "test": len(test), "total": len(items)}
        # verificación de no solape de src entre split test y resto
        test_srcs = {p["src"].lower() for p in test}
        train_srcs = {p["src"].lower() for p in train}
        val_srcs = {p["src"].lower() for p in val}
        overlap_test = test_srcs & (train_srcs | val_srcs)
        summary[name]["overlap_src_test_vs_rest"] = len(overlap_test)

    (OUT / "_splits.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
