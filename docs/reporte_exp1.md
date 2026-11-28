# Reporte Experimento 1 — Evaluación honesta de referencia (kichwa_ecuador)

Fecha: 2026-08-21 · Solo kichwa_ecuador (nunca etiquetado como Caquiona/Yanakona).
Sin fine-tuning, sin NLLB, sin datos sintéticos, sin investigación externa.

## Dataset construido (data/eval/exp1/)

| Parte | n | Fuente / construcción | Tipo |
|---|---|---|---|
| A. Formas flexionadas | **3363** (942 raíces) | Tokens reales de ejemplos kichwa de RK; raíz = headword del diccionario; referencia = glosa de la raíz | kch→es |
| B. Oraciones alineadas | **47** | ANEXO 4 RK "PUNCHANTA RIMAYKUNA" (págs 243–244): fraseario **realmente bilingüe** de los documentos | kch→es y es→kch |
| C. Held-out headwords | 320 / 307 | Splits de Fase 7 (sin solape train/val/test por headword) | es→kch / kch→es |

**Contaminación**: C usa los splits de Fase 7 (sin solape). A y B son conjuntos de
evaluación independientes (no usados para entrenar nada). Las páginas del ANEXO 4
no están en el índice RAG ni en las entradas del diccionario → B es genuinamente nuevo.

## Métricas (baseline determinista vs híbrido)

| Parte / sistema | n | BLEU | chrF2 | Exact |
|---|---|---|---|---|
| A flexionadas — **híbrido** | 3363 | **75.31** | **88.81** | **70.86%** |
| A flexionadas — baseline | 3363 | 0.0 | 14.97 | 0.0% |
| B oraciones kch→es — híbrido | 47 | 7.20 | 35.15 | 0.0% |
| B oraciones es→kch — híbrido | 47 | 4.52 | 21.30 | 0.0% |
| C held-out es→kch — híbrido | 320 | 85.52 | 89.63 | 85.0% |
| C held-out kch→es — híbrido | 307 | 80.49 | 86.67 | 80.46% |

## Cobertura léxica (src tokens cubiertos por el léxico)
- A: 0% de tokens (por diseño: son formas flexionadas; **la raíz está en el léxico 100%**).
- B oraciones: 27.7% (solo una fracción del vocabulario de frases está en el diccionario).
- C held-out: 68.4% (es→kch) y 69.4% (kch→es).

## Interpretación (lo que esto demuestra honestamente)
1. **La morfología aporta valor real medible**: el baseline obtiene **0%** en formas
   flexionadas; el híbrido traduce **70.9% exacto** a la glosa correcta. Esto confirma
   que la mejora no era solo "más entradas", sino generalización morfológica.
2. **Las oraciones abiertas están lejos de resolverse**: 0% exacto y chrF ~21–35.
   El sistema es léxico-morfológico, sin sintaxis ni generación. Esta es la **brecha
   real** que un cabezal generativo (Experimento 4) tendría que atacar — medible ahora.
3. **Held-out reproduce Fase 8/10** (85.5/89.6 y 80.5/86.7): validación de consistencia.

## Limitaciones documentadas
- La **Parte B es pequeña (47 oraciones)**: es todo el material realmente alineado
  disponible en los documentos procesados. No se fabricaron frases.
- Algunas glosas de la Parte A contienen definiciones kichwa embebidas (ruido heredado
  de la fuente); afecta por igual a referencia y predicción (métricas consistentes).
- El fraseario es informal/coloquial (yanki-vida cotidiana); no cubre dominio técnico.
- Coverage de A debe leerse por raíz (100% por construcción), no por token.

## Artefactos generados
- `data/eval/exp1/statistics.json`, `metrics.json`, `coverage.json`
- `data/eval/exp1/parteA_flexionadas.jsonl` (3363), `parteB_oraciones.jsonl` (47)
- `data/eval/exp1/ejemplos_revision.txt` (50 ejemplos: 25A + 15B + 10C)

## Pruebas
`src/tests/test_exp1.py` → **7 passed** (grounding, pares reales, híbrido>baseline en
flexionadas, limitación honesta de oraciones, reproducción de held-out, ausencia de
etiquetas Caquiona, 50 ejemplos).

## Siguiente (decisión pendiente del responsable)
No se continúa automáticamente a los experimentos 3–6. Se detiene aquí.
