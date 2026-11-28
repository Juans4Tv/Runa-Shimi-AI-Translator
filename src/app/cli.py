"""CLI del traductor híbrido (prototipo de referencia).

Uso:
  python -m src.app.cli "casa" es_kch
  python -m src.app.cli "wasiman" kch_es --evidence 2
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
for p in ("src/translate", "src/rag", "src/analyzer"):
    sys.path.insert(0, str(ROOT / p))

import hybrid  # noqa: E402
from contextual import ContextualTranslator  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Traductor contextual kichwa (referencia)")
    ap.add_argument("text", help="texto a traducir")
    ap.add_argument("direction", choices=["kch_es", "es_kch"], help="dirección")
    ap.add_argument("--json", action="store_true", help="salida JSON completa")
    args = ap.parse_args()

    ht = ContextualTranslator()
    res = ht.translate_traced(args.text, args.direction)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    print(f"[{args.direction}] {args.text}")
    print(f"  -> {res['tgt']}")
    print(f"  método: {res['method']} | confianza: {res['confidence']} | "
          f"evidencia: {res['evidence']} | inferido: {res['inferred']}")
    if res["unsupported"]:
        print(f"  sin evidencia: {res['unsupported']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
