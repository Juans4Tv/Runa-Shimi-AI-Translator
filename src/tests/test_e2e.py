"""Pruebas end-to-end de la API + CLI + híbrido (Fase 11).

Dos niveles:
1. TestClient (ASGI en proceso): rutas, validación y respuestas.
2. Servidor real (uvicorn en subproceso) + httpx: stack HTTP completo.

Ejecutar: python -m pytest src/tests/test_e2e.py -q
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import time

import httpx
import pytest
from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src" / "app"))

from main import app  # noqa: E402

client = TestClient(app)


@pytest.fixture(scope="module")
def server():
    """Servidor uvicorn real en puerto efímero."""
    port = "8137"
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "src.app.main:app", "--host", "127.0.0.1", "--port", port],
        cwd=str(ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"
    for _ in range(60):
        try:
            httpx.get(f"{url}/health", timeout=1.0)
            break
        except Exception:
            time.sleep(0.5)
    yield url
    proc.terminate()
    proc.wait(timeout=10)


# ---- Nivel 1: TestClient ----------------------------------------------
def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["device"] == "cuda"


def test_translate_es_kch():
    r = client.post("/translate", json={"text": "yo como", "direction": "es_kch"})
    assert r.status_code == 200
    body = r.json()
    assert body["translation"].strip()  # traducción no vacía
    assert body["direction"] == "es_kch"
    # Caquiona es fuente primaria: compatible_caquiona puede ser validado o unknown
    assert body["compatible_caquiona"] in ("unknown", "validado")
    assert "latency_ms" in body
    assert body["method"] in ("lexico", "morfologia", "expresion", "composicion", "inferencia", "rag", "overlay", "canonico", "caquiona", "caquiona_frase")


def test_translate_kch_es_inflected():
    r = client.post("/translate", json={"text": "mikuchishkakuna", "direction": "kch_es", "k": 2})
    assert r.status_code == 200
    body = r.json()
    assert body["translation"].strip()
    assert body["method"] in ("morfologia", "inferencia", "composicion")
    assert body["evidence"] in ("alta", "media", "baja")


def test_translate_invalid_direction():
    r = client.post("/translate", json={"text": "hola", "direction": "xx"})
    assert r.status_code == 422


def test_evidence():
    r = client.post("/evidence", json={"query": "casa", "k": 3})
    assert r.status_code == 200
    hits = r.json()["hits"]
    assert 1 <= len(hits) <= 3
    assert hits[0]["score"] > 0


# ---- Nivel 2: servidor real (HTTP completo) ------------------------------
def test_real_server_translate(server):
    r = httpx.post(f"{server}/translate", json={"text": "wasi", "direction": "kch_es"})
    assert r.status_code == 200
    body = r.json()
    assert body["translation"] and body["method"] in ("lexico", "morfologia", "expresion", "composicion", "inferencia", "rag", "overlay", "canonico", "caquiona", "caquiona_frase")


def test_real_server_health(server):
    r = httpx.get(f"{server}/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_cli_translates():
    p = subprocess.run(
        [sys.executable, "-m", "src.app.cli", "wasiman", "kch_es", "--json"],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
    )
    assert p.returncode == 0, p.stderr
    body = json.loads(p.stdout)
    assert "casa" in body["tgt"] or "vivienda" in body["tgt"]
    assert body["method"] == "caquiona_regla"  # caso -man sobre tallo Caquiona


def test_concurrent_translate(server):
    """Concurrencia básica: 8 requests paralelas no deben fallar ni devolver vacío."""
    import asyncio

    async def run():
        async with httpx.AsyncClient() as c:
            async def one():
                r = await c.post(f"{server}/translate",
                                 json={"text": "wasi", "direction": "kch_es"})
                return r
            return await asyncio.gather(*[one() for _ in range(8)])

    responses = asyncio.run(run())
    assert all(r.status_code == 200 for r in responses)
    assert all(r.json()["translation"].strip() for r in responses)


def test_invalid_direction_library():
    """El traductor (capa de librería) debe rechazar direcciones inválidas."""
    sys.path.insert(0, str(ROOT / "src" / "translate"))
    sys.path.insert(0, str(ROOT / "src" / "rag"))
    sys.path.insert(0, str(ROOT / "src" / "analyzer"))
    import hybrid  # noqa: E402
    ht = hybrid.build()
    try:
        ht.translate("wasi", "xx")
    except ValueError as e:
        assert "direction" in str(e)
    else:
        raise AssertionError("no lanzó ValueError")
