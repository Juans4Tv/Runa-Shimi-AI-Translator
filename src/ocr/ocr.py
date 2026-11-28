"""Fase 3 - OCR de documentos escaneados (ALKI + Gramática) con EasyOCR.

Renderiza cada página con PyMuPDF a 300 DPI y ejecuta EasyOCR (GPU).
Guarda texto por página + confianza media. Benchmark previo con --limit.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import time

import fitz
import easyocr

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
PDFS = {
    "alki": (ROOT / "diccionario-castellano-kichwa-alki.pdf", "data/interim/alki_raw"),
    "gramatica": (ROOT / "Gramatica-kichwa-Raul-Yunga.pdf", "data/interim/gramatica_raw"),
}


def render_page(doc, page_idx: int, dpi: int = 300) -> object:
    mat = fitz.Matrix(dpi / 72, dpi / 72)
    pix = doc[page_idx].get_pixmap(matrix=mat)
    return pix


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", choices=["alki", "gramatica", "all"], default="all")
    ap.add_argument("--limit", type=int, default=None, help="OCR solo las primeras N páginas (benchmark)")
    ap.add_argument("--dpi", type=int, default=300)
    args = ap.parse_args()

    reader = easyocr.Reader(["es"], gpu=True, verbose=False)
    docs = list(PDFS.items()) if args.doc == "all" else [(args.doc, PDFS[args.doc])]

    for name, (pdf, rel_out) in docs:
        out = ROOT / rel_out
        out.mkdir(parents=True, exist_ok=True)
        doc = fitz.open(pdf)
        n = doc.page_count
        pages = range(n if args.limit is None else min(args.limit, n))
        confidences = []
        t0 = time.time()

        for i in pages:
            pix = render_page(doc, i, args.dpi)
            img_bytes = pix.tobytes("png")
            result = reader.readtext(img_bytes, paragraph=False)
            text_lines = []
            confs = []
            for bbox, txt, conf in result:
                text_lines.append(txt)
                confs.append(conf)
            text = "\n".join(text_lines)
            mean_conf = (sum(confs) / len(confs)) if confs else 0.0
            confidences.append(mean_conf)
            meta = {
                "page": i,
                "n_chars": len(text),
                "mean_conf": round(mean_conf, 4),
                "n_boxes": len(result),
                "engine": "easyocr",
                "dpi": args.dpi,
                "lang": "es",
            }
            (out / f"page_{i:03d}.txt").write_text(text, encoding="utf-8")
            (out / f"page_{i:03d}.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")

        doc.close()
        dt = time.time() - t0
        summary = {
            "source": pdf.name,
            "engine": "easyocr",
            "pages_done": len(pages),
            "total_pages": n,
            "dpi": args.dpi,
            "mean_conf": round(sum(confidences) / len(confidences), 4) if confidences else 0.0,
            "min_conf": round(min(confidences), 4) if confidences else 0.0,
            "max_conf": round(max(confidences), 4) if confidences else 0.0,
            "elapsed_s": round(dt, 1),
        }
        (out / "_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
