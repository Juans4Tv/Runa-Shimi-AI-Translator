"""Conocimiento Runa Shimi de Caquiona (provenance=caquiona).

Carga data/caquiona/glosses.jsonl y expone:
- lookup bidireccional (kch->es y es->kch) con metadatos y trazabilidad.
- índice de frases/oraciones completas (prioridad de expresión).
- reglas lingüísticas extraídas de las observaciones del TXT.
- ambigüedad detectada (una palabra con varias equivalencias).
"""
from __future__ import annotations

import json
import pathlib
import re
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
GLOSSES = ROOT / "data" / "caquiona" / "glosses.jsonl"

RULE_KEYWORDS = {
    "estructura": "estructura",
    "conjugaci": "conjugacion",
    "color antes": "orden_color_sustantivo",
    "niki": "ordinal_niki",
    "tak": "interrogativo_tak",
    "negaci": "negacion",
    "imperativo": "imperativo",
    "plural": "plural",
    "interrogativa": "interrogativa",
    "género": "genero",
    "variante": "variante",
}


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


def load_glosses(path: pathlib.Path = GLOSSES) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


class CaquionaKnowledge:
    def __init__(self, records: list[dict] | None = None):
        records = records if records is not None else load_glosses()
        self.records = records
        self.kch2es: dict[str, list[dict]] = defaultdict(list)   # src -> entradas
        self.es2kch: dict[str, list[dict]] = defaultdict(list)   # tgt -> entradas (inversa)
        self.sentences: dict[str, list[dict]] = defaultdict(list)  # frases/oraciones (kch)
        self.ambig_kch: dict[str, list[str]] = {}
        self.ambig_es: dict[str, list[str]] = {}
        self.rules: dict[str, list[str]] = defaultdict(list)
        self.tokens: set[str] = set()  # todo token kch atestiguado en el corpus

        for r in records:
            d = r.get("direction", "kch_es")
            k = norm(r["src"]) if d == "kch_es" else norm(r["tgt"])
            e = norm(r["tgt"]) if d == "kch_es" else norm(r["src"])
            meta = dict(r)
            meta["_key"] = k
            self.kch2es[k].append(meta)
            self.es2kch[e].append(meta)
            if " " in k:  # frase u oración
                self.sentences[k].append(meta)
            # tokens atestiguados (para reglas: tallo + sufijo atestiguado)
            for w in re.findall(r"[a-zñ]+", k):
                self.tokens.add(w)
            # reglas a partir de observaciones
            obs = r.get("notes") or ""
            for kw, rule in RULE_KEYWORDS.items():
                if kw in obs.lower():
                    self.rules[rule].append(f"{r['src']} = {r['tgt']} ({r.get('source')})")

        # ambigüedad
        for k, lst in self.kch2es.items():
            tgts = sorted({norm(m["tgt"]) for m in lst})
            if len(tgts) > 1:
                self.ambig_kch[k] = tgts
        for e, lst in self.es2kch.items():
            srcs = sorted({norm(m["src"]) for m in lst})
            if len(srcs) > 1:
                self.ambig_es[e] = srcs

    # ---- lookup -------------------------------------------------------------
    def lookup_kch(self, text: str) -> list[dict] | None:
        k = norm(text)
        return self.kch2es.get(k)

    def lookup_es(self, text: str) -> list[dict] | None:
        e = norm(text)
        return self.es2kch.get(e)

    def lookup_sentence(self, text: str) -> list[dict] | None:
        s = norm(text)
        return self.sentences.get(s)

    def is_ambiguous(self, side: str, word: str) -> bool:
        k = norm(word)
        return k in (self.ambig_kch if side == "kch" else self.ambig_es)

    def is_token(self, stem: str) -> bool:
        """¿El tallo aparece (atestiguado) como token en el corpus Caquiona?

        Acepta tallos que solo aparecen con sufijo (p.ej. 'mayu' en 'mayupi').
        """
        s = norm(stem)
        if s in self.tokens:
            return True
        if len(s) >= 3:
            return any(t.startswith(s) for t in self.tokens)
        return False

    def best(self, entries: list[dict], prefer: str | None = None) -> dict | None:
        """Elige la mejor entrada: certeza alta primero, luego preferir POS/breve."""
        if not entries:
            return None
        ranked = sorted(entries, key=lambda m: (
            0 if m.get("certainty") == "alta" else 1,
            0 if (prefer and m.get("pos") and prefer in (m.get("pos") or "")) else 1,
            len(norm(m["tgt"])),
        ))
        return ranked[0]

    def trace(self, entry: dict) -> dict:
        return {
            "src": entry.get("src"), "tgt": entry.get("tgt"),
            "pos": entry.get("pos"), "meaning": entry.get("meaning"),
            "context": entry.get("context"), "source": entry.get("source"),
            "certainty": entry.get("certainty"), "notes": entry.get("notes"),
        }
