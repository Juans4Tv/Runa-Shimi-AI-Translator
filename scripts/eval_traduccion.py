#!/usr/bin/env python3
"""T2/T3 — Evaluación de traducción sobre pares con referencia del corpus.

Lee `data/caquiona/glosses.jsonl` (406 registros), toma una muestra determinista
(semilla fija) y consulta el endpoint /translate en ambas direcciones.

Salida: evidencia/metricas_traduccion.csv
Uso:
  TRANSLATOR_URL=http://45.231.184.246:3000/traductor \
    python3 scripts/eval_traduccion.py --n 40 --seed 42

chrF/BLEU requieren `pip install sacrebleu`; si falta, las columnas quedan vacías.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common_eval as ce  # noqa: E402

FIELDS = [
    "id", "direccion", "fuente", "referencia", "salida", "capa_resolucion",
    "metodo", "score", "acierto", "chrf", "bleu", "latencia_ms", "latencia_http_ms",
]


def evaluate(base_url: str, corpus: Path, n: int, seed: int, out: Path) -> list[dict]:
    records = ce.load_corpus(corpus)
    sample = ce.sample_pairs(records, n=n, seed=seed)
    rows: list[dict] = []

    pairs = []
    for i, rec in enumerate(sample, start=1):
        pairs.append((f"CAQ-{i:03d}-KE", "kch_es", rec["src"], rec["tgt"]))
        pairs.append((f"CAQ-{i:03d}-EK", "es_kch", rec["tgt"], rec["src"]))

    for pid, direction, source, reference in pairs:
        row = {
            "id": pid, "direccion": direction, "fuente": source,
            "referencia": reference, "salida": "", "capa_resolucion": "ERROR",
            "metodo": "", "score": "", "acierto": 0, "chrf": "", "bleu": "",
            "latencia_ms": "", "latencia_http_ms": "",
        }
        try:
            resp, http_ms = ce.translate(base_url, source, direction)
            salida = resp.get("translation", "") or ""
            chrf, bleu = ce.metrics_chrf_bleu(salida, reference)
            row.update({
                "salida": salida,
                "metodo": resp.get("method", ""),
                "capa_resolucion": ce.method_layer(resp.get("method")),
                "score": resp.get("confidence", ""),
                "acierto": 1 if ce.norm(salida) == ce.norm(reference) else 0,
                "chrf": "" if chrf is None else chrf,
                "bleu": "" if bleu is None else bleu,
                "latencia_ms": resp.get("latency_ms", ""),
                "latencia_http_ms": round(http_ms, 2),
            })
        except Exception as exc:  # noqa: BLE001
            row["salida"] = f"ERROR: {exc}"
        rows.append(row)

    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return rows


def summarize(rows: list[dict], out: Path) -> None:
    total = len(rows)
    ok = sum(int(r["acierto"]) for r in rows)
    print(f"\n== RESUMEN ({out}) ==")
    print(f"pares evaluados: {total}  | exact match global: {ok}/{total} = {100*ok/total:.1f}%")
    for direction in ("kch_es", "es_kch"):
        sub = [r for r in rows if r["direccion"] == direction]
        if not sub:
            continue
        acc = sum(int(r["acierto"]) for r in sub)
        ch = [r["chrf"] for r in sub if r["chrf"] != ""]
        bl = [r["bleu"] for r in sub if r["bleu"] != ""]
        print(f"  {direction}: n={len(sub)} exact={100*acc/len(sub):.1f}%", end="")
        if ch:
            print(f" chrF={sum(ch)/len(ch):.1f}", end="")
        if bl:
            print(f" BLEU={sum(bl)/len(bl):.1f}", end="")
        print()
        by_layer: dict[str, list[int]] = {}
        for r in sub:
            by_layer.setdefault(r["capa_resolucion"], []).append(int(r["acierto"]))
        for layer, vals in sorted(by_layer.items()):
            print(f"      capa {layer}: n={len(vals)} exact={100*sum(vals)/len(vals):.1f}%")
    if ce.sacrebleu is None:
        print("  [AVISO] sacrebleu no instalado: chrF/BLEU vacíos. Ejecuta: pip install sacrebleu")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default=os.environ.get("TRANSLATOR_URL", ce.DEFAULT_BASE_URL))
    ap.add_argument("--corpus", default=str(ce.DEFAULT_CORPUS))
    ap.add_argument("--n", type=int, default=40, help="nº de pares base (se evalúan 2 direcciones)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(ce.EVIDENCE_DIR / "metricas_traduccion.csv"))
    args = ap.parse_args()

    print(f"endpoint: {args.base_url}")
    print(f"corpus:   {args.corpus}")
    print(f"muestra:  n={args.n} seed={args.seed} (determinista)")
    rows = evaluate(args.base_url, Path(args.corpus), args.n, args.seed, Path(args.out))
    summarize(rows, Path(args.out))


if __name__ == "__main__":
    main()
