"""Ampliación Parte B (Exp1): extracción de candidatos de pares bilingües
realmente alineados desde el OCR ya procesado (Gramática Yunga + RK intro/anexos).

Reglas: solo kichwa_ecuador; sin datos inventados; sin glosas; sin Caquiona.
Este script SOLO genera candidatos; la validación final la hace revisión
manual (se descartan los ambiguos). No modifica el dataset hasta la selección.
"""
from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "data" / "eval" / "exp1"

KCH_SUFFIXES = ("kuni", "rkani", "shka", "nchik", "nki", "kuna", "chik", "pash", "tak",
                "ninmi", "nini", "mun", "man", "wan", "pika", "manta", "shun", "riy", "pay")
KCH_MAKERS = ["ñ", "sh", "ll", "ch", "kch"]


def looks_kichwa(s: str) -> bool:
    s = s.strip()
    if not s or len(s) < 3 or len(s) > 45:
        return False
    if re.search(r"[áéíóúÁÉÍÓÚ]", s):            # la ortografía kichwa no usa acentos
        return False
    if re.search(r"\d", s):                      # números/páginas fuera
        return False
    if re.search(r"[A-ZÁÉÍÓÚÑ]{2,}", s):         # siglas/OCR raro
        return False
    if any(c in s for c in "0Oo1Iil|/\\") and len(s) < 6:
        return False
    toks = re.findall(r"[a-zñ]+", s.lower())
    if not toks:
        return False
    if any(t.endswith(KCH_SUFFIXES) for t in toks):
        return True
    return any(m in s.lower() for m in KCH_MAKERS)


def looks_spanish(s: str) -> bool:
    s = s.strip()
    if not s or len(s) < 3 or len(s) > 70:
        return False
    if re.search(r"\d", s):
        return False
    low = s.lower()
    # frases españolas suelen llevar acentos o artículos/preposiciones/funciones
    if re.search(r"[áéíóúñ]", low):
        return True
    fw = ["estoy", "está", "estar", "estuve", "estaremos", "estás", "estaré", "están",
          "me veo", "se duerme", "por favor", "siéntese", "quiere", "quiero", "comer",
          "dormir", "hablar", "andar", "ponerse", "bueno", "hacer", "regresando", "vamos",
          "durmiendo", "escribiendo", "comiendo", "terminando", "haciendo", "bailar"]
    return any(w in low for w in fw)


def extract_page_candidates(page: int, lines: list[str], source: str) -> list[dict]:
    cands = []
    for i in range(len(lines) - 1):
        a, b = lines[i].strip(), lines[i + 1].strip()
        if not a or not b:
            continue
        kch = es = None
        if looks_kichwa(a) and looks_spanish(b):
            kch, es = a, b
        elif looks_spanish(a) and looks_kichwa(b):
            es, kch = a, b
        if kch and es:
            cands.append({"source": source, "page": page, "line": i,
                          "kch": kch, "es": es})
    return cands


def main() -> int:
    cands = []
    # Gramática Yunga (OCR)
    for f in sorted((ROOT / "data" / "interim" / "gramatica_raw").glob("page_*.txt")):
        pg = int(f.stem.split("_")[1])
        cands += extract_page_candidates(pg, f.read_text(encoding="utf-8").splitlines(), "Gramatica_Yunga")
    # RK intro + anexos (excluye las páginas ya usadas del fraseario 243-244)
    for f in sorted((ROOT / "data" / "interim" / "rk_raw").glob("page_*.txt")):
        pg = int(f.stem.split("_")[1])
        if pg in (243, 244):
            continue
        cands += extract_page_candidates(pg, f.read_text(encoding="utf-8").splitlines(), "RK")

    # deduplicar (kch,es)
    seen = set()
    out = []
    for c in cands:
        key = (c["kch"].lower(), c["es"].lower())
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
    out.sort(key=lambda c: (c["source"], c["page"], c["line"]))
    (OUT / "candidatos_parteB.jsonl").write_text(
        "\n".join(json.dumps(c, ensure_ascii=False) for c in out), encoding="utf-8")
    print("candidatos únicos:", len(out))
    for c in out:
        print(f"  {c['source']:15} p{c['page']:03d} | {c['kch'][:38]:38} => {c['es'][:38]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
