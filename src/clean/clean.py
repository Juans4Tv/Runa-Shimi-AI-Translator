"""Fase 5 - Limpieza y normalización de las entradas estructuradas (RK).

- Normaliza espacios, puntuación y tildes tipográficas.
- Elimina registros vacíos/inválidos.
- Deduplica entradas (misma cabecera + mismo contenido).
- Reporta estadísticas antes/después.

Entradas: data/processed/entries_*.jsonl
Salidas: data/processed/clean/entries_*.jsonl + _stats.json
"""
from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
IN = ROOT / "data" / "processed"
OUT = ROOT / "data" / "processed" / "clean"

DOUBLE_SPACE = re.compile(r"[ \t]{2,}")


def clean_text(s: str) -> str:
    s = s.replace("'", "'").replace("\u00a0", " ")
    s = s.replace("(\u00a0", "(").replace("\u00a0)", ")")
    s = DOUBLE_SPACE.sub(" ", s).strip()
    # quitar puntos finales sobrantes en campos cortos (no en oraciones)
    return s


def clean_short(s: str) -> str:
    s = clean_text(s)
    return s.rstrip(".").strip()


def norm_key(*parts) -> str:
    joined = "|".join(p.lower().strip() for p in parts if p)
    return re.sub(r"\s+", " ", joined)


def load(path: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def save(path: pathlib.Path, records: list[dict]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def clean_k2c(records: list[dict]) -> tuple[list[dict], dict]:
    before = len(records)
    seen = set()
    cleaned = []
    removed_empty = 0
    removed_dup = 0
    for r in records:
        r["headword"] = clean_short(r.get("headword", ""))
        r["gloss"] = clean_text(r.get("gloss", ""))
        r["examples"] = [clean_text(e) for e in r.get("examples", []) if clean_text(e)]
        r["synonyms"] = [clean_short(s) for s in r.get("synonyms", []) if clean_short(s)]
        r["phonetic"] = [clean_short(p) for p in r.get("phonetic", []) if clean_short(p)]
        r["variant"] = [clean_short(v) for v in r.get("variant", []) if clean_short(v)]
        if not r["headword"] or (not r["gloss"] and not r["examples"]):
            removed_empty += 1
            continue
        key = norm_key(r["headword"], r["pos"], r["gloss"])
        if key in seen:
            removed_dup += 1
            continue
        seen.add(key)
        cleaned.append(r)
    stats = {"before": before, "after": len(cleaned), "removed_empty": removed_empty, "removed_dup": removed_dup}
    return cleaned, stats


def clean_c2k(records: list[dict]) -> tuple[list[dict], dict]:
    before = len(records)
    seen = set()
    cleaned = []
    removed_empty = 0
    removed_dup = 0
    for r in records:
        r["headword_es"] = clean_short(r.get("headword_es", ""))
        r["translations_kichwa"] = [
            clean_short(t) for t in r.get("translations_kichwa", []) if clean_short(t)
        ]
        if not r["headword_es"] or not r["translations_kichwa"]:
            removed_empty += 1
            continue
        key = norm_key(r["headword_es"], r["pos"], " ".join(r["translations_kichwa"]))
        if key in seen:
            removed_dup += 1
            continue
        seen.add(key)
        cleaned.append(r)
    stats = {"before": before, "after": len(cleaned), "removed_empty": removed_empty, "removed_dup": removed_dup}
    return cleaned, stats


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    k2c = load(IN / "entries_kichwa_castellano.jsonl")
    c2k = load(IN / "entries_castellano_kichwa.jsonl")

    k2c_clean, st1 = clean_k2c(k2c)
    c2k_clean, st2 = clean_c2k(c2k)

    save(OUT / "entries_kichwa_castellano.jsonl", k2c_clean)
    save(OUT / "entries_castellano_kichwa.jsonl", c2k_clean)

    stats = {"kichwa_castellano": st1, "castellano_kichwa": st2}
    (OUT / "_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
