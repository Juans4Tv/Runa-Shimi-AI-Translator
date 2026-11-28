"""Utilidades comunes para la evaluación del motor de traducción.

No modifica el motor: solo consume el endpoint HTTP y el corpus de referencia.
Dependencias: solo stdlib. chrF/BLEU son opcionales (sacrebleu).
"""
from __future__ import annotations

import json
import os
import random
import re
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_BASE_URL = "http://127.0.0.1:3000/traductor"
REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORPUS = REPO_ROOT / "data" / "caquiona" / "glosses.jsonl"
EVIDENCE_DIR = REPO_ROOT / "evidencia"

# Algunos entornos no ofrecen un /tmp utilizable para portalocker (dependencia de
# sacrebleu). Forzamos un directorio temporal dentro del repo antes de importarlo.
_TMP = REPO_ROOT / ".eval_tmp"
_TMP.mkdir(exist_ok=True)
tempfile.tempdir = str(_TMP)
os.environ.setdefault("TMPDIR", str(_TMP))

try:  # métricas opcionales
    import sacrebleu  # type: ignore
except Exception:  # pragma: no cover
    sacrebleu = None


def norm(text: str) -> str:
    """Normalización para comparación exacta: NFC, minúsculas, espacios, puntuación externa."""
    s = unicodedata.normalize("NFC", text or "").lower().strip()
    s = re.sub(r"\s+", " ", s)
    return s.strip(' .,;:¡!¿?()[]{}"\'')


def load_corpus(path: Path = DEFAULT_CORPUS) -> list[dict]:
    recs = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                recs.append(json.loads(line))
    return recs


def sample_pairs(records: list[dict], n: int = 40, seed: int = 42) -> list[dict]:
    """Muestra determinista (semilla fija) del corpus de referencia."""
    rng = random.Random(seed)
    pool = [r for r in records if norm(r.get("src")) and norm(r.get("tgt"))]
    if n >= len(pool):
        return list(pool)
    return rng.sample(pool, n)


def _post_json(url: str, payload: dict, timeout: float = 30.0) -> tuple[dict, float]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8")
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return json.loads(body), elapsed_ms


def translate(base_url: str, text: str, direction: str, k: int = 3) -> tuple[dict, float]:
    return _post_json(f"{base_url.rstrip('/')}/translate",
                      {"text": text, "direction": direction, "k": k})


def evidence(base_url: str, query: str, k: int = 5) -> tuple[dict, float]:
    return _post_json(f"{base_url.rstrip('/')}/evidence", {"query": query, "k": k})


def metrics_chrf_bleu(hyp: str, ref: str) -> tuple[float | None, float | None]:
    if sacrebleu is None:
        return None, None
    hyp = hyp or ""
    ref = ref or ""
    chrf = sacrebleu.sentence_chrf(hyp, [ref]).score
    bleu = sacrebleu.sentence_bleu(hyp, [ref]).score
    return round(chrf, 2), round(bleu, 2)


def method_layer(method: str | None) -> str:
    """Agrupa el `method` del motor en las capas pedidas por el evaluador."""
    deterministic = {
        "caquiona_frase", "caquiona", "caquiona_regla", "dict_personalizado",
        "overlay", "canonico", "expresion", "morfologia", "composicion",
        "lexico", "par_inverso", "diccionario_exacto",
    }
    if method in deterministic:
        return "regla_determinista"
    if method == "rag":
        return "tfidf_coseno"
    if method == "inferencia":
        return "sin_match_o_bajo_umbral"
    return method or "desconocido"


def token_overlap_ratio(ref: str, text: str) -> float:
    rt = set(re.findall(r"[\wáéíóúñü]+", norm(ref)))
    tt = set(re.findall(r"[\wáéíóúñü]+", norm(text)))
    if not rt:
        return 0.0
    return len(rt & tt) / len(rt)
