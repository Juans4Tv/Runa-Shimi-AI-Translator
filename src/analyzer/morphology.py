"""Análisis morfológico del kichwa (kichwa_ecuador) basado en reglas.

El inventario de sufijos proviene de la evidencia gramatical del corpus:
- Gramatica-kichwa-Raul-Yunga.pdf (OCR): flexivos verbales (-ni -nki -n -nchik
  -nkichik -n-kuna), deícticos (-yku -rqu -rku -rpu -ykacha -mu), relacionales
  (-chi ...), derivativos (-na -y -shka -k -lli -tuku -ya), modalidad
  (-mi -shi -cha -chu), conectores (-ri -pash -tak -rak -ña). Págs. 28-33.
- RK diccionario: casos (-pa -ta -pak -kama -man -manta -pi -pura -rayku
  -shina -wan), plural -kuna.

ADVERTENCIA: estas reglas describen el kichwa ecuatoriano (referencia). NO se
asumen como reglas del Yanakona de Caquiona.
"""
from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent

# --------------------------------------------------------------------------
# Inventario de sufijos (ord = posición de stripping, de fuera hacia dentro).
# Cada sufijo: (texto, categoría, significado_es, evidencia)
# --------------------------------------------------------------------------
SUFFIXES = [
    # -- Modalidad / evidenciales / conectores (los más externos) -------------
    ("nkichik", "flex_verbal", "2ª persona plural presente", "Yunga 28"),
    ("nchik", "flex_verbal", "1ª persona plural presente", "Yunga 28"),
    ("kuna", "plural", "plural", "Yunga/RK"),
    ("nka", "flex_verbal", "3ª persona futuro", "Yunga"),
    ("nki", "flex_verbal", "2ª persona presente", "Yunga 28"),
    ("shka", "participio", "participio/perfecto", "Yunga 28/RK"),
    ("chik", "agentivo", "agente/-dor", "RK"),
    ("shun", "flex_verbal", "1ª plural futuro", "Yunga"),
    ("sha", "flex_verbal", "1ª singular futuro", "Yunga"),
    ("rka", "flex_verbal", "pasado", "Yunga/RK"),
    ("ychik", "flex_verbal", "2ª plural imperativo", "Yunga"),
    ("ykacha", "deictico", "oscilativo", "Yunga 29"),
    ("manta", "caso", "de/desde", "RK 23"),
    ("rayku", "caso", "por causa de", "RK 23"),
    ("pura", "caso", "entre", "RK 23"),
    ("kama", "caso", "hasta", "RK 23"),
    ("shina", "caso", "como", "RK 23"),
    ("chun", "flex_verbal", "subordinante (para que)", "Yunga"),
    ("pash", "conector", "aditivo (también)", "Yunga 30"),
    ("tak", "conector", "contrastivo", "Yunga 30"),
    ("rak", "conector", "continuativo (todavía)", "Yunga 30"),
    ("pak", "caso", "para (dativo)", "RK 23"),
    ("man", "caso", "hacia (alativo)", "RK 23"),
    ("munda", "caso", "de/desde (variante)", "RK"),
    ("wan", "caso", "con (instrumental)", "RK 23"),
    ("yku", "deictico", "hacia adentro", "Yunga 29"),
    ("rqu", "deictico", "hacia fuera", "Yunga 29"),
    ("rku", "deictico", "hacia arriba", "Yunga 29"),
    ("rpu", "deictico", "hacia abajo", "Yunga 29"),
    ("tuku", "deriv", "simulativo (fingir ser)", "Yunga 30"),
    ("yay", "deriv", "transformativo (volverse)", "Yunga"),
    ("chi", "deriv", "factivo/causativo", "Yunga 29"),
    ("ri", "deriv", "reflexivo/incoativo", "Yunga"),
    ("mu", "deictico", "cis/translocativo", "Yunga 29"),
    ("lli", "deriv", "cubridor", "Yunga 30"),
    ("yana", "deriv", "transformativo", "Yunga/RK"),
    ("na", "deriv", "concretizador/infinitivo", "Yunga/RK"),
    ("pi", "caso", "en (locativo)", "RK 23"),
    ("ta", "caso", "acusativo/CD", "RK 23"),
    ("pa", "caso", "genitivo/de", "RK 23"),
    ("ni", "flex_verbal", "1ª persona presente", "Yunga 28"),
    ("n", "flex_verbal", "3ª persona presente", "Yunga 28"),
    ("mi", "modal", "evidencia constatativa", "Yunga 30"),
    ("shi", "modal", "evidencia citativa", "Yunga 30"),
    ("cha", "modal", "conjetural", "Yunga 30"),
    ("chu", "modal", "interrogativo/negativo", "Yunga 30"),
    ("y", "infinitivo", "infinitivo", "Yunga/RK"),
    ("k", "agentivo", "agente", "RK"),
    ("lla", "diminutivo", "solo/solamente", "RK"),
    ("ka", "topic", "marca de tema", "RK"),
    ("ku", "deriv", "medio-pasivo/reflexivo", "RK/Yunga"),
    ("kpi", "subordinante", "cuando (subordinante temporal)", "Yunga 35"),
    ("naya", "deriv", "deseo/ganas de (querer)", "Yunga 81"),
    ("pay", "cortesia", "por favor (cortesía)", "Yunga 33"),
]

