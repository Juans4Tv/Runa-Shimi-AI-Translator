# Reporte Fase 10 — Prototipo híbrido (diccionario + morfología + RAG)

Fecha: 2026-08-21 · Corpus: kichwa_ecuador (referencia) · GPU: RTX 5050 (CUDA)
No es un "traductor Yanakona definitivo": todo resultado tiene
`compatible_caquiona="unknown"` salvo overlay Caquiona validado.

## Componentes
| Módulo | Ruta | Rol |
|---|---|---|
| Morfología | `src/analyzer/morphology.py` | Sufijos kichwa (evidencia Yunga/RK) + segmentador/lematizador |
| RAG | `src/rag/retriever.py` | Índice TF-IDF char-ngram (4879 docs) + similitud en GPU |
| Traductor | `src/translate/hybrid.py` | Diccionario + morfología + RAG + overlay Caquiona |

## Evaluación sobre el MISMO test de Fase 7

| Dirección | n | Exact match | BLEU | chrF2 | Baseline (exact/BLEU/chrF) |
|---|---|---|---|---|---|
| es→kch | 320 | **85.0%** | 85.52 | 89.63 | 85.0% / 85.52 / 89.63 |
| kch→es | 307 | **80.5%** | 80.49 | 86.67 | 80.5% / 80.49 / 86.67 |

El test de Fase 7 es de **headwords** (los que el diccionario ya cubre): por eso el
híbrido iguala al baseline. La ventaja real está fuera de ese test.

## Diagnóstico de morfología (palabras flexionadas reales del corpus)
- Muestra: 2000 palabras flexionadas (≥5 letras) de ejemplos RK + gramática.
- **Raíz conocida: 81.75%** (el baseline resuelve 0% de formas flexionadas).
- Ejemplos: `wasiman→wasi (-man=hacia)`, `mikuchishkakuna→comer/alimento (-chi -shka -kuna)`,
  `pukllanchik→jugar (-nchik)`, `wawakunaka→wawa (-kuna -ka)`, `muyukunata→muyu (-kuna -ta)`.

## RAG (evidencia)
- Índice: 4879 docs (2030 k2c + 2755 c2k + 52 reglas morfológicas + 42 págs gramática).
- Recuperación por similitud coseno en **GPU**; verificado con test (device=cuda).
- Ej.: "caminar"→purina, "chaki"→pie, "¿cómo saludar?"→napaykuna.

## Arquitectura para datos Caquiona futuros
- `data/caquiona/glosses.jsonl` (vacío hoy) + esquema en `docs/esquema_datos_caquiona.md`.
- El traductor carga los pares Caquiona si existen y les da **prioridad**
  (`method="caquiona_overlay"`, `compatible_caquiona="validado"`). Verificado por test.

## Reglas cumplidas
- Solo kichwa_ecuador como referencia; Caquiona separado y reservado.
- Sin datos sintéticos; sin afirmar que material ecuatoriano/Inga es Yanakona.
- Sin fine-tuning.

## Pruebas
`src/tests/test_pipeline.py` → **14 passed** (incluye: morfología real, híbrido≥baseline,
retriever en GPU, overlay Caquiona con prioridad).

## Limitaciones
- Morfología heurística: algunos tallos ambiguos (`shamuy`→`sha`, `achikya` no resuelto);
  el inventario de sufijos es parcial (evidencia del corpus, no exhaustivo).
- No hay ordenamiento sintáctico ni generación; es traducción léxica + morfológica.
- La calidad "objetivo Caquiona" no puede medirse aún (sin corpus Caquiona).
