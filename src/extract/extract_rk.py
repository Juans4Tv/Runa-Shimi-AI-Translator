"""Fase 2 - Extracción de texto del diccionario RK (kichwa ecuatoriano).

Vuelca el texto por página a data/interim/rk_raw/ con metadatos de sección
(intro / kichwa_castellano / castellano_kichwa / anexos) y captura las marcas
de variante provincial (amz., az., bo., chi., co., im., lo., na., ...).
"""
from __future__ import annotations

import json
import pathlib
import re

import fitz

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
PDF = ROOT / "RK_diccionario_kichwa_castellano.pdf"
OUT = ROOT / "data" / "interim" / "rk_raw"

SECTIONS = {
    "intro": (0, 38),
    "kichwa_castellano": (39, 159),
    "castellano_kichwa": (160, 244),
    "anexos": (245, 261),
}

# Marcas de provincia/variante ecuatoriana que aparecen en las entradas.
VARIANT_MARKS = [
    "amz.", "az.", "bo.", "chi.", "co.", "gua.", "im.", "lo.", "na.",
    "si.", "s.", "sc.", "C.", "S.",
]


def section_for(page: int) -> str:
    for name, (lo, hi) in SECTIONS.items():
        if lo <= page <= hi:
            return name
    return "anexos"


def extract_variants(text: str) -> list[str]:
    found = []
    for mark in VARIANT_MARKS:
        # marca al inicio de palabra o tras espacio/coma
        if re.search(rf"(^|[,\s]){re.escape(mark)}(?=\s|$)", text):
            found.append(mark)
    return found


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(PDF)
    n = doc.page_count
    per_section = {}
    total_chars = 0
    bad_pages = []

    for i in range(n):
        text = doc[i].get_text()
        total_chars += len(text)
        sec = section_for(i)
        per_section[sec] = per_section.get(sec, 0) + 1
        variants = extract_variants(text)
        meta = {
            "page": i,
            "section": sec,
            "pdf_page_label": (doc[i].get_label() or ""),
            "n_chars": len(text),
            "variants": variants,
        }
        # texto crudo por página
        (OUT / f"page_{i:03d}.txt").write_text(text, encoding="utf-8")
        (OUT / f"page_{i:03d}.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        if len(text) == 0:
            bad_pages.append(i)

    doc.close()

    summary = {
        "source": PDF.name,
        "pages": n,
        "total_chars": total_chars,
        "per_section": per_section,
        "pages_without_text": bad_pages,
    }
    (OUT / "_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
