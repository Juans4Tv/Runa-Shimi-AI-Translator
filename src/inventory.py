"""Fase 0 - Inventario y procedencia de los documentos del proyecto.

Genera data/raw/manifest.json con SHA-256, nº de páginas, tamaño, estado de
capa de texto y etiqueta de procedencia para cada PDF.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

import fitz

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_RAW = ROOT / "data" / "raw"
MANIFEST_PATH = DATA_RAW / "manifest.json"

EXPECTED = {
    "RK_diccionario_kichwa_castellano.pdf": {"pages": 262, "text_layer": True, "provenance": "kichwa_ecuador"},
    "diccionario-castellano-kichwa-alki.pdf": {"pages": 103, "text_layer": False, "provenance": "kichwa_ecuador"},
    "Gramatica-kichwa-Raul-Yunga.pdf": {"pages": 180, "text_layer": False, "provenance": "kichwa_ecuador"},
}


def sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def text_layer_ok(path: pathlib.Path, expected_pages: int, sample: int = 5) -> bool:
    doc = fitz.open(path)
    n = doc.page_count
    if n != expected_pages:
        raise ValueError(f"{path.name}: {n} páginas, esperaba {expected_pages}")
    chars = sum(len(doc[i].get_text()) for i in range(min(sample, n)))
    return chars > 100


def main() -> int:
    DATA_RAW.mkdir(parents=True, exist_ok=True)
    entries = {}
    errors = []
    total_pages = 0
    for fname, meta in EXPECTED.items():
        path = ROOT / fname
        if not path.exists():
            errors.append(f"falta archivo: {fname}")
            continue
        size = path.stat().st_size
        pages = None
        text_layer = None
        try:
            doc = fitz.open(path)
            pages = doc.page_count
            text_layer = text_layer_ok(path, meta["pages"])
            doc.close()
            total_pages += pages
        except Exception as e:  # noqa: BLE001
            errors.append(f"{fname}: {e!r}")
        entries[fname] = {
            "file": fname,
            "size_bytes": size,
            "sha256": sha256(path),
            "pages": pages,
            "text_layer": text_layer,
            "provenance": meta["provenance"],
            "role": "referencia/transferencia",
        }
    manifest = {
        "generated_by": "src/inventory.py",
        "schema_version": "1.0",
        "total_documents": len(entries),
        "total_pages": total_pages,
        "documents": entries,
    }
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    for e in errors:
        print("ERROR:", e, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
