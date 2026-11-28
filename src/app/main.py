"""API REST del traductor híbrido (prototipo de referencia).

Endpoints:
- GET  /health                    -> estado y dispositivo (GPU/CPU)
- POST /translate                 -> traducción kch<->es con metadatos
- POST /evidence                  -> recuperación RAG (evidencia) para una consulta
- GET  /dictionary                -> listado del diccionario del usuario (Mongo)
- POST /dictionary/import         -> importa {source,target,type} desde Excel (refresca caché)
- DELETE /dictionary/{id}         -> elimina una entrada (refresca caché)

El diccionario del usuario (colección `dictionary` de Mongo) se carga en memoria como
fuente prioritaria en ambas direcciones (es->kch por `source`, kch->es por `target`),
con invalidación de caché en cada import/delete (sin reiniciar el proceso).

Uso: python -m uvicorn src.app.main:app --host 0.0.0.0 --port 8000
"""
from __future__ import annotations

import os
import pathlib
import re
import sys
import threading
import time
import unicodedata

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from pymongo import MongoClient
from bson import ObjectId

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
for p in ("src/translate", "src/rag", "src/analyzer"):
    sys.path.insert(0, str(ROOT / p))

import hybrid  # noqa: E402
import retriever  # noqa: E402
from contextual import ContextualTranslator  # noqa: E402

app = FastAPI(
    title="Traductor Kichwa (referencia) - prototipo contextual",
    version="0.20.0",
    description="Traductor híbrido contextual kichwa<->español (kichwa_ecuador). "
                "No es un traductor Yanakona/Caquiona definitivo.",
)

