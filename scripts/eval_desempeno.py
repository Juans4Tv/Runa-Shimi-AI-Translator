#!/usr/bin/env python3
"""T3 — Métricas de desempeño del motor (latencia, capas, precisión@k, umbral RAG).

Sobre la misma muestra determinista del corpus (semilla fija):
  * latencia media / mediana / p95 (motor y HTTP),
  * distribución de resolución por capa,
  * acierto top-1 por capa (comparando con la referencia del corpus),
  * precisión@k / recall@k sobre los hits de /evidence (1 referencia por consulta),
  * barrido de umbral 0.20–0.50 sobre el recuperador (proxy, no pipeline completo).

Salida: evidencia/metricas_desempeno.csv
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
    "id", "direccion", "fuente", "referencia", "capa_resolucion", "metodo",
    "acierto", "latencia_ms", "latencia_http_ms", "evidence_top1_score",
    "evidence_top1_relevante", "p_at_1", "p_at_3", "p_at_5", "r_at_1", "r_at_3", "r_at_5",
]


def hit_is_relevant(hit: dict, reference: str) -> bool:
    text = hit.get("text", "") or ""
    head = hit.get("headword", "") or ""
    if ce.norm(reference) and ce.norm(reference) in ce.norm(text):
        return True
    return ce.token_overlap_ratio(reference, text) >= 0.5 or ce.token_overlap_ratio(reference, head) >= 0.5


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    k = max(0, min(len(s) - 1, int(round((p / 100.0) * (len(s) - 1)))))
    return s[k]


def run(base_url: str, corpus: Path, n: int, seed: int, out: Path) -> list[dict]:
    sample = ce.sample_pairs(ce.load_corpus(corpus), n=n, seed=seed)
    rows: list[dict] = []

    pairs = []
    for i, rec in enumerate(sample, start=1):
        pairs.append((f"CAQ-{i:03d}-KE", "kch_es", rec["src"], rec["tgt"]))
        pairs.append((f"CAQ-{i:03d}-EK", "es_kch", rec["tgt"], rec["src"]))

    for pid, direction, source, reference in pairs:
        row = {k: "" for k in FIELDS}
        row.update({"id": pid, "direccion": direction, "fuente": source, "referencia": reference})
        try:
            resp, http_ms = ce.translate(base_url, source, direction)
            salida = resp.get("translation", "") or ""
            row.update({
                "metodo": resp.get("method", ""),
                "capa_resolucion": ce.method_layer(resp.get("method")),
                "acierto": 1 if ce.norm(salida) == ce.norm(reference) else 0,
                "latencia_ms": resp.get("latency_ms", ""),
                "latencia_http_ms": round(http_ms, 2),
            })
        except Exception as exc:  # noqa: BLE001
            row["metodo"] = f"ERROR: {exc}"

        try:
            ev, _ = ce.evidence(base_url, source, k=5)
            hits = ev.get("hits", []) or []
            top1 = hits[0] if hits else {}
            row["evidence_top1_score"] = round(float(top1.get("score", 0.0)), 4) if top1 else ""
            row["evidence_top1_relevante"] = 1 if top1 and hit_is_relevant(top1, reference) else 0
            for k in (1, 3, 5):
                found = any(hit_is_relevant(h, reference) for h in hits[:k])
                row[f"r_at_{k}"] = 1 if found else 0
                row[f"p_at_{k}"] = round((1.0 / k) if found else 0.0, 4)
        except Exception as exc:  # noqa: BLE001
            row["evidence_top1_score"] = f"ERROR: {exc}"
        rows.append(row)

    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return rows


def summarize(rows: list[dict]) -> None:
    print("\n== LATENCIA (ms) ==")
    for key in ("latencia_ms", "latencia_http_ms"):
        vals = [float(r[key]) for r in rows if r[key] not in ("", None)]
        if not vals:
            continue
        print(f"  {key}: n={len(vals)} media={sum(vals)/len(vals):.2f} "
              f"mediana={percentile(vals, 50):.2f} p95={percentile(vals, 95):.2f} "
              f"min={min(vals):.2f} max={max(vals):.2f}")

    print("\n== DISTRIBUCIÓN POR CAPA (todos) ==")
    layers: dict[str, list[int]] = {}
    for r in rows:
        layers.setdefault(r["capa_resolucion"] or "desconocido", []).append(int(r["acierto"]))
    for layer, vals in sorted(layers.items()):
        print(f"  {layer}: n={len(vals)} acierto_top1={100*sum(vals)/len(vals):.1f}%")

    print("\n== ACIERTO TOP-1 POR DIRECCIÓN ==")
    for direction in ("kch_es", "es_kch"):
        sub = [r for r in rows if r["direccion"] == direction]
        if sub:
            acc = sum(int(r["acierto"]) for r in sub)
            print(f"  {direction}: n={len(sub)} exact={100*acc/len(sub):.1f}%")

    print("\n== PRECISIÓN@k / RECALL@k (recuperador /evidence) ==")
    for k in (1, 3, 5):
        p = [float(r[f"p_at_{k}"]) for r in rows if r[f"p_at_{k}"] != ""]
        rc = [float(r[f"r_at_{k}"]) for r in rows if r[f"r_at_{k}"] != ""]
        if p:
            print(f"  @{k}: P={sum(p)/len(p):.3f}  R={sum(rc)/len(rc):.3f}  (n={len(p)})")

    print("\n== BARRIDO DE UMBRAL RAG (proxy de recuperación) ==")
    scored = [(float(r["evidence_top1_score"]), int(r["evidence_top1_relevante"]))
              for r in rows if r["evidence_top1_score"] not in ("", None)]
    print("  umbral | cobertura | acierto_global")
    for i in range(20, 51, 5):
        t = i / 100.0
        covered = [(s, m) for s, m in scored if s > t]
        cov = 100.0 * len(covered) / len(scored) if scored else 0.0
        acc = 100.0 * sum(m for _, m in covered) / len(scored) if scored else 0.0
        print(f"  {t:.2f}   | {cov:6.1f}%   | {acc:6.1f}%")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default=os.environ.get("TRANSLATOR_URL", ce.DEFAULT_BASE_URL))
    ap.add_argument("--corpus", default=str(ce.DEFAULT_CORPUS))
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(ce.EVIDENCE_DIR / "metricas_desempeno.csv"))
    args = ap.parse_args()

    print(f"endpoint: {args.base_url}")
    print(f"muestra:  n={args.n} seed={args.seed} (determinista)")
    rows = run(args.base_url, Path(args.corpus), args.n, args.seed, Path(args.out))
    summarize(rows)
    print(f"\nCSV: {args.out}")


if __name__ == "__main__":
    main()
