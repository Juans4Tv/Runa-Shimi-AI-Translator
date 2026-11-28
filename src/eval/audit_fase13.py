"""Fase 13 - Auditoría final de calidad (análisis, sin generar/entrenar/descargar).

Clasifica las 334 traducciones (167 kch->es + 167 es->kch) en:
  A = correcta y respaldada
  B = parcialmente correcta
  C = léxicamente correcta pero gramaticalmente incompleta
  D = incorrecta
  E = sin evidencia suficiente
(Heurística documentada; complementa chrF con solapamiento de contenido).

Además: tasa de conservación de significado, matriz confianza vs calidad,
30 mejores/peores, análisis de 14 regresiones, homónimos/lexicalizados y
patrón de sintaxis implementable.

Salida: data/eval/fidelity/fase13.json + reporte.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

import sacrebleu

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "data" / "eval" / "fidelity"

SPANISH_STOP = set("de la el los las y que a en un una con por para del al es se su sus lo le te me no si pero más como al".split())


def load_jsonl(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def toks(s, direction):
    words = re.findall(r"[a-zñáéíóúü]+", s.lower())
    if direction == "kch_es":
        return [w for w in words if w not in SPANISH_STOP and len(w) >= 2]
    return [w for w in words if len(w) >= 2]


def stem_common(a: str, b: str) -> bool:
    if a == b:
        return True
    n = 0
    for i in range(min(len(a), len(b))):
        if a[i] == b[i]:
            n += 1
        else:
            break
    return n >= 4


def overlap(pred, ref, direction):
    a, b = set(toks(pred, direction)), set(toks(ref, direction))
    if not a or not b:
        return 0.0
    match = 0
    for x in a:
        if any(stem_common(x, y) for y in b):
            match += 1
    return match / len(a | b)


def classify(row) -> str:
    pred, ref, direction = row["pred"], row["tgt"], row["direction"]
    chrf = sacrebleu.sentence_chrf(pred, [ref]).score
    ov = overlap(pred, ref, direction)
    pct = row.get("porcentaje_respaldado", 0)
    if pct < 70 or row.get("unsupported"):
        return "E"
    if chrf >= 55 and ov >= 0.4:
        return "A"
    if chrf >= 30 and ov >= 0.25:
        return "B"
    if ov >= 0.25:
        return "C"
    return "D"


def main() -> int:
    rows = load_jsonl(OUT / "traces.jsonl")
    for r in rows:
        r["clase"] = classify(r)
        r["chrF"] = round(sacrebleu.sentence_chrf(r["pred"], [r["tgt"]]).score, 1)

    dist = {"kch_es": {}, "es_kch": {}}
    mean_pres = {"kch_es": {}, "es_kch": {}}
    for d in ("kch_es", "es_kch"):
        sub = [r for r in rows if r["direction"] == d]
        n = len(sub)
        for c in "ABCDE":
            dist[d][c] = round(sum(1 for r in sub if r["clase"] == c) / n * 100, 1)
        # conserva significado: A + B + C (C = léxica correcta, gramática incompleta)
        for label, classes in [("A", ["A"]), ("A+B", ["A", "B"]), ("A+B+C", ["A", "B", "C"])]:
            mean_pres[d][label] = round(sum(1 for r in sub if r["clase"] in classes) / n * 100, 1)

    # matriz de confianza vs calidad
    conf_mat = {}
    for r in rows:
        b = "0.0-0.4" if r["confidence"] < 0.4 else ("0.4-0.7" if r["confidence"] < 0.7 else "0.7-1.0")
        conf_mat.setdefault(b, {}).setdefault(r["clase"], 0)
        conf_mat[b][r["clase"]] += 1

    # 30 mejores / 30 peores (15 por dirección)
    best, worst = [], []
    for d in ("kch_es", "es_kch"):
        sub = sorted([r for r in rows if r["direction"] == d], key=lambda r: -r["chrF"])
        best += sub[:15]
        worst += sorted([r for r in rows if r["direction"] == d], key=lambda r: r["chrF"])[:15]
    best_s = [{"d": r["direction"], "src": r["src"], "ref": r["tgt"], "pred": r["pred"],
               "chrF": r["chrF"], "clase": r["clase"], "ev": r["evidencia"], "conf": r["confidence"]} for r in best]
    worst_s = [{"d": r["direction"], "src": r["src"], "ref": r["tgt"], "pred": r["pred"],
                "chrF": r["chrF"], "clase": r["clase"], "ev": r["evidencia"], "unsup": r["unsupported"]} for r in worst]

    # 14 regresiones
    reg = json.loads((OUT / "auditoria_regresiones.json").read_text(encoding="utf-8"))

    # homónimos y lexicalizados: tokens sin evidencia y palabras con varias entradas
    unsup_tokens = {}
    for r in rows:
        for t in r.get("unsupported", []):
            unsup_tokens[t] = unsup_tokens.get(t, 0) + 1

    # patrón de sintaxis: para clase C, qué marcadores de persona/tiempo aparecen en ref
    c_rows = [r for r in rows if r["clase"] == "C"]
    pattern = {}
    import re as _re
    person_marks = {"nchik": "1pl", "nkichik": "2pl", "nki": "2sg", "ni": "1sg",
                    "n": "3sg", "kuna": "pl", "rka": "pasado", "sha": "fut1sg",
                    "shun": "fut1pl", "shka": "perfecto", "chun": "subj", "naya": "deseo"}
    for r in c_rows:
        ref_toks = toks(r["tgt"], r["direction"])
        if r["direction"] == "es_kch":  # ref es kichwa
            for m, name in person_marks.items():
                if any(t.endswith(m) for t in ref_toks):
                    pattern[name] = pattern.get(name, 0) + 1

    summary = {
        "nota": "Auditoría automática heurística (chrF + solapamiento de contenido). No es revisión humana.",
        "distribucion_A_B_C_D_E": dist,
        "conserva_significado_pct": mean_pres,
        "matriz_confianza_vs_calidad": {k: v for k, v in sorted(conf_mat.items())},
        "mejores_30": best_s,
        "peores_30": worst_s,
        "regresiones_14": reg,
        "tokens_sin_evidencia": sorted(unsup_tokens.items(), key=lambda x: -x[1])[:40],
        "n_clase_C": len(c_rows),
        "marcadores_en_C_es_kch": pattern,
    }
    (OUT / "fase13.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"distribucion": dist, "conserva_significado": mean_pres,
                      "matriz": {k: v for k, v in sorted(conf_mat.items())},
                      "n_clase_C": len(c_rows), "marcadores_C_es_kch": pattern},
                     ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