SUFFIXES_SORTED = sorted(SUFFIXES, key=lambda s: len(s[0]), reverse=True)


def vocab(entries_k2c: list[dict], entries_c2k: list[dict]) -> set[str]:
    v = set()
    for r in entries_k2c:
        h = r["headword"].lower()
        v.add(h)
        for suf in ("y", "na"):
            if h.endswith(suf) and len(h) > 3:
                v.add(h[:-len(suf)])  # tallo (kawsay->kawsa, pukllana->puklla)
    for r in entries_c2k:
        for t in r["translations_kichwa"]:
            for tok in re.findall(r"[a-zñ]+", t.lower()):
                v.add(tok)
                for suf in ("y", "na"):
                    if tok.endswith(suf) and len(tok) > 3:
                        v.add(tok[:-len(suf)])
    return v


class MorphAnalyzer:
    def __init__(self, vocab_roots: set[str] | None = None):
        self.roots = vocab_roots or set()

    def segment(self, word: str) -> tuple[str | None, list[tuple[str, str]]]:
        """Devuelve (raíz, [(sufijo, significado)]). Sin raíz conocida -> (None, [])."""
        w = word.lower().strip()
        if not w:
            return None, []
        # intentar varias longitudes de stripping; preferir raíz en vocabulario
        best = None  # (raíz, sufijos) con raíz en vocabulario
        for trial in self._segment_trials(w):
            root = trial[0]
            if root in self.roots:
                return trial
            if best is None:
                best = trial
        return best if best else (None, [])

    def _segment_trials(self, word: str):
        """Genera segmentaciones (raíz, sufijos). Prioriza raíz en vocabulario:
        si en un nivel la forma restante es una raíz conocida, se detiene ahí."""
        results = []
        self._rec(word, [], results)
        return results

    def _rec(self, rest: str, acc: list[tuple[str, str]], results: list) -> None:
        if rest in self.roots:
            results.append((rest, list(acc)))
            return
        if len(rest) < 2:
            if rest:
                results.append((rest, list(acc)))
            return
        for suf, cat, meaning, evidence in SUFFIXES_SORTED:
            if rest.endswith(suf) and len(rest) - len(suf) >= 2:
                self._rec(rest[: len(rest) - len(suf)], [(suf, meaning)] + acc, results)
                return
        results.append((rest, list(acc)))

    def lemmatize(self, word: str) -> str | None:
        root, _ = self.segment(word)
        return root
