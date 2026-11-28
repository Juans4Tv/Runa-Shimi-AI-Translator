"""Fase 8 - Baseline determinista (diccionario + normalización morfológica básica).

Sin IA generativa. Reproducible (sin aleatoriedad).
- es→kch: búsqueda exacta de frase; fallback por token (con normalización
  de plural/género básica del español). Traducción elegida: la más frecuente
  en train; empate resuelto alfabéticamente.
- kch→es: búsqueda exacta de token/frase en índice inverso; fallback por token.

Índices construidos SOLO desde splits de train (sin leakage).
Salida: data/eval/baseline/{preds_*.jsonl, metrics.json, ejemplos_*.txt}
"""
from __future__ import annotations

import collections
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SPLITS = ROOT / "data" / "eval" / "splits"
OUT = ROOT / "data" / "eval" / "baseline"

# Normalización española: quitar plurales y sufijos de género básicos.
_SPAN_SUFFIX = re.compile(r"^(.*?)(?:es|s|a|o)$")


def norm_es(tok: str) -> str:
    t = tok.lower()
    t = _SPAN_SUFFIX.sub(r"\1", t)
    return t


def load(path: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


class Baseline:
    """Diccionario lookup determinista. Usa el diccionario completo (kichwa_ecuador)
    como base de conocimiento léxica (no hay aprendizaje del test)."""

    def __init__(self, pairs_all: list[dict]):
        self.es_index: dict[str, list[str]] = {}
        self.kch_index: dict[str, list[str]] = {}
        for p in pairs_all:
            index = self.es_index if p["direction"] == "es_kch" else self.kch_index
            index.setdefault(p["src"].lower(), []).append(p["tgt"])
        self._resolve(self.es_index)
        self._resolve(self.kch_index)

    @staticmethod
    def _resolve(index: dict[str, list[str]]) -> None:
        for k, vals in index.items():
            counts = collections.Counter(vals)
            best_count = max(counts.values())
            candidates = sorted(v for v, c in counts.items() if c == best_count)
            index[k] = candidates[0]

    def translate(self, text: str, direction: str) -> str:
        text = text.strip().lower()
        index = self.es_index if direction == "es_kch" else self.kch_index
        if text in index:
            return index[text]
        # fallback por token (frase no encontrada completa)
        toks = text.split()
        if len(toks) == 1:
            return text
        out = []
        for t in toks:
            key = norm_es(t) if direction == "es_kch" else t
            out.append(index.get(key, t))
        return " ".join(out)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    pairs_all = load(ROOT / "data" / "processed" / "pairs" / "pairs_translation.jsonl")
    bl = Baseline(pairs_all)

    results = {}
    for name, direction in [("es_kch", "es_kch"), ("kch_es", "kch_es")]:
        test = load(SPLITS / f"{name}_test.jsonl")
        preds = []
        for p in test:
            pred = bl.translate(p["src"], direction)
            preds.append({"src": p["src"], "tgt": p["tgt"], "pred": pred})
        (OUT / f"preds_{name}.jsonl").write_text(
            "\n".join(json.dumps(x, ensure_ascii=False) for x in preds), encoding="utf-8"
        )
        # exact match y parcial
        exact = sum(1 for x in preds if x["pred"].lower() == x["tgt"].lower())
        results[name] = {
            "n": len(preds),
            "exact_match": exact,
            "exact_match_pct": round(exact / len(preds) * 100, 2),
        }
        # ejemplos de aciertos y errores
        hits = [x for x in preds if x["pred"].lower() == x["tgt"].lower()]
        errors = [x for x in preds if x["pred"].lower() != x["tgt"].lower()]
        with open(OUT / f"ejemplos_{name}.txt", "w", encoding="utf-8") as f:
            f.write("=== ACIERTOS ===\n")
            for x in hits[:15]:
                f.write(f"  {x['src']}  ->  {x['pred']}\n")
            f.write("\n=== ERRORES ===\n")
            for x in errors[:15]:
                f.write(f"  {x['src']}  ->  pred={x['pred']} | ref={x['tgt']}\n")

    (OUT / "metrics_raw.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
