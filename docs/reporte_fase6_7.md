# Reporte Fase 6-7: pares y evaluación (corpus de referencia RK)

Fecha: 2026-08-21 · Semilla: 42 · Variedad objetivo: Yanakona de Caquiona (aún sin corpus)

## Fase 6 — Pares generados (solo kichwa_ecuador)

| Set | Total | Unique src (es) | Unique src (kch) |
|---|---|---|---|
| translation es→kch | 3261 | 2714 | — |
| translation kch→es (inverso) | 3261 | — | — |
| gloss kch→es (definicional) | 1965 | — | 1870 |

Reglas aplicadas:
- **translation**: pares realmente alineados del diccionario Castellano→Kichwa (RK, págs 161–209). Se emiten en ambas direcciones.
- **gloss**: Kichwa→Castellano **definicional** (headword→glosa), NO traducción de oración. Los ejemplos kichwa NO tienen traducción en la fuente → no se generaron pares a partir de ellos.
- **Limpieza**: se eliminaron oraciones kichwa residuales incrustadas en glosas (69 detectadas en validación manual, 0 residuales tras el detector).
- Toda par con `provenance=kichwa_ecuador`, `source=RK`, `variant=[]`, `section`, `page`, `pos`.

## Fase 7 — Splits (sin solape por cabecera fuente)

| Set | Train | Val | Test | Overlap |
|---|---|---|---|---|
| es_kch | 2609 | 332 | 320 | 0 |
| kch_es | 2609 | 332 | 320 | 0 |
| gloss_kch_es | 1567 | 197 | 201 | 0 |

## Métricas (harness `src/eval/metrics.py`)

| Métrica | Herramienta | Estado |
|---|---|---|
| BLEU | sacrebleu 2.4.0 | ✅ (self-check: 100 con pred=ref) |
| chrF2 | sacrebleu 2.4.0 | ✅ |
| coverage | propia | ✅ |

Cobertura léxica sobre splits de test (lexicon = diccionario RK limpio):

| Split | Tokens src | Cobertura src | Tokens tgt | Cobertura tgt |
|---|---|---|---|---|
| es_kch_test | 418 | **68.4%** | 631 | 71.0% |
| gloss_kch_es_test | 208 | **97.1%** | 641 | 44.3% |

Interpretación:
- El 97% de los headwords kichwa del test están en el diccionario (esperado: test = headwords del diccionario).
- La cobertura de tokens españoles (68%) refleja que la fuente es multi-palabra y el lexicon es de cabeceras.
- La cobertura de glosas españolas (44%) es baja porque las glosas son definiciones libres, no traducciones.

## Pruebas automatizadas (`src/tests/test_pipeline.py`)
`5 passed` — verifica procedencia, no-kichwa-en-glosas, no-solape de splits y tamaños.

## Decisiones
1. ALKI (OCR ruidoso) se mantiene como texto de referencia, no como pares (ver `docs/decision_alki_ocr.md`).
2. Los splits se generan por cabecera fuente para garantizar eval sin solape léxico.
3. Glosas y traducciones se mantienen en archivos separados (`pairs_translation.jsonl` vs `pairs_gloss.jsonl`) para no confundir tipos.
