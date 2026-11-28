# Plantillas para Cap. 6 y Cap. 7 (con datos reales y placeholders)

> **Regla:** las cifras marcadas [GENERADO] salen de `metricas_traduccion.csv`,
> `metricas_traduccion_rk.csv`, `metricas_desempeno.csv` y `metricas_desempeno_rk.csv`.
> Los placeholders `[X]`/`[Y]` debes sustituirlos solo con una corrida real.

## 6.3.4 — Resultados técnicos (tabla lista para pegar)

**Conjunto A — Corpus de referencia Caquiona (cobertura del corpus, no generalización)**
Muestra: 40 pares × 2 direcciones = **80 consultas** (semilla 42).

| Capa | n consultas | Aciertos | % | Latencia media motor | Latencia media HTTP |
|---|---:|---:|---:|---:|---:|
| Regla determinista (corpus/reglas) | 80 | 80 | **100.0 %** | 0.01 ms | 52.77 ms |
| TF-IDF coseno | 0 | 0 | — | — | — |
| Sin match / bajo umbral | 0 | 0 | — | — | — |
| **Total** | **80** | **80** | **100.0 %** | **0.01 ms** | **52.77 ms** |

> Lectura correcta: mide la **cobertura del corpus** (el motor tiene el corpus cargado), **no**
> la generalización a frases nuevas. Debe declararse así en la tesis.

**Conjunto B — Split de test del repo (referencia kichwa_ecuador, con ruido OCR)**
Muestra: 40 pares × 2 direcciones = **80 consultas** (semilla 42), tomadas de
`data/eval/splits/kch_es_test.jsonl`.

| Capa | n consultas | Aciertos | % | Latencia media motor | Latencia media HTTP |
|---|---:|---:|---:|---:|---:|
| Regla determinista (corpus/reglas) | 71 | 17 | **23.9 %** | 90.03 ms | 151.47 ms |
| TF-IDF coseno | 0 | 0 | — | — | — |
| Sin match / bajo umbral | 9 | 0 | **0.0 %** | 747.28 ms | 799.28 ms |
| **Total** | **80** | **17** | **21.2 %** | **163.97 ms** | **224.35 ms** |

> Este conjunto refleja mejor el comportamiento fuera del corpus Caquiona (morfología/RAG e
> inferencia). La latencia alta corresponde a las capas de recuperación/inferencia.

## 6.3.4 — Tabla de calidad de traducción

| Métrica | Valor | Fuente |
|---|---|---|
| Exact match — Caquiona kch→es | **100.0 %** (40/40) | `metricas_traduccion.csv` [GENERADO] |
| Exact match — Caquiona es→kch | **100.0 %** (40/40) | `metricas_traduccion.csv` [GENERADO] |
| chrF — Caquiona (ambas direcciones) | **100.0** | `metricas_traduccion.csv` [GENERADO] |
| BLEU — Caquiona (ambas direcciones) | **100.0** | `metricas_traduccion.csv` [GENERADO] |
| Exact match — RK kch→es | **12.5 %** (5/40) | `metricas_traduccion_rk.csv` [GENERADO] |
| Exact match — RK es→kch | **30.0 %** (12/40) | `metricas_traduccion_rk.csv` [GENERADO] |
| chrF — RK kch→es | **27.4** | `metricas_traduccion_rk.csv` [GENERADO] |
| BLEU — RK kch→es | **15.2** | `metricas_traduccion_rk.csv` [GENERADO] |
| chrF — RK es→kch | **48.5** | `metricas_traduccion_rk.csv` [GENERADO] |
| BLEU — RK es→kch | **31.7** | `metricas_traduccion_rk.csv` [GENERADO] |
| Latencia motor (mediana/p95) — Caquiona | **0.00 / 0.10 ms** | `metricas_desempeno.csv` [GENERADO] |
| Latencia motor (mediana/p95) — RK | **0.10 / 1065.10 ms** | `metricas_desempeno_rk.csv` [GENERADO] |
| Precisión@1 / Recall@1 — RK (RAG) | **0.825 / 0.825** | `metricas_desempeno_rk.csv` [GENERADO] |
| Precisión@3 / Recall@3 — RK (RAG) | **0.317 / 0.950** | `metricas_desempeno_rk.csv` [GENERADO] |
| Precisión@5 / Recall@5 — RK (RAG) | **0.193 / 0.963** | `metricas_desempeno_rk.csv` [GENERADO] |

> **Advertencia de lectura:** Precisión@k/Recall@k se calculan sobre los hits del recuperador
> `/evidence` (1 referencia por consulta). No equivalen al acierto del pipeline completo, porque
> la capa Caquiona resuelve antes de llegar al RAG.

## Barrido de umbral del recuperador (0.20–0.50)

Split RK (donde el RAG sí participa). Umbral de producción = **0.32**
(`src/translate/fidelity.py:119`, `:375`; `src/translate/contextual.py:654`).

| Umbral | Cobertura | Acierto global (proxy) |
|---:|---:|---:|
| 0.20 | 100.0 % | 82.5 % |
| 0.25 | 100.0 % | 82.5 % |
| 0.30 | 98.8 % | 81.2 % |
| **0.32 (prod.)** | **≈97–99 % (interpolado)** | **≈81 % (interpolado)** |
| 0.35 | 96.2 % | 81.2 % |
| 0.40 | 88.8 % | 75.0 % |
| 0.45 | 81.2 % | 71.2 % |
| 0.50 | 75.0 % | 65.0 % |

> El umbral 0.32 se ubica en la zona de alta cobertura (~97–99 %) con acierto de recuperación
> cercano al máximo (~81 %). **No se modificó el umbral de producción.**

## 7.1 — Párrafo-plantilla para Conclusiones

> «La evaluación técnica se realizó sobre **[N] consultas** con referencia. En el corpus de
> referencia Caquiona el motor alcanzó **[X] %** de coincidencia exacta (cobertura del corpus),
> mientras que en el conjunto de test de referencia kichwa_ecuador el acierto exacto fue de
> **[X2] %** (chrF **[C]**). La latencia mediana del motor fue de **[Y] ms** (p95 **[Y95] ms**),
> y la latencia HTTP observada fue de **[YH] ms** (p95 **[YH95] ms). Estos resultados deben
> interpretarse como **[cobertura / desempeño]**, no como generalización a habla espontánea,
> dada la ausencia de un conjunto externo *held-out* de Caquiona.»

## 7.2 — Párrafo-plantilla para Limitaciones

> «No se dispone de un conjunto de evaluación externo *held-out* de la variedad Caquiona; los
> conjuntos usados son el corpus de referencia (406 glosas) y splits de referencia kichwa_ecuador.
> Por ello, las métricas miden cobertura y comportamiento del motor, no generalización. Además, el
> sistema no es offline de extremo a extremo (ver `offline_diagnostico.md`).»

## 6.4/6.5 — Placeholders de UI (mockups)

| Interfaz | Mockup | Estado |
|---|---|---|
| Estudiante | `[INSERTAR CAPTURA]` | [REQUIERE AUTOR] |
| Profesor | `[INSERTAR CAPTURA]` | [REQUIERE AUTOR] |
| Traductor | `[INSERTAR CAPTURA]` | [REQUIERE AUTOR] |
| Diccionario | `[INSERTAR CAPTURA]` | [REQUIERE AUTOR] |
