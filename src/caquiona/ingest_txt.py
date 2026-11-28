"""Ingesta del TXT de conocimiento Runa Shimi de Caquiona -> corpus caquiona.

Convierte `deepseek_jsonl_20260827_212b5c.txt` (408 registros JSONL) al formato
canónico de data/caquiona/glosses.jsonl (provenance=caquiona), conservando:
- fuente exacta (PDF + página)
- certeza refinada: "equivalencia directa" -> alta; "inferido/ambigüedad/
  posible variante/posible error" -> media.
- metadatos: pos, significado, ejemplo, contexto, observaciones, ortografía original.

Dirección: el TXT es Runa Shimi -> español (kch_es). Se escribe la equivalencia
kch_es; la dirección inversa (es_kch) la construye CaquionaKnowledge en memoria.

Nunca inventa datos ni convierte sintéticos en Caquiona.

Uso: python -m src.caquiona.ingest_txt [--file deepseek_jsonl_20260827_212b5c.txt]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src" / "caquiona"))

from schema import pair_key  # noqa: E402

DEFAULT_TXT = "deepseek_jsonl_20260827_212b5c.txt"
OUT = ROOT / "data" / "caquiona" / "glosses.jsonl"
LOG = ROOT / "data" / "caquiona" / "_ingest_log.jsonl"

LOW_CERTAINTY_HINTS = ("inferido", "inferida", "ambigüedad", "ambigu", "posible", "?", "error")


def load_jsonl(p: pathlib.Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def certainty(obs: str, nivel: str) -> str:
    if nivel != "alto":
        return nivel if nivel in ("alta", "media", "baja") else "media"
    if obs and any(h.lower() in obs.lower() for h in LOW_CERTAINTY_HINTS):
        return "media"
    return "alta"


def norm_key(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


def convert(rec: dict, idx: int) -> dict:
    obs = rec.get("observaciones") or ""
    return {
        "id": f"caq-txt-{idx:04d}",
        "src": rec["texto_original"],
        "tgt": rec["traduccion"],
        "direction": "kch_es",  # Runa Shimi -> español
        "provenance": "caquiona",
        "pos": rec.get("categoria_gramatical"),
        "meaning": rec.get("significado"),
        "example": rec.get("ejemplo_uso"),
        "source": rec.get("fuente"),
        "context": rec.get("contexto"),
        "certainty": certainty(obs, rec.get("nivel_certeza") or "alto"),
        "confidence": certainty(obs, rec.get("nivel_certeza") or "alto"),
        "clasificacion": rec.get("clasificacion"),
        "idioma_variedad": rec.get("idioma_variedad"),
        "ortografia_original": rec["texto_original"],  # preserva mayúsculas/variante
        "community": "Caquiona, Almaguer, Cauca",
        "validator": "persona conocedora de Caquiona/Runa Shimi (aportado por el responsable del proyecto)",
        "consent": "aportado por el responsable del proyecto",
        "notes": obs,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(ROOT / DEFAULT_TXT))
    ap.add_argument("--caquiona-dir", default=str(ROOT / "data" / "caquiona"))
    args = ap.parse_args()
    src = pathlib.Path(args.file)
    caq_dir = pathlib.Path(args.caquiona_dir)
    caq_dir.mkdir(parents=True, exist_ok=True)

    txt = load_jsonl(src)
    converted = [convert(r, i) for i, r in enumerate(txt)]

    # dedup por (src, tgt, direction) conservando el primero
    seen = set()
    dedup = []
    for rec in converted:
        k = pair_key(rec)
        if k in seen:
            continue
        seen.add(k)
        dedup.append(rec)

    with open(OUT, "w", encoding="utf-8") as f:
        for rec in dedup:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    import collections
    certeza = collections.Counter(r["certainty"] for r in dedup)
    pos = collections.Counter(r["pos"] for r in dedup)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"archivo": str(src), "origen": len(txt), "escritos": len(dedup),
                            "certeza": dict(certeza), "pos": dict(pos),
                            "provenance": "caquiona"}, ensure_ascii=False) + "\n")
    print(json.dumps({"escritos": len(dedup), "certeza": dict(certeza),
                      "provenance": "caquiona", "salida": str(OUT)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
