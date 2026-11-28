"""Tabla canónica de equivalencias Kichwa <-> Español (resolución de homónimos).

Objetivo: que la traducción ida↔vuelta sea CONSISTENTE (es->kch->es devuelve lo
mismo) cuando existe una equivalencia canónica.

Construcción (solo con datos RK, sin sintéticos):
- kch2es: de k2c (headword -> glosa), primer sentido por POS.
- es2kch: de c2k (headword_es -> traducción), eligiendo la traducción kichwa que
  "hace el viaje de vuelta" (kch2es[candidata] == headword_es). Si varias, se
  prefiere por frecuencia y longitud.
- ambigüedad: se registra cuándo una palabra tiene >1 sentido distinto (por POS).

Uso en el motor: si existe equivalencia canónica, se usa; si es ambigua, se
reduce la confianza (nunca "alta" en casos ambiguos).
"""
from __future__ import annotations

import json
import pathlib
import re
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent

POS_MARK = re.compile(r"^((?:s|adj|adv|v|num|interj|con|det|pr|prep|conj|excl|pron|sn|snc|sncs|sc|amz|az|bo|chi|co|gua|im|lo|na)[.,]\s*)+")


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower()).rstrip(".,;:")


def first_es(gloss: str) -> str:
    g = POS_MARK.sub("", gloss.strip())
    return re.split(r"[,;.]", g)[0].strip().lower()


def load_jsonl(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def pos_category(pos: str) -> str:
    if not pos:
        return ""
    p = pos.lower()
    if "v" in p:
        return "v"
    if "adj" in p:
        return "adj"
    if "num" in p:
        return "num"
    if "adv" in p:
        return "adv"
    if re.match(r"^s", p):
        return "s"
    return p.split(".")[0]


def clean_tail(t: str) -> str:
    """Limpia una traducción kichwa: quita número de página y sub-entradas pegadas."""
    t = re.sub(r"\s*\d+\s*[a-z]?\s*$", "", t.strip())
    t = re.split(r"(?=\s[a-záéíóúüñ]+(?:\s*,\s*[a-záéíóúüñ\-]+)*,\s*(?:adj\.|s\.|v\.|adv\.|n\.|interj\.))", t)[0]
    return t.strip(" .")


def build():
    k2c = load_jsonl("data/processed/clean/entries_kichwa_castellano.jsonl")
    c2k = load_jsonl("data/processed/clean/entries_castellano_kichwa.jsonl")

    # kichwa -> lista de (sentido español, categoría POS)
    kch2es: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for r in k2c:
        k = norm(r["headword"])
        es = first_es(r.get("gloss", ""))
        if es:
            cat = pos_category(r.get("pos") or "")
            kch2es[k].append((es, cat))

    # español -> lista de (candidato kichwa, categoría POS)
    es2kch: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for r in c2k:
        es = norm(r["headword_es"])
        cat = pos_category(r.get("pos") or "")
        for t in r.get("translations_kichwa", []):
            t = clean_tail(t)
            for tok in re.findall(r"[a-zñ]+", t.lower()):
                if tok in kch2es:  # solo tokens que son headwords kichwa conocidos
                    es2kch[es].append((tok, cat))

    # tabla canónica es->kch: elige traducción que hace el viaje de vuelta
    canon_es2kch: dict[str, str] = {}
    canon_kch2es: dict[str, str] = {}
    ambiguous_es: dict[str, list[str]] = {}
    ambiguous_kch: dict[str, list[str]] = {}

    for es, cands in es2kch.items():
        # candidatos únicos que existen como headword kichwa y redondean
        roundtrip = []
        for kch, cat in cands:
            senses = kch2es.get(kch, [])
            if any(s == es for s, _ in senses):
                roundtrip.append((kch, cat))
        distinct_kch = sorted({k for k, _ in cands})
        if len(distinct_kch) > 1:
            ambiguous_es[es] = distinct_kch
        if roundtrip:
            from collections import Counter
            freq = Counter(k for k, _ in cands)
            # prefiere la forma más corta (núcleo) y, en empate, la más frecuente
            best = sorted(roundtrip, key=lambda x: (len(x[0]), -freq[x[0]], x[0]))[0]
            canon_es2kch[es] = best[0]

    # canon_kch2es: inverso de canon_es2kch (garantiza es->kch->es consistente)
    canon_kch2es: dict[str, str] = {}
    for es in sorted(canon_es2kch):
        kch = canon_es2kch[es]
        canon_kch2es.setdefault(kch, es)

    for kch, senses in kch2es.items():
        distinct = sorted({s for s, _ in senses})
        if len(distinct) > 1:
            ambiguous_kch[kch] = distinct
        if kch not in canon_kch2es:
            from collections import Counter
            freq = Counter(s for s, _ in senses)
            canon_kch2es[kch] = sorted(distinct, key=lambda s: (-freq[s], len(s), s))[0]

    return {
        "canon_es2kch": canon_es2kch,
        "canon_kch2es": canon_kch2es,
        "ambiguous_es": ambiguous_es,
        "ambiguous_kch": ambiguous_kch,
    }
