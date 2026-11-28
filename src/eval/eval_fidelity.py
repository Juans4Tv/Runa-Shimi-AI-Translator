"""Evaluación de fidelidad/evidencia - Fase 8/11.

Compara ANTES (híbrido original) vs DESPUÉS (FidelityEngine) sobre las 167
oraciones reales congeladas (nunca modificadas). Produce:
- métricas chrF2/BLEU/exact por dirección.
- traza de fidelidad por token (palabras encontradas, morfemas, reglas, evidencia RAG,
  confianza, partes no respaldadas).
- cobertura real: % tokens resueltos por método (exacto/morfología/RAG/sin evidencia).
- 50 ejemplos comparativos, errores corregidos, errores sin solución.

Sin sintéticos, sin fine-tuning, sin etiquetar como Caquiona.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

import sacrebleu

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
for p in ("src/translate", "src/rag", "src/analyzer", "src/eval"):
    sys.path.insert(0, str(ROOT / p))

import hybrid as hybrid_mod  # noqa: E402
import metrics as m  # noqa: E402

OUT = ROOT / "data" / "eval" / "fidelity"


def load_jsonl(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def norm(s):
    return re.sub(r"\s+", " ", s.strip().lower())


def score(preds):
    sc = m.score_predictions(preds)
    exact = sum(1 for p in preds if norm(p["pred"]) == norm(p["tgt"]))
    return {"n": len(preds), "bleu": sc["bleu"], "chrf2": sc["chrF2"],
            "exact_match_pct": round(exact / len(preds) * 100, 2)}


def sent_chrf(pred, tgt):
    return sacrebleu.sentence_chrf(pred, [tgt]).score


def _top_improvements(before, after, k=20):
    rows = []
    for d in ("kch_es", "es_kch"):
        for i in range(len(after[d])):
            cb = sent_chrf(before[d][i]["pred"], before[d][i]["tgt"])
            ca = sent_chrf(after[d][i]["pred"], after[d][i]["tgt"])
            rows.append((ca - cb, d, i, round(cb, 1), round(ca, 1)))
    rows.sort(key=lambda x: -x[0])
    out = []
    for delta, d, i, cb, ca in rows[:k]:
        a = after[d][i]
        out.append({"direction": d, "idx": i, "src": a["src"], "referencia": a["tgt"],
                    "antes": a["tgt"] if False else None, "chrF_antes": cb, "chrF_despues": ca,
                    "traduccion": a["pred"]})
        # corregir: referencias
        out[-1]["antes_traduccion"] = before[d][i]["pred"]
    return out


def _worst_translations(after, k=20):
    rows = []
    for d in ("kch_es", "es_kch"):
        for i in range(len(after[d])):
            ca = sent_chrf(after[d][i]["pred"], after[d][i]["tgt"])
            rows.append((ca, d, i))
    rows.sort(key=lambda x: x[0])
    out = []
    for ca, d, i in rows[:k]:
        a = after[d][i]
        out.append({"direction": d, "idx": i, "src": a["src"], "referencia": a["tgt"],
                    "chrF": round(ca, 1), "traduccion": a["pred"],
                    "unsupported": a["unsupported"], "evidencia": a["evidencia"]})
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    from fidelity import FidelityEngine
    real = load_jsonl("data/eval/exp1/parteB_oraciones.jsonl")
    assert len(real) == 167

    ht = hybrid_mod.build()
    fe = FidelityEngine()

    before = {"kch_es": [], "es_kch": []}
    after = {"kch_es": [], "es_kch": []}
    traces = {"kch_es": [], "es_kch": []}
    for s in real:
        k, e = s["kch"], s["es"]
        for direction, src, tgt in [("kch_es", k, e), ("es_kch", e, k)]:
            pb = ht.translate(src, direction)["tgt"]
            pa = fe.translate_traced(src, direction)
            before[direction].append({"src": src, "tgt": tgt, "pred": pb})
            pa["pred"] = pa["tgt"]  # traducción producida
            pa["tgt"] = tgt        # referencia
            after[direction].append(pa)

    metrics = {d: {"antes": score(before[d]), "despues": score(after[d])} for d in ("kch_es", "es_kch")}

    # ---- cobertura real y fidelidad agregada --------------------------------
    cov = {}
    for d in ("kch_es", "es_kch"):
        agg = {}
        confs = []
        total = 0
        for row in after[d]:
            for t in row["trace"]["tokens"]:
                total += 1
                method = "exacto" if t["method"] == "diccionario_exacto" else t["method"]
                agg[method] = agg.get(method, 0) + 1
                confs.append(t["confidence"])
        agg["total_tokens"] = total
        for k in list(agg.keys()):
            if k != "total_tokens":
                agg[k + "_pct"] = round(agg[k] / total * 100, 1)
                agg.pop(k)
        agg["confianza_media"] = round(sum(confs) / len(confs), 2)
        cov[d] = agg

    # ---- métricas de fidelidad adicionales -----------------------------------
    fid = {}
    for d in ("kch_es", "es_kch"):
        n_sent = len(after[d])
        fully = sum(1 for r in after[d] if not r["trace"]["unsupported_parts"])
        no_ev = sum(1 for r in after[d] if not r["trace"]["unsupported_parts"] and False)  # placeholder
        pct_fully = round(fully / n_sent * 100, 1)
        pct_backed = round(sum(r["porcentaje_respaldado"] for r in after[d]) / n_sent, 1)
        pct_none = round(sum(1 for r in after[d] if r["porcentaje_respaldado"] == 0) / n_sent * 100, 1)
        pct_partial = round(100 - pct_fully - pct_none, 1)
        # tasa de expresiones documentadas reconocidas (headwords multi-palabra en eval)
        expressions = sum(1 for r in after[d] if r["metodo"] == "expresion")
        pct_exp = round(expressions / n_sent * 100, 1)
        fid[d] = {"oraciones_totalmente_respaldadas_pct": pct_fully,
                  "oraciones_parcialmente_respaldadas_pct": pct_partial,
                  "oraciones_sin_evidencia_pct": pct_none,
                  "porcentaje_promedio_respaldado": pct_backed,
                  "expresiones_documentadas_reconocidas": expressions,
                  "expresiones_documentadas_pct": pct_exp}

    # ---- 50 ejemplos comparativos + errores ---------------------------------
    lines = ["= " * 40, "EJEMPLOS COMPARATIVOS ANTES vs DESPUÉS (Fase 8/11)", "= " * 40]
    improved = []
    regressed = []
    unsolved = []
    picks = {"kch_es": [], "es_kch": []}
    for d in ("kch_es", "es_kch"):
        diffs = []
        for i in range(len(before[d])):
            cb, ca = sent_chrf(before[d][i]["pred"], before[d][i]["tgt"]), sent_chrf(after[d][i]["pred"], after[d][i]["tgt"])
            diffs.append((ca - cb, i))
            if ca - cb >= 5:
                improved.append((d, i, round(cb, 1), round(ca, 1)))
            elif cb - ca >= 5:
                regressed.append((d, i, round(cb, 1), round(ca, 1)))
            if ca < 30 or after[d][i]["trace"]["unsupported_parts"]:
                unsolved.append((d, i, round(ca, 1)))
        # 25 representativos por dirección: 12 mejorados + 8 sin cambio + 5 regresados
        diffs_sorted = sorted(diffs, key=lambda x: -x[0])
        picks[d] = [diffs_sorted[k][1] for k in range(min(12, len(diffs_sorted)))]
        same = [i for _, i in diffs if abs(_) < 5][:8]
        reg = [i for _, i in sorted([x for x in diffs if x[0] <= -5], key=lambda x: x[0])][:5]
        picks[d] += same + reg

    for d in ("kch_es", "es_kch"):
        lines.append(f"\n--- {d} ---")
        for i in picks[d]:
            b, a = before[d][i], after[d][i]
            cb, ca = sent_chrf(b["pred"], b["tgt"]), sent_chrf(a["pred"], a["tgt"])
            arrow = "▲" if ca - cb >= 5 else ("▼" if cb - ca >= 5 else "·")
            lines.append(f"{arrow} chrF {cb:.1f}->{ca:.1f} | src: {a['src'][:34]}")
            lines.append(f"     ref: {a['tgt'][:44]}")
            lines.append(f"     ant: {b['pred'][:44]}")
            lines.append(f"     des: {a['pred'][:44]} | conf {a['confidence']}")

    report = {
        "provenance": "kichwa_ecuador (167 reales congeladas); nunca caquiona/yanacona/sintetico",
        "metricas": metrics,
        "cobertura_real": cov,
        "fidelidad": fid,
        "errores_corregidos_n": len(improved),
        "errores_regresados_n": len(regressed),
        "errores_sin_solucion_n": len(unsolved),
        "errores_corregidos": improved[:20],
        "errores_regresados": regressed[:20],
        "errores_sin_solucion": unsolved[:30],
        "mejores_mejoras": _top_improvements(before, after, 20),
        "peores_traducciones": _worst_translations(after, 20),
    }
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "traces.jsonl").write_text(
        "\n".join(json.dumps({"direction": d, **r}, ensure_ascii=False) for d in ("kch_es", "es_kch") for r in after[d]),
        encoding="utf-8")
    (OUT / "ejemplos_comparativos.txt").write_text("\n".join(lines), encoding="utf-8")
    # ---- tabla de auditoría humana simulada (167) ----------------------------
    tabla = []
    for d in ("kch_es", "es_kch"):
        for r in after[d]:
            toks = r["trace"]["tokens"]
            metodos = sorted({t["method"] for t in toks})
            tabla.append({
                "direction": d, "src": r["src"], "referencia": r["tgt"],
                "traduccion": r["pred"], "metodo": r["metodo"], "evidencia": r["evidencia"],
                "confianza": r["confidence"], "porcentaje_respaldado": r["porcentaje_respaldado"],
                "unsupported": r["trace"]["unsupported_parts"],
                "conserva_significado": "por_revisar",  # requiere revisión humana
                "gramatical_segun_regla": ("si_documentada" if r["metodo"] in ("expresion", "composicion")
                                           else "no_aplica"),
            })
    (OUT / "auditoria_humana_simulada.jsonl").write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in tabla), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
