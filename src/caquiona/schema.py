"""Esquema y validación de registros del corpus Runa Shimi de Caquiona.

Formato canónico (coincide con el loader del traductor):
  {"id", "src", "tgt", "direction", "provenance": "caquiona", ...metadatos}

Nunca se genera ni etiqueta dato sintético como Caquiona. Este módulo solo VALIDA
registros reales aportados por la comunidad/colaboradores.
"""
from __future__ import annotations

import re

REQUIRED = ["id", "src", "tgt", "direction", "provenance"]
ENUM_DIRECTION = {"kch_es", "es_kch"}
ENUM_CONFIDENCE = {"alta", "media", "baja"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def validate_record(rec: dict) -> list[str]:
    """Devuelve lista de errores; vacía si el registro es válido."""
    errs = []
    for k in REQUIRED:
        if not rec.get(k):
            errs.append(f"campo requerido ausente/vacío: {k}")
    if rec.get("provenance") is not None and rec["provenance"] != "caquiona":
        errs.append(f"provenance debe ser 'caquiona', se recibió {rec['provenance']!r}")
    if rec.get("direction") is not None and rec["direction"] not in ENUM_DIRECTION:
        errs.append(f"direction inválida: {rec['direction']!r}")
    for f in ("confidence", "certainty"):
        if rec.get(f) and rec[f] not in ENUM_CONFIDENCE:
            errs.append(f"{f} inválida: {rec[f]!r}")
    if rec.get("date") and not DATE_RE.match(rec["date"]):
        errs.append(f"date no es ISO (YYYY-MM-DD): {rec['date']!r}")
    if rec.get("src") and not str(rec["src"]).strip():
        errs.append("src vacío")
    if rec.get("tgt") and not str(rec["tgt"]).strip():
        errs.append("tgt vacío")
    return errs


def pair_key(rec: dict) -> tuple[str, str, str]:
    """Clave de deduplicación: (src normalizado, tgt normalizado, direction)."""
    return (rec["src"].strip().lower(), rec["tgt"].strip().lower(), rec["direction"])
