"""Fase 4 - Segmentación y estructuración de entradas del diccionario RK.

Convierte el texto crudo por página en registros JSON estructurados.

Secciones:
- kichwa_castellano (págs 39-159): entrada kichwa + fonética + POS + glosa
  + ejemplos + sinónimos (Sin.).
- castellano_kichwa (págs 160-244): encabezado español + POS + traducciones kichwa.

Salida: data/processed/entries_*.jsonl + _stats.json
"""
from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "data" / "interim" / "rk_raw"
OUT = ROOT / "data" / "processed"

SECTION_K2C = (39, 159)
SECTION_C2K = (161, 209)

POS_PATTERN = re.compile(
    r"(interj\.|adv\.|adj\.|s\.|v\.|num\.|con\.|det\.|pr\.|prep\.|conj\.|excl\.|pron\.|s\.\s*[A-Za-z]+\.|N\.)"
)
VARIANT_MARKS = ["amz.", "az.", "bo.", "chi.", "co.", "gua.", "im.", "lo.", "na.", "sn.", "sc.", "S.", "C."]

# Marcadores típicos de kichwa para separar ejemplos de la glosa española.
KICHWA_MARKERS = [
    "sh", "wawa", "runa", "kuna", "ñan", "llakta", "shuk", "chay", "kay", "wasi",
    "miku", "yach", "puri", "kaws", "ima", "tukuy", "sumak", "yaya", "mama", "was",
    "chu", "mi ", "ña ", "kan", "ka ", "shka", "nka", "chik", "pak", "kta", "nta",
    "ra", "rka", "mana", "ama", "ima", "alli", "chuk", "pay", "ñu",
]

# Subcadena "síncope tipográfico" que suele partir palabras a final de línea.
HYPHEN_JOIN = re.compile(r"(\w)-\s*\n")


def read_lines(page: int) -> list[str]:
    return (RAW / f"page_{page:03d}.txt").read_text(encoding="utf-8").splitlines()


def find_entry_starts(lines: list[str]) -> list[int]:
    """Líneas que inician entrada: headword [ fonética ]."""
    starts = []
    for i, line in enumerate(lines):
        if re.match(r"^[a-zñáéíóúü][a-zñáéíóúü'\-]*(?:\s+[a-zñáéíóúü][a-zñáéíóúü'\-]*){0,2}\s*\[", line):
            starts.append(i)
    return starts


def extract_variants(text: str) -> list[str]:
    found = []
    for mark in VARIANT_MARKS:
        if re.search(rf"(^|[,\s]){re.escape(mark)}(?=\s|$)", text):
            found.append(mark)
    return found


def split_gloss_examples(body: str) -> tuple[str, list[str]]:
    """Separa glosa (español) de ejemplos (kichwa) con heurística de marcadores."""
    # Dividir en oraciones respetando puntos y mayúsculas.
    sentences = re.split(r"(?<=[.!?])\s+", body.strip())
    gloss_parts: list[str] = []
    examples: list[str] = []
    for s in sentences:
        s = s.strip()
        if not s:
            continue
        if examples:
            examples.append(s)
            continue
        low = s.lower()
        # si la oración tiene muchos marcadores kichwa, es ejemplo
        score = sum(1 for m in KICHWA_MARKERS if m in low)
        if score >= 3 and len(s.split()) >= 3:
            examples.append(s)
        else:
            gloss_parts.append(s)
    return " ".join(gloss_parts), examples


def parse_kichwa_castellano() -> list[dict]:
    records = []
    lo, hi = SECTION_K2C
    for page in range(lo, hi + 1):
        lines = read_lines(page)
        starts = find_entry_starts(lines)
        starts.append(len(lines))
        for idx in range(len(starts) - 1):
            a, b = starts[idx], starts[idx + 1]
            block = "\n".join(lines[a:b])
            block = HYPHEN_JOIN.sub(r"\1", block)  # pegar palabras partidas
            block = re.sub(r"\s+", " ", block).strip()
            m = re.match(r"^([^[]+?)\s*\[([^\]]+)\]\s*(.*)$", block)
            if not m:
                continue
            headword, phonetic, rest = m.group(1).strip(), m.group(2).strip(), m.group(3).strip()
            # quitar variantes de escritura entre paréntesis del propio headword
            variants = extract_variants(rest)
            pos_m = POS_PATTERN.search(rest)
            pos = pos_m.group(1) if pos_m else None
            # glosa comienza después de la POS (y de sus marcas de variante)
            gloss_start = pos_m.end() if pos_m else 0
            body = rest[gloss_start:].strip()
            # eliminar marcas de variante al inicio de la glosa
            body = re.sub(r"^(amz\.|az\.|bo\.|chi\.|co\.|gua\.|im\.|lo\.|na\.|sn\.|sc\.|S\.|C\.)\s*", "", body)
            # separar sinónimos (Sin.)
            gloss = body
            synonyms = []
            if "Sin." in body:
                pre, _, sin_part = body.partition("Sin.")
                gloss = pre.strip()
                synonyms = [w.strip() for w in sin_part.split(",") if w.strip()]
            gloss, examples = split_gloss_examples(gloss)
            rec = {
                "headword": headword,
                "pos": pos,
                "phonetic": [p.strip() for p in phonetic.split(",") if p.strip()],
                "gloss": gloss,
                "examples": examples,
                "synonyms": synonyms,
                "provenance": "kichwa_ecuador",
                "variant": variants,
                "source": "RK",
                "section": "kichwa_castellano",
                "page": page,
            }
            records.append(rec)
    return records