# CORS: orígenes permitidos vía variable de entorno (comma-separados).
_cors = os.environ.get(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,"
    "http://localhost:4200,http://127.0.0.1:4200,"  # frontend profesor (Angular)
    "http://localhost:3000,http://127.0.0.1:3000",  # frontend estudiantes (React)
)
allow_origins = [o.strip() for o in _cors.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Traductor e índice cargados una sola vez (lazy). El lock evita que requests
# concurrentes dupliquen la carga de índices/GPU en el arranque.
_translator = None
_retriever = None
_lock = threading.Lock()


def get_translator():
    global _translator
    if _translator is None:
        with _lock:
            if _translator is None:
                _translator = ContextualTranslator()
    return _translator


def _get_user_dict_entries() -> list[dict]:
    """Lee el diccionario personalizado desde Mongo (colección `dictionary`).
    Devuelve una lista de entradas públicas {source, target, type}."""
    try:
        col = get_dict_collection()
        return list(col.find({}))
    except Exception:
        return []


def _refresh_user_dict() -> None:
    """(Re)carga el diccionario del usuario en memoria del traductor (caché
    con invalidación). Sin reinicio del proceso; se invoca al arrancar y tras
    cada /dictionary/import o DELETE /dictionary/{id}."""
    try:
        translator = get_translator()
        translator.set_user_dict(_get_user_dict_entries())
    except Exception:
        pass


def _ensure_user_dict_loaded() -> None:
    """Garantiza la carga inicial del diccionario del usuario (una sola vez)."""
    if not getattr(get_translator(), "_user_dict_loaded", False):
        with _lock:
            if not getattr(get_translator(), "_user_dict_loaded", False):
                _refresh_user_dict()
                get_translator()._user_dict_loaded = True


def get_retriever():
    global _retriever
    if _retriever is None:
        with _lock:
            if _retriever is None:
                _retriever = retriever.load()
    return _retriever


class TranslateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    direction: str = Field(..., description="kch_es | es_kch")
    k: int = Field(3, ge=0, le=10, description="nº de evidencias RAG a incluir")


class EvidenceRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    k: int = Field(5, ge=1, le=20)


class DictEntry(BaseModel):
    source: str = Field(..., min_length=1)
    target: str = Field(..., min_length=1)
    type: str = Field("", description="tipo de palabra (sustantivo, verbo, saludo, ...)")


class DictImportRequest(BaseModel):
    entries: list[DictEntry] = Field(..., description="filas {source,target,type} parseadas desde el Excel")


_MONGO_URI = os.environ.get(
    "DICT_MONGO_URI",
    "mongodb://127.0.0.1:27017/fcunicauca",
)
_mongo = None
_mongo_lock = threading.Lock()


def get_dict_collection():
    global _mongo
    if _mongo is None:
        with _mongo_lock:
            if _mongo is None:
                client = MongoClient(_MONGO_URI, serverSelectionTimeoutMS=4000)
                _mongo = client["fcunicauca"]["dictionary"]
    return _mongo


def _norm(value: str) -> str:
    return (value or "").strip().lower()


def _public(entry: dict) -> dict:
    return {
        "_id": str(entry["_id"]),
        "source": entry.get("source", ""),
        "target": entry.get("target", ""),
        "type": entry.get("type", ""),
    }


@app.get("/health")
def health():
    ht = get_translator()
    return {
        "status": "ok",
        "device": ht.retriever._dev.type if ht.retriever else "n/a",
        "indices": {
            "k2c_head": len(ht.k2c_head),
            "c2k_head": len(ht.c2k_head),
            "pairs_es2kch": len(ht.es2kch),
            "pairs_kch2es": len(ht.kch2es),
        },
        "caquiona_overlay": len(ht.caquiona),
        "version": app.version,
    }


@app.post("/translate")
def translate(req: TranslateRequest):
    if req.direction not in ("kch_es", "es_kch"):
        raise HTTPException(status_code=422, detail="direction debe ser kch_es | es_kch")
    _ensure_user_dict_loaded()
    ht = get_translator()
    t0 = time.time()
    res = ht.translate_traced(req.text, req.direction)
    res["latency_ms"] = round((time.time() - t0) * 1000, 1)
    res["direction"] = req.direction
    # interfaz pública: translation / confidence / method / evidence / analysis / inferred
    out = {
        "translation": res["tgt"],
        "direction": res["direction"],
        "confidence": res["confidence"],
        "method": res["method"],
        "evidence": res["evidence"],
        "analysis": {
            "tokens": res["analysis"]["tokens"],
            "reglas": res["analysis"]["reglas"],
            "unsupported": res["analysis"]["unsupported_parts"],
            "porcentaje_respaldado": res["porcentaje_respaldado"],
            "caquiona": res["analysis"].get("caquiona"),
        },
        "inferred": res.get("inferred", False),
        "compatible_caquiona": res["compatible_caquiona"],
        "provenance": res["provenance"],
        "latency_ms": res["latency_ms"],
    }
    return out


@app.post("/evidence")
def evidence(req: EvidenceRequest):
    r = get_retriever()
    hits = r.retrieve(req.query, req.k)
    return {"query": req.query, "hits": hits}


@app.get("/dictionary")
def dictionary(search: str = ""):
    """Listado del diccionario (Mongo). Filtra por source/target/type si se pasa ?search=."""
    col = get_dict_collection()
    q = {}
    if search:
        rx = re.compile(re.escape(search.strip()), re.IGNORECASE)
        q = {"$or": [{"source": rx}, {"target": rx}, {"type": rx}]}
    docs = sorted(
        (d for d in col.find(q)),
        key=lambda d: _orden_key(d.get("source") or ""),
    )
    return [_public(d) for d in docs]


def _orden_key(value: str) -> str:
    """Clave de orden natural (sin mayúsculas, acentos ni espacios) para el diccionario."""
    value = (value or "").casefold()
    return "".join(
        c for c in unicodedata.normalize("NFD", value)
        if c.isalnum() and not unicodedata.combining(c)
    )


@app.post("/dictionary/import")
def dictionary_import(req: DictImportRequest) -> dict:
    """Procesa filas del Excel (source/target/type).

    Reglas (confirmadas con el cliente):
    - Mismo source+target exacto -> duplicada (se omite).
    - source ya existe pero target distinto -> se actualiza target/type.
    - source no existe -> se inserta.
    Devuelve resumen {insertadas, actualizadas, duplicadas, total_procesadas}.
    """
    col = get_dict_collection()
    insertadas: list[dict] = []
    actualizadas: list[dict] = []
    duplicadas: list[dict] = []

    for e in req.entries:
        src = (e.source or "").strip() if isinstance(e.source, str) else ""
        tgt = (e.target or "").strip() if isinstance(e.target, str) else ""
        typ = (e.type or "").strip() if isinstance(e.type, str) else ""
        if not src or not tgt:
            continue  # filas vacías/inválidas se descartan

        existing = col.find_one({"source": {"$regex": f"^{re.escape(src)}$", "$options": "i"}})
        if existing:
            if _norm(existing.get("target", "")) == _norm(tgt):
                duplicadas.append({"source": src, "target": tgt})
            else:
                col.update_one(
                    {"_id": existing["_id"]},
                    {"$set": {"target": tgt, "type": typ}},
                )
                actualizadas.append({"source": src, "target_anterior": existing.get("target", ""), "target": tgt})
        else:
            res = col.insert_one({"source": src, "target": tgt, "type": typ})
            insertadas.append({"source": src, "target": tgt, "_id": str(res.inserted_id)})

    _refresh_user_dict()

    return {
        "insertadas": insertadas,
        "actualizadas": actualizadas,
        "duplicadas": duplicadas,
        "total_insertadas": len(insertadas),
        "total_actualizadas": len(actualizadas),
        "total_duplicadas": len(duplicadas),
        "total_procesadas": len(req.entries),
    }


@app.delete("/dictionary/{entry_id}")
def dictionary_delete(entry_id: str):
    col = get_dict_collection()
    if not ObjectId.is_valid(entry_id):
        raise HTTPException(status_code=400, detail="id inválido")
    res = col.delete_one({"_id": ObjectId(entry_id)})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="entrada no encontrada")

    _refresh_user_dict()

    return {"eliminada": entry_id}
