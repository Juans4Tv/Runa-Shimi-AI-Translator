"""Ingesta de datos reales Caquiona (provenance=caquiona).

Valida cada registro contra el esquema, rechaza los inválidos y añade los válidos
a data/caquiona/glosses.jsonl (deduplicando). Nunca mezcla con kichwa_ecuador/inga/sintetico.

Uso: python -m src.caquiona.ingest --file <nuevos.jsonl> [--caquiona-dir data/caquiona]
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src" / "caquiona"))

from schema import pair_key, validate_record  # noqa: E402


def load_jsonl(p: pathlib.Path) -> list[dict]:
    if not p.exists() or p.stat().st_size == 0:
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def ingest_file(new_file: pathlib.Path, caq_dir: pathlib.Path) -> dict:
    caq_dir.mkdir(parents=True, exist_ok=True)
    target = caq_dir / "glosses.jsonl"
    log = caq_dir / "_ingest_log.jsonl"

    nuevos = load_jsonl(new_file)
    existentes = load_jsonl(target)
    seen = {pair_key(r) for r in existentes}
    ok, rejected = [], []
    for rec in nuevos:
        errs = validate_record(rec)
        if errs:
            rejected.append({"id": rec.get("id"), "errores": errs})
            continue
        if pair_key(rec) in seen:
            rejected.append({"id": rec.get("id"), "errores": ["duplicado (mismo par y dirección)"]})
            continue
        seen.add(pair_key(rec))
        ok.append(rec)

    if ok:
        with open(target, "a", encoding="utf-8") as f:
            for rec in ok:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    entry = {
        "fecha": datetime.date.today().isoformat(),
        "archivo": str(new_file),
        "ingestados": len(ok),
        "rechazados": len(rejected),
        "detalles_rechazo": rejected[:50],
    }
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True, help="JSONL con registros Caquiona")
    ap.add_argument("--caquiona-dir", default=str(ROOT / "data" / "caquiona"))
    args = ap.parse_args()
    res = ingest_file(pathlib.Path(args.file), pathlib.Path(args.caquiona_dir))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 1 if res["rechazados"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
