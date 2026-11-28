"""Traductor híbrido (diccionario + morfología + RAG) — prototipo de referencia.

Corpus: kichwa_ecuador (RK). NO produce afirmaciones sobre Yanakona/Caquiona:
todo resultado lleva compatible_caquiona="unknown".

Pipeline kch->es:
  1. look-up exacto (headword / par invertido)        -> conf 0.95
  2. análisis morfológico: raíz + sufijos -> glosa     -> conf 0.70 (raíz conocida)
  3. fallback por token                                -> conf 0.50
  4. sin resultado                                     -> conf 0.20
Pipeline es->kch:
  1. look-up exacto (headword_es)                      -> conf 0.95
  2. fallback por token                                -> conf 0.60

El RAG aporta evidencia recuperada (para explicación/sugerencia) en `evidence`.
Los datos Caquiona validados (cuando existan) se sobreponen con prioridad vía
`data/caquiona/glosses.jsonl` (esquema: {"src","tgt","direction"}).
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src" / "analyzer"))
sys.path.insert(0, str(ROOT / "src" / "rag"))

from morphology import MorphAnalyzer, vocab  # noqa: E402
from retriever import Retriever, load as load_retriever  # noqa: E402


def load_jsonl(p: pathlib.Path) -> list[dict]:
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower()).rstrip(".,;:")


class HybridTranslator:
    def __init__(self, retriever: Retriever | None = None):
        k2c = load_jsonl(ROOT / "data" / "processed" / "clean" / "entries_kichwa_castellano.jsonl")
        c2k = load_jsonl(ROOT / "data" / "processed" / "clean" / "entries_castellano_kichwa.jsonl")
        pairs = load_jsonl(ROOT / "data" / "processed" / "pairs" / "pairs_translation.jsonl")

        # índices
        self.k2c_head = {}
        self.k2c_stem = {}
        for r in k2c:
            self.k2c_head.setdefault(norm(r["headword"]), []).append(r)
            stems = {norm(r["headword"])}
            h = norm(r["headword"])
            for suf in ("y", "na"):
                if h.endswith(suf) and len(h) > 3:
                    stems.add(h[:-len(suf)])
            for s in stems:
                self.k2c_stem.setdefault(s, []).append(r)
        self.c2k_head = {}
        for r in c2k:
            self.c2k_head.setdefault(norm(r["headword_es"]), []).append(r)
        self.kch2es = {}
        for p in pairs:
            if p["direction"] == "kch_es":
                self.kch2es.setdefault(norm(p["src"]), []).append(p["tgt"])
        self.es2kch = {}
        for p in pairs:
            if p["direction"] == "es_kch":
                self.es2kch.setdefault(norm(p["src"]), []).append(p["tgt"])

        self.retriever = retriever
        self.morph = MorphAnalyzer(vocab(k2c, c2k))

        # overlay Caquiona (vacío hoy; prioridad cuando existan datos validados)
        self.caquiona = {}
        for p in load_jsonl(ROOT / "data" / "caquiona" / "glosses.jsonl"):
            self.caquiona[(norm(p["src"]), p["direction"])] = p["tgt"]

    # ---- helpers ----------------------------------------------------------
    def _resolve(self, items: list[dict] | list[str]) -> str:
        from collections import Counter
        c = Counter(items)
        best = max(c.values())
        return sorted(x for x, n in c.items() if n == best)[0]

    def _evidence(self, query: str, k: int = 3) -> list[dict]:
        if self.retriever is None:
            return []
        return self.retriever.retrieve(query, k)

    @staticmethod
    def _clean_tail(t: str) -> str:
        """Limpia colas contaminadas de la fuente (sin modificar los datos):
        quita marcadores de página y sub-entradas que se pegaron a la traducción."""
        t = t.strip()
        # marcador de página tipo '172 c'
        t = re.sub(r"\s*\d+\s*[a-z]?\s*$", "", t)
        # cortar en la primera sub-entrada ('wasi. casado, -da, adj. sawarishka' -> 'wasi.')
        t = re.split(r"(?=\s[a-záéíóúüñ]+(?:\s*,\s*[a-záéíóúüñ\-]+)*,\s*(?:adj\.|s\.|v\.|adv\.|n\.|interj\.))", t)[0]
        return t.strip(" .")

    def _resolve_clean(self, candidates: list[str]) -> str:
        """Elige la traducción limpia más frecuente (empate alfabético), aplicando
        limpieza de colas contaminadas a cada candidato. Equivalente al baseline
        pero robusto a sub-entradas/marcadores pegados."""
        cleaned = []
        for c in candidates:
            cc = self._clean_tail(c)
            if cc:
                cleaned.append(cc)
        if not cleaned:
            return ""
        from collections import Counter
        counts = Counter(cleaned)
        best = max(counts.values())
        return sorted(x for x, n in counts.items() if n == best)[0]

    # ---- traducción kch->es ------------------------------------------------
    def translate_kch_es(self, text: str) -> dict:
        q = norm(text)
        ev = self._evidence(q)
        # overlay Caquiona con prioridad
        if (q, "kch_es") in self.caquiona:
            return {"src": text, "tgt": self.caquiona[(q, "kch_es")], "method": "caquiona_overlay",
                    "confidence": 1.0, "provenance": "caquiona", "evidence": ev,
                    "compatible_caquiona": "validado"}
        if q in self.kch2es:
            return {"src": text, "tgt": self._resolve_clean(self.kch2es[q]), "method": "par_inverso",
                    "confidence": 0.95, "provenance": "kichwa_ecuador", "evidence": ev,
                    "compatible_caquiona": "unknown"}
        if q in self.k2c_head:
            return {"src": text, "tgt": self._resolve_clean([r["gloss"] for r in self.k2c_head[q]]),
                    "method": "diccionario_exacto", "confidence": 0.95, "provenance": "kichwa_ecuador",
                    "evidence": ev, "compatible_caquiona": "unknown"}
        # análisis morfológico por token
        toks = q.split()
        parts = []
        all_known = True
        for t in toks:
            if t in self.k2c_head:
                parts.append(self._resolve_clean([r["gloss"] for r in self.k2c_head[t]]))
                continue
            root, suf = self.morph.segment(t)
            if root and (root in self.k2c_head or root in self.k2c_stem):
                entry_list = self.k2c_head.get(root) or self.k2c_stem.get(root)
                base = self._resolve_clean([r["gloss"] for r in entry_list])
                suf_note = "; ".join(f"-{s}={m}" for s, m in suf) if suf else ""
                parts.append(base + (f" ({suf_note})" if suf_note else ""))
            else:
                all_known = False
                parts.append(t)
        if parts and all_known:
            conf = 0.7
        elif parts:
            conf = 0.5
        else:
            conf = 0.2
        return {"src": text, "tgt": " ".join(parts), "method": "morfologia" if all_known else "fallback",
                "confidence": conf, "provenance": "kichwa_ecuador", "evidence": ev,
                "compatible_caquiona": "unknown"}

    # ---- traducción es->kch ------------------------------------------------
    def translate_es_kch(self, text: str) -> dict:
        q = norm(text)
        ev = self._evidence(q)
        if (q, "es_kch") in self.caquiona:
            return {"src": text, "tgt": self.caquiona[(q, "es_kch")], "method": "caquiona_overlay",
                    "confidence": 1.0, "provenance": "caquiona", "evidence": ev,
                    "compatible_caquiona": "validado"}
        if q in self.es2kch:
            return {"src": text, "tgt": self._resolve_clean(self.es2kch[q]), "method": "diccionario_exacto",
                    "confidence": 0.95, "provenance": "kichwa_ecuador", "evidence": ev,
                    "compatible_caquiona": "unknown"}
        if q in self.c2k_head:
            return {"src": text, "tgt": self._resolve_clean([", ".join(r["translations_kichwa"]) for r in self.c2k_head[q]]),
                    "method": "diccionario_exacto", "confidence": 0.95, "provenance": "kichwa_ecuador",
                    "evidence": ev, "compatible_caquiona": "unknown"}
        toks = q.split()
        out = []
        known = True
        for t in toks:
            t = re.sub(r"^(los|las|el|la|de|del|un|una|a|al|y|que)\s*", "", t).strip()
            if t in self.es2kch:
                out.append(self._resolve_clean(self.es2kch[t]))
            elif t in self.c2k_head:
                out.append(self._resolve_clean([", ".join(r["translations_kichwa"]) for r in self.c2k_head[t]]))
            else:
                known = False
                out.append(t)
        conf = 0.6 if known else 0.5
        return {"src": text, "tgt": " ".join(out), "method": "fallback_tokens" if known else "fallback",
                "confidence": conf, "provenance": "kichwa_ecuador", "evidence": ev,
                "compatible_caquiona": "unknown"}

    def translate(self, text: str, direction: str) -> dict:
        if direction not in ("kch_es", "es_kch"):
            raise ValueError(f"direction inválida: {direction!r} (esperado kch_es | es_kch)")
        if direction == "kch_es":
            return self.translate_kch_es(text)
        return self.translate_es_kch(text)


def build() -> HybridTranslator:
    return HybridTranslator(load_retriever())


if __name__ == "__main__":
    ht = build()
    for q, d in [("wasiman", "kch_es"), ("mikuchishkakuna", "kch_es"), ("casa", "es_kch"),
                 ("caminar", "es_kch"), ("pukllanchik", "kch_es")]:
        r = ht.translate(q, d)
        print(f"\n[{d}] {q}\n  -> {r['tgt']}  (met={r['method']}, conf={r['confidence']}, caq={r['compatible_caquiona']})")
        for e in r["evidence"][:2]:
            print(f"     ev: {e['kind']} {e['headword']}")
