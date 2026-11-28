"""Fase 5 (ALKI) - Parseo tolerante de entradas Castellano->Kichwa desde OCR.

La calidad OCR de ALKI es menor (conf media ~0.75, columnas entrelazadas).
Este parser es BEST-EFFORT: extrae entradas claras y reporta el rendimiento.
Si el rendimiento es bajo, el texto crudo queda como referencia y se documenta.
"""
from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "data" / "interim" / "alki_raw"
OUT = ROOT / "data" / "processed" / "clean"

# Sección de entradas de diccionario (según barrido previo, págs ~55-99).
SECTION = (55, 99)

POS = r"(?:n\.|s\.|v\.|adj\.|adv\.|interj\.|prep\.|conj\.|odj\.|odv\.|pr\.|N\.)"

# headword español + separador (: . ,) + (POS opcional) + traducción kichwa.
ENTRY = re.compile(r"^([A-Za-zñáéíóúüÁÉÍÓÚÑ][A-Za-zñáéíóúü' \-]{1,50}?)[:.]\s*(" + POS + r")?\s*(.+)$")

# Correcciones típicas de OCR (mayúscula inicial de palabra en minúscula) ignoradas.
def norm(s: str) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\bV\b", "v.", s)  # OCR confunde 'v.' con 'V'
    s = re.sub(r"\bodj\.", "adj.", s)
    return s


def is_headword_line(line: str) -> bool:
    # headword típico: palabra en minúscula (o con inicial), seguida de separador y POS
    if not re.match(r"^[A-Za-zñáéíóúü]", line):
        return False
    if "Vigésima" in line or "letra del abecedario" in line:
        return False
    return bool(re.match(r"^[A-Za-zñáéíóúü][A-Za-zñáéíóúü' \-]{1,50}?[:.]\s*", line))


def main() -> int:
    records = []
    lo, hi = SECTION
    for page in range(lo, hi + 1):
        lines = (RAW / f"page_{page:03d}.txt").read_text(encoding="utf-8").splitlines()
        # agrupar líneas que no son headword como continuación del bloque previo
        starts = [i for i, l in enumerate(lines) if is_headword_line(l)]
        starts.append(len(lines))
        for idx in range(len(starts) - 1):
            a, b = starts[idx], starts[idx + 1]
            block = " ".join(l.strip() for l in lines[a:b])
            block = norm(block)
            m = ENTRY.match(block)
            if not m:
                continue
            head = m.group(1).strip().rstrip(".:")
            pos = m.group(2).strip(" .") if m.group(2) else None
            tail = m.group(3).strip()
            if len(head) < 2 or len(tail) < 2:
                continue
            # traducir POS OCR
            if pos:
                pos = {"odj": "adj", "odv": "adv", "N": "n."}.get(pos, pos)
            records.append({
                "headword_es": head,
                "pos": pos,
                "translations_kichwa": [t.strip().rstrip(".") for t in tail.split(";") if t.strip()],
                "provenance": "kichwa_ecuador",
                "variant": [],
                "source": "ALKI",
                "section": "castellano_kichwa",
                "page": page,
            })

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "entries_alki_castellano_kichwa.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in records), encoding="utf-8"
    )
    stats = {
        "entries": len(records),
        "with_pos": sum(1 for r in records if r["pos"]),
        "with_translations": sum(1 for r in records if r["translations_kichwa"]),
    }
    (OUT / "_stats_alki.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    # muestra
    for r in records[:5]:
        print(r["headword_es"], "|", r["pos"], "|", r["translations_kichwa"][:2])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
