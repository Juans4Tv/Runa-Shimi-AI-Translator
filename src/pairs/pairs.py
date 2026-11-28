"""Fase 6 - Generación y validación de pares desde el corpus RK limpio.

Tipos de par:
- translation: Castellano->Kichwa (c2k) realmente alineados (headword_es -> traducción).
- translation_reverse: misma alineación invertida (Kichwa->Castellano).
- gloss: Kichwa->Castellano (k2c) DEFINICIONAL (headword -> glosa). NO es una
  traducción de oración; se mantiene separado para no confundir con pares alineados.

Regla: las glosas NO se convierten en traducciones de ejemplos. Los ejemplos
kichwa (k2c) NO tienen traducción española en la fuente, por lo que NO se crean
pares a partir de ellos.

Salida: data/processed/pairs/{pairs_translation, pairs_gloss}.jsonl + _stats.json
"""
from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
CLEAN = ROOT / "data" / "processed" / "clean"
OUT = ROOT / "data" / "processed" / "pairs"

LATIN_RE = re.compile(r"^[a-zñáéíóúü]+(?:[ \-'][a-zñáéíóúü]+)*$", re.I)


def load(path: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def valid_text(s: str, min_len: int = 1) -> bool:
    s = s.strip()
    if len(s) < min_len:
        return False
    if not re.search(r"[A-Za-zñáéíóúü]", s):
        return False
    if re.search(r"[\d]", s):
        return False
    return True


def norm_word(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().rstrip(".,;:")).strip()


# Sufijos morfológicos kichwa (fin de palabra). Los "distintivos" apenas
# aparecen en español; los "comunes" son ambiguos y exigen más coincidencias.
DISTINCTIVE_SUFFIXES = [
    "kuna", "shka", "kpi", "manta", "pura", "nchik", "chik", "chun", "nka",
    "rka", "pash", "tak", "kuk", "kak", "tuk", "yana", "yay", "pika", "yashka",
]
COMMON_SUFFIXES = ["lla", "wan", "man", "na", "mi", "pi", "y", "ta", "pa"]


def looks_kichwa(s: str) -> bool:
    if re.search(r"[áéíóúÁÉÍÓÚ]", s):
        return False
    words = [w.strip(".,;:()¡!¿?\"' ") for w in s.split()]
    words = [w for w in words if w]
    if len(words) < 2:
        return False
    distinctive = 0
    common = 0
    for w in words:
        if w.endswith(tuple(DISTINCTIVE_SUFFIXES)):
            distinctive += 1
        elif w.endswith(tuple(COMMON_SUFFIXES)) and len(w) >= 4:
            common += 1
    return distinctive >= 1 or common >= 3


def clean_gloss(s: str) -> str:
    """Quita oraciones kichwa que queden incrustadas en una glosa española."""
    sents = re.split(r"(?<=[.!?])\s+", s.strip())
    kept = [x.strip() for x in sents if x.strip() and not looks_kichwa(x)]
    return " ".join(kept).strip()


def norm_word(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().rstrip(".,;:")).strip()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    c2k = load(CLEAN / "entries_castellano_kichwa.jsonl")
    k2c = load(CLEAN / "entries_kichwa_castellano.jsonl")

    translations = []
    translations_rev = []
    glosses = []

    # --- c2k: pares realmente alineados --------------------------------
    for r in c2k:
        src = norm_word(r["headword_es"])
        if not valid_text(src):
            continue
        for tgt in r.get("translations_kichwa", []):
            tgt = norm_word(tgt)
            if not valid_text(tgt):
                continue
            # la traducción puede contener varios equivalentes separados por coma
            # dentro de un elemento; se conserva tal cual (frase corta).
            base = {
                "src": src,
                "tgt": tgt,
                "pos": r.get("pos"),
                "provenance": r["provenance"],
                "source": r["source"],
                "variant": r.get("variant", []),
                "section": r["section"],
                "page": r["page"],
            }
            translations.append({**base, "direction": "es_kch", "pair_type": "translation"})
            # dirección inversa: intercambia src/tgt (kichwa -> español).
            # Se omite si la traducción contiene texto descriptivo español
            # (sub-sentidos tipo "a presión manual: chillpina"), que ensuciaría
            # el lado kichwa de la dirección inversa.
            if re.search(r"[áéíóú]", tgt):
                continue
            translations_rev.append({
                **base,
                "src": tgt,
                "tgt": src,
                "direction": "kch_es",
                "pair_type": "translation_reverse",
            })

    # --- k2c: glosas definicionales (NO alineadas a oraciones) ----------
    for r in k2c:
        src = norm_word(r["headword"])
        if not valid_text(src):
            continue
        tgt = clean_gloss(r.get("gloss", ""))
        if not valid_text(tgt):
            continue
        glosses.append({
            "src": src,
            "tgt": tgt,
            "pos": r.get("pos"),
            "provenance": r["provenance"],
            "source": r["source"],
            "variant": r.get("variant", []),
            "section": r["section"],
            "page": r["page"],
            "direction": "kch_es",
            "pair_type": "gloss",
        })

    # --- deduplicación ----------------------------------------------------
    def dedup(items: list[dict]) -> list[dict]:
        seen = set()
        out = []
        for it in items:
            key = (it["pair_type"], it["direction"], it["src"].lower(), it["tgt"].lower())
            if key in seen:
                continue
            seen.add(key)
            out.append(it)
        return out

    translations = dedup(translations)
    translations_rev = dedup(translations_rev)
    glosses = dedup(glosses)

    with open(OUT / "pairs_translation.jsonl", "w", encoding="utf-8") as f:
        for p in translations + translations_rev:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    with open(OUT / "pairs_gloss.jsonl", "w", encoding="utf-8") as f:
        for p in glosses:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")

    stats = {
        "translation_es_kch": len(translations),
        "translation_kch_es": len(translations_rev),
        "translation_total": len(translations) + len(translations_rev),
        "gloss_kch_es": len(glosses),
        "unique_src_es": len({p["src"].lower() for p in translations}),
        "unique_src_kch": len({p["src"].lower() for p in glosses}),
        "provenance_counts": {},
    }
    for p in translations + translations_rev + glosses:
        stats["provenance_counts"][p["provenance"]] = stats["provenance_counts"].get(p["provenance"], 0) + 1
    (OUT / "_stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
