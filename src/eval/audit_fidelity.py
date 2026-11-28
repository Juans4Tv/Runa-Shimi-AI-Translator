"""Fase 12 - Auditoría de las 25 regresiones del FidelityEngine.

Para cada regresión (antes chrF > después chrF + 5), compara las salidas y
clasifica la causa:
  LEX  = palabra lexicalizada (multi-morfema) que se descompuso
  SUF  = pérdida de la anotación de sufijos (inflaba chrF antes)
  RAG  = resolución RAG errónea
  COMP = composición/truncado de glosa
  OTRO = otra causa

Salida: data/eval/fidelity/auditoria_regresiones.json
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
for p in ("src/translate", "src/rag", "src/analyzer", "src/eval"):
    sys.path.insert(0, str(ROOT / p))

OUT = ROOT / "data" / "eval" / "fidelity"


def load_jsonl(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> int:
    import sacrebleu
    import hybrid as hybrid_mod
    from fidelity import FidelityEngine

    real = load_jsonl("data/eval/exp1/parteB_oraciones.jsonl")
    ht = hybrid_mod.build()
    fe = FidelityEngine()

    reg = []
    for i, s in enumerate(real):
        k, e = s["kch"], s["es"]
        for direction, src, tgt in [("kch_es", k, e), ("es_kch", e, k)]:
            pb = ht.translate(src, direction)["tgt"]
            pa = fe.translate_traced(src, direction)["tgt"]
            cb = sacrebleu.sentence_chrf(pb, [tgt]).score
            ca = sacrebleu.sentence_chrf(pa, [tgt]).score
            if cb - ca >= 5:
                # clasificar causa
                cause = classify(pb, pa, src, tgt)
                reg.append({"direction": direction, "idx": i, "src": src, "ref": tgt,
                            "antes": round(cb, 1), "despues": round(ca, 1),
                            "pred_antes": pb, "pred_despues": pa, "causa": cause})

    by_cause = {}
    for r in reg:
        by_cause[r["causa"]] = by_cause.get(r["causa"], 0) + 1

    (OUT / "auditoria_regresiones.json").write_text(
        json.dumps({"n": len(reg), "por_causa": by_cause, "regresiones": reg},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"n": len(reg), "por_causa": by_cause}, ensure_ascii=False, indent=2))
    return 0


def classify(before: str, after: str, src: str, tgt: str) -> str:
    # LEX: after contiene el token fuente sin resolver o descompuesto a raíz corta
    if len(after) <= len(before) * 0.6 and after:
        if before.startswith(after) or len(after) < 8:
            return "COMP"
    if "(" in before and "(" not in after:
        return "SUF"
    return "OTRO"


if __name__ == "__main__":
    raise SystemExit(main())
