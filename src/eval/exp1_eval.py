"""Experimento 1 - Evaluación honesta de referencia (kichwa_ecuador).

Partes:
  A) Formas flexionadas reales (extraídas de ejemplos RK) -> glosa de la raíz.
  B) Frases/oraciones realmente alineadas (ANEXO 4 RK, págs 243-244).
  C) Entradas held-out (headwords, splits de Fase 7, sin contaminación).

Reglas: solo kichwa_ecuador; sin datos inventados; sin etiquetar como Caquiona.
Si una parte no tiene datos suficientes, se documenta la limitación.

Salida: data/eval/exp1/{statistics.json, metrics_*.json, ejemplos_revision.txt}
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
for p in ("src/translate", "src/rag", "src/analyzer", "src/eval", "src/baseline"):
    sys.path.insert(0, str(ROOT / p))

import hybrid as hybrid_mod  # noqa: E402
import metrics as m  # noqa: E402
from morphology import MorphAnalyzer, vocab  # noqa: E402

OUT = ROOT / "data" / "eval" / "exp1"
SENT_PAGES = [243, 244]
SENT_SKIP = {"ANEXO 4", "PUNCHANTA RIMAYKUNA", "Tiempo:", "Pregunta por el tiempo hora",
             "(forma antigua)", "Respuesta:", "250", "252"}


def load(p):
    return [json.loads(l) for l in pathlib.Path(ROOT, p).read_text(encoding="utf-8").splitlines() if l.strip()]


def norm_sent(s: str) -> str:
    s = s.strip()
    s = s.lstrip("*")                      # marca de forma antigua
    s = re.sub(r"\)$", "", s).strip()      # artefacto OCR '¿ya vienes).'
    s = re.sub(r"[.,;:]+$", "", s).strip()  # puntuación final suelta
    s = re.sub(r"\s+", " ", s)
    return s


def strip_suffix_note(t: str) -> str:
    """Quita la anotación morfológica '( -suf=significado )' para la puntuación."""
    return re.sub(r"\s*\([^)]*\)\s*$", "", t).strip()


def extract_sentences() -> list[dict]:
    pairs = []
    for pg in SENT_PAGES:
        lines = [l.strip() for l in (ROOT / "data" / "interim" / "rk_raw" / f"page_{pg:03d}.txt")
                 .read_text(encoding="utf-8").splitlines() if l.strip()]
        i = 0
        while i < len(lines) - 1:
            a, b = lines[i], lines[i + 1]
            if a in SENT_SKIP or b in SENT_SKIP or a.isdigit() or b.isdigit():
                i += 1
                continue
            ka, sa = norm_sent(a), norm_sent(b)
            if ka and sa:
                pairs.append({"kch": ka, "es": sa})
            i += 2
    return pairs


def build_inflected_test() -> list[dict]:
    k2c = load("data/processed/clean/entries_kichwa_castellano.jsonl")
    c2k = load("data/processed/clean/entries_castellano_kichwa.jsonl")
    k2c_head = {}
    for r in k2c:
        k2c_head.setdefault(r["headword"].lower(), []).append(r)
    ma = MorphAnalyzer(vocab(k2c, c2k))
    toks = set()
    for r in k2c:
        for ex in r.get("examples", []):
            for w in re.findall(r"[a-zñ]+", ex.lower()):
                if len(w) >= 4 and not re.search(r"[áéíóú]", w):
                    toks.add(w)
    items = []
    for t in sorted(toks):
        root, _ = ma.segment(t)
        if root and root in k2c_head and root != t:
            items.append({"token": t, "root": root})
    return items


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    ht = hybrid_mod.build()
    bl = ht  # el híbrido incluye la vía diccionario; para baseline puro usamos el módulo baseline

    import baseline as bl_mod  # noqa: E402
    pairs_all = load("data/processed/pairs/pairs_translation.jsonl")
    bl = bl_mod.Baseline(pairs_all)

    # ---------------- Parte A: formas flexionadas ---------------------------
    inf = build_inflected_test()
    a_preds = []
    for it in inf:
        h = ht.translate(it["token"], "kch_es")
        b = bl.translate(it["token"], "kch_es")
        ref = ht._resolve_clean([r["gloss"] for r in ht.k2c_head[it["root"]]])
        a_preds.append({
            "src": it["token"], "tgt": ref, "root": it["root"],
            "pred_hybrid": strip_suffix_note(h["tgt"]), "method_hybrid": h["method"],
            "pred_baseline": b,
        })

    # ---------------- Parte B: oraciones alineadas --------------------------
    # Usa el dataset ampliado (fraseario ANEXO 4 + curados verificados de la
    # gramática/RK), con fallback al fraseario original.
    amp = OUT / "parteB_oraciones.jsonl"
    if amp.exists():
        sents = [json.loads(l) for l in amp.read_text(encoding="utf-8").splitlines() if l.strip()]
    else:
        sents = extract_sentences()
    b_kch = [{"src": s["kch"], "tgt": s["es"]} for s in sents]          # kch->es
    b_es = [{"src": s["es"], "tgt": s["kch"]} for s in sents]          # es->kch
    b_preds = {"kch_es": [], "es_kch": []}
    for p in b_kch:
        b_preds["kch_es"].append({"src": p["src"], "tgt": p["tgt"],
                                  "pred": ht.translate(p["src"], "kch_es")["tgt"]})
    for p in b_es:
        b_preds["es_kch"].append({"src": p["src"], "tgt": p["tgt"],
                                  "pred": ht.translate(p["src"], "es_kch")["tgt"]})

    # ---------------- Parte C: held-out headwords ---------------------------
    c_preds = {}
    for name in ["es_kch", "kch_es"]:
        test = load(f"data/eval/splits/{name}_test.jsonl")
        c_preds[name] = [{"src": p["src"], "tgt": p["tgt"],
                          "pred": ht.translate(p["src"], name)["tgt"]} for p in test]

    # ---------------- métricas ----------------------------------------------
    stats = {
        "nota": "Solo kichwa_ecuador. Ninguna parte se etiqueta como Caquiona.",
        "parte_A_formas_flexionadas": {"n": len(inf),
                                        "raices_distintas": len({it["root"] for it in inf}),
                                        "raiz_en_lexico_pct": 100.0},
        "parte_B_oraciones": {"n": len(sents),
                              "fuente": "RK ANEXO 4 (fraseario) + curados verificados de Gramática Yunga y RK"},
        "parte_C_heldout": {"es_kch": len(c_preds["es_kch"]), "kch_es": len(c_preds["kch_es"])},
    }

    def score(preds):
        sc = m.score_predictions(preds)
        exact = sum(1 for p in preds if p["pred"].lower() == p["tgt"].lower())
        return {"n": len(preds), "bleu": sc["bleu"], "chrf2": sc["chrF2"],
                "exact_match_pct": round(exact / len(preds) * 100, 2)}

    metrics = {
        "A_flexionadas_hybrid": score([{"src": p["src"], "tgt": p["tgt"], "pred": p["pred_hybrid"]} for p in a_preds]),
        "A_flexionadas_baseline": score([{"src": p["src"], "tgt": p["tgt"], "pred": p["pred_baseline"]} for p in a_preds]),
        "B_oraciones_kch_es_hybrid": score(b_preds["kch_es"]),
        "B_oraciones_es_kch_hybrid": score(b_preds["es_kch"]),
        "C_heldout_es_kch_hybrid": score(c_preds["es_kch"]),
        "C_heldout_kch_es_hybrid": score(c_preds["kch_es"]),
    }

    # cobertura léxica (tokens src cubiertos por el léxico)
    lex = ["data/processed/pairs/pairs_translation.jsonl",
           "data/processed/clean/entries_kichwa_castellano.jsonl",
           "data/processed/clean/entries_castellano_kichwa.jsonl"]
    cov = {}
    for name, preds in [("A_flexionadas", a_preds), ("B_oraciones", b_kch)]:
        cov[name] = m.coverage(preds, [pathlib.Path(ROOT, l) for l in lex])
    for name in ["es_kch", "kch_es"]:
        cov[f"C_heldout_{name}"] = m.coverage(c_preds[name], [pathlib.Path(ROOT, l) for l in lex])

    # ---------------- 50 ejemplos de revisión ------------------------------
    lines = []
    lines.append("=" * 60)
    lines.append("EJEMPLOS PARA REVISIÓN HUMANA (Experiment 1) - kichwa_ecuador")
    lines.append("=" * 60)
    lines.append("\n[PARTE A] formas flexionadas -> glosa de raíz (híbrido):")
    for p in a_preds[:25]:
        lines.append(f"  {p['src']:28} -> {p['pred_hybrid'][:45]:45} | ref: {p['tgt'][:45]}")
    lines.append("\n[PARTE B] oraciones alineadas kch->es (híbrido):")
    for p in b_preds["kch_es"][:15]:
        lines.append(f"  {p['src'][:40]:40} -> {p['pred'][:45]:45} | ref: {p['tgt'][:45]}")
    lines.append("\n[PARTE C] held-out headwords es->kch (híbrido):")
    for p in c_preds["es_kch"][:10]:
        lines.append(f"  {p['src'][:30]:30} -> {p['pred'][:40]:40} | ref: {p['tgt'][:40]}")

    (OUT / "statistics.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "coverage.json").write_text(json.dumps(cov, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "parteA_flexionadas.jsonl").write_text(
        "\n".join(json.dumps(p, ensure_ascii=False) for p in a_preds), encoding="utf-8")
    (OUT / "parteB_oraciones.jsonl").write_text(
        "\n".join(json.dumps(p, ensure_ascii=False) for p in sents), encoding="utf-8")
    (OUT / "ejemplos_revision.txt").write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps({"statistics": stats, "metrics": metrics, "coverage": cov}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