def parse_castellano_kichwa() -> list[dict]:
    records = []
    lo, hi = SECTION_C2K
    # Formato real: 'headword[, modificador]:? POS. traducción_kichwa...'
    # La entrada empieza en una línea física con headword español + ', o :' + POS.
    entry_start = re.compile(r"^[a-zñáéíóúü][a-zñáéíóúü \-'()]*(?:\s*,\s*[a-zñáéíóúü][a-zñáéíóúü \-'()]*)?(?:\s*,\s*-[ao](?:\s*,\s*-[ao])?)?\s*[,:]\s*(s\.|v\.|adj\.|adv\.|num\.|interj\.|con\.|det\.|pr\.|prep\.|conj\.|excl\.|pron\.)(?=\s|$)")
    for page in range(lo, hi + 1):
        lines = read_lines(page)
        # agrupar: cabecera (entrada_start) + líneas de continuación
        starts = []
        for i, line in enumerate(lines):
            if entry_start.match(line):
                starts.append(i)
        starts.append(len(lines))
        for idx in range(len(starts) - 1):
            a, b = starts[idx], starts[idx + 1]
            block = "\n".join(lines[a:b])
            block = HYPHEN_JOIN.sub(r"\1", block)
            block = re.sub(r"\s+", " ", block).strip()
            # localizar el primer separador (, o :) seguido de una POS.
            # El headword puede contener comas (p. ej. "abonar, el terreno, s.").
            m = re.search(
                r"(?:,|:)\s*(s\.|v\.|adj\.|adv\.|num\.|interj\.|con\.|det\.|pr\.|prep\.|conj\.|excl\.|pron\.)(?=\s|,|$)",
                block,
            )
            if not m:
                continue
            head = block[: m.start()].strip().rstrip(",:").strip()
            pos = m.group(1)
            tail = block[m.end():].strip()
            # quitar sufijo de género ('-a, -o') del headword
            head = re.sub(r",?\s*-[ao](?:\s*,\s*-[ao])?$", "", head).strip()
            if not head:
                continue
            rec = {
                "headword_es": head,
                "pos": pos,
                "translations_kichwa": [t.strip() for t in tail.split(";") if t.strip()],
                "provenance": "kichwa_ecuador",
                "variant": extract_variants(tail),
                "source": "RK",
                "section": "castellano_kichwa",
                "page": page,
            }
            records.append(rec)
    return records


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    k2c = parse_kichwa_castellano()
    c2k = parse_castellano_kichwa()

    with open(OUT / "entries_kichwa_castellano.jsonl", "w", encoding="utf-8") as f:
        for r in k2c:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(OUT / "entries_castellano_kichwa.jsonl", "w", encoding="utf-8") as f:
        for r in c2k:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    stats = {
        "kichwa_castellano": {
            "entries": len(k2c),
            "with_pos": sum(1 for r in k2c if r["pos"]),
            "with_phonetic": sum(1 for r in k2c if r["phonetic"]),
            "with_gloss": sum(1 for r in k2c if r["gloss"]),
            "with_examples": sum(1 for r in k2c if r["examples"]),
            "with_synonyms": sum(1 for r in k2c if r["synonyms"]),
            "total_examples": sum(len(r["examples"]) for r in k2c),
        },
        "castellano_kichwa": {
            "entries": len(c2k),
            "with_pos": sum(1 for r in c2k if r["pos"]),
            "with_translations": sum(1 for r in c2k if r["translations_kichwa"]),
        },
    }
    (OUT / "_stats_rk.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    # muestra
    print("\n--- Ejemplo k2c ---")
    print(json.dumps(k2c[0], ensure_ascii=False, indent=2))
    print("\n--- Ejemplo c2k ---")
    print(json.dumps(c2k[0], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
