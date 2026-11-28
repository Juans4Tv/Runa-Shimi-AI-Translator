# Informe de evidencia técnica

> **Fecha:** 2026-11-17
> **Fuente de datos:** código del repositorio, corpus `data/caquiona/glosses.jsonl` (406 registros),
> splits de `data/eval/splits/`, y ejecuciones contra el endpoint real
> `http://45.231.184.246:3000/traductor` (proxy del backend Node al motor FastAPI).
> **Regla:** ningún número fue inventado. Cada dato lleva su marca [EXISTENTE], [GENERADO] o
> [NO VERIFICABLE].

## Limitaciones de la evidencia (leer antes de las tablas)

1. **No existe un conjunto externo *held-out* de Caquiona.** El corpus (406) está cargado en el
   motor; por tanto, la evaluación sobre él mide **cobertura del corpus**, no generalización.
2. El split `data/eval/splits/kch_es_test.jsonl` (referencia kichwa_ecuador, con ruido OCR) se usa
   como **prueba complementaria**; se declara su origen.
3. Las métricas **Precisión@k/Recall@k** se calculan sobre los hits de `/evidence` (recuperador),
   no sobre el pipeline completo.
4. El **barrido de umbral** es un proxy a nivel del recuperador; el umbral de producción (0.32)
   está codificado en `src/translate/fidelity.py:119,375` y `src/translate/contextual.py:654` y
   **no se modificó**.
5. La latencia «motor» es la reportada por la API (`latency_ms`); la «HTTP» incluye red y proxy.

---

## Observación 1 — Diagnóstico offline (RNF 02)

- **Estado:** EXISTENTE (inspección) → veredicto **PARCIAL**.
- **Evidencia:**
  - `SmartFC-Estudiantes/src/config.js:1` → `DEFAULT_BASE_URL = 'http://45.231.184.246:3000'`.
  - `SmartFC-Estudiantes/src/components/Translator/data.js:1` → `API_URL = "/traductor"`.
  - `SmartFC-Estudiantes/src/components/Translator/Translator.jsx:112` → `fetch(`${API_URL}/translate`)`.
  - `SMARTFC-Frontend-profesor/src/app/services/api-config.ts:1` → `DEFAULT_API_URL` (misma IP).
  - `SMARTFC-Frontend-profesor/src/app/services/auth-admin.service.ts:81` → `httpClient.get(...)`.
  - Motor sin llamadas externas: `grep -rnE "requests\.|urllib\.request|httpx|aiohttp|socket\." TranslateOpen/src --include=*.py` → **sin resultados**.
- **Entregable:** `evidencia/offline_diagnostico.md`.
- **Acción pendiente del autor:** decidir interpretación del RNF 02 (motor sin nube vs app sin red)
  y corregir las afirmaciones de «offline total» en Cap. 6.3.4, 6.4, 6.5, 7.1 y 7.2.
- **¿Requiere ejecutar código?** No (inspección/búsqueda). Ya ejecutado.

## Observación 2 — Conjunto de prueba y métricas de traducción

- **Estado:** EXISTENTE (pares/splits en el repo) + **GENERADO** (corrida real).
- **Evidencia:**
  - Corpus de referencia: `data/caquiona/glosses.jsonl` → **406 registros** [EXISTENTE].
  - Splits existentes: `data/eval/splits/kch_es_test.jsonl` (**307**), `es_kch_test.jsonl` (**320**);
    `_splits.json` reporta `overlap_src_test_vs_rest = 0` [EXISTENTE].
  - Muestra determinista: **40 pares × 2 direcciones = 80 consultas**, semilla **42**.
  - Resultado **Caquiona**: exact **80/80 = 100.0 %**, chrF **100.0**, BLEU **100.0**
    (cobertura del corpus; capa 100 % `regla_determinista`) [GENERADO].
  - Resultado **split RK** (complementario): exact global **17/80 = 21.2 %**;
    kch→es exact **12.5 %**, chrF **27.4**, BLEU **15.2**;
    es→kch exact **30.0 %**, chrF **48.5**, BLEU **31.7** [GENERADO].
  - **Tasa de error** (1 − exact): Caquiona **0.0 %**; split RK **78.8 %** [GENERADO].
- **Entregables:** `evidencia/metricas_traduccion.csv`, `evidencia/metricas_traduccion_rk.csv`,
  `scripts/eval_traduccion.py`, `scripts/common_eval.py`.
- **Acción pendiente del autor:** declarar en la tesis que el 100 % es **cobertura del corpus**, no
  generalización; usar el split RK (o un set externo) para la afirmación de calidad.
- **¿Requiere ejecutar código?** Sí (ya ejecutado).
- **Comando reproducible:**
  ```
  TRANSLATOR_URL=http://45.231.184.246:3000/traductor \
    python3 scripts/eval_traduccion.py --n 40 --seed 42
  ```

## Observación 3 — Métricas de desempeño del motor

- **Estado:** GENERADO.
- **Evidencia:**
  - **Caquiona** (80 consultas): latencia motor media **0.01 ms**, mediana **0.00 ms**, p95 **0.10 ms**;
    HTTP media **52.77 ms**, mediana **44.92 ms**, p95 **69.30 ms**. Capa: `regla_determinista`
    80/80 (100 %).
  - **Split RK** (80 consultas): latencia motor media **163.97 ms**, mediana **0.10 ms**, p95
    **1065.10 ms**, máx **2139.40 ms**; HTTP media **224.35 ms**, mediana **45.60 ms**, p95
    **1112.48 ms**. Capas: `regla_determinista` n=71 (23.9 % acierto, lat. media 90.03 ms) y
    `sin_match_o_bajo_umbral` n=9 (0 %, lat. media 747.28 ms).
  - Recuperador (RK): P@1/R@1 = **0.825/0.825**; P@3/R@3 = **0.317/0.950**; P@5/R@5 = **0.193/0.963**.
  - Barrido de umbral (RK): 0.20 → 100 %/82.5 %; 0.30 → 98.8 %/81.2 %; 0.35 → 96.2 %/81.2 %;
    0.40 → 88.8 %/75.0 %; 0.50 → 75.0 %/65.0 % (cobertura/acierto proxy).
  - Umbral de producción **0.32** [EXISTENTE]: `src/translate/fidelity.py:119`, `:375`;
    `src/translate/contextual.py:654`.
- **Entregables:** `evidencia/metricas_desempeno.csv`, `evidencia/metricas_desempeno_rk.csv`,
  `scripts/eval_desempeno.py`.
- **Acción pendiente del autor:** reportar la latencia **motor vs HTTP** por separado y aclarar que
  @k es del recuperador.
- **¿Requiere ejecutar código?** Sí (ya ejecutado).
- **Comando reproducible:**
  ```
  TRANSLATOR_URL=http://45.231.184.246:3000/traductor \
    python3 scripts/eval_desempeno.py --n 40 --seed 42
  ```

## Observación 4 — Evidencia de descarte de modelos (NLLB-600M, mT5+RAG, LoRA)

- **Estado:** EXISTENTE.
- **Evidencia:**
  - `docs/decision_exp6_nogo.md` (tabla de decisión: Exp3, Exp4, Exp6, Exp5A).
  - `data/eval/exp3/results.json` → NLLB-600M zero-shot: chrF kch→es **22.95**, es→kch **38.99**,
    exact **0 %**, VRAM máx **3531.7 MB**, latencia **267.9 ms**.
  - `data/eval/exp4/results.json` → mT5-small+RAG: chrF kch→es **15.93** vs híbrido **31.66**;
    es→kch **10.94** vs **23.82**.
  - `data/eval/exp6/results.json` → LoRA NLLB (r16/a32, fp16, lr 1e-4, 5 epochs, train 1214,
    val 40, test 40): kch→es **20.2** < híbrido **31.78**; es→kch **35.92** < zero-shot **39.5**.
  - `PLAN_MAESTRO.md` (Exp7) → sintéticos: kch→es **19.1** < híbrido **31.7**.
- **Entregable:** `evidencia/descarte_modelos.md`.
- **Acción pendiente del autor:** citar la tabla; si el documento afirma «se entrenó un modelo»,
  corregirlo (no hay modelo neuronal en producción).
- **¿Requiere ejecutar código?** No (evidencia ya registrada en el repo).

## Observación 5 — Historias de Usuario XP (desde RF/CU)

- **Estado:** **NO VERIFICABLE** el catálogo oficial + propuesta derivada de funcionalidades reales.
- **Evidencia:** búsqueda de `RF 01–05`, `RNF 01–04`, `CU 01–07` en el repositorio → **sin
  coincidencias** (no hay documento de requisitos en el árbol). Se derivaron 16 historias XP de
  endpoints/archivos implementados (p. ej. `authE_routes.js`, `activities_routes.js`,
  `src/app/main.py:189/221/252/301`).
- **Entregable:** `evidencia/historias_usuario.md`.
- **Acción pendiente del autor:** reemplazar los IDs `[REQUIERE AUTOR]` por los RF/RNF/CU oficiales
  y validar los criterios con el documento de requisitos.
- **¿Requiere ejecutar código?** No.

## Observación 6 — Plantillas para Cap. 6 y Cap. 7

- **Estado:** GENERADO (tablas con datos reales) + `[REQUIERE AUTOR]` en placeholders.
- **Evidencia:** tablas construidas a partir de `metricas_traduccion*.csv` y
  `metricas_desempeno*.csv`; placeholders `[X]`, `[Y]`, `[X2]`, `[Y95]` para la redacción.
- **Entregable:** `evidencia/plantillas_cap6_cap7.md`.
- **Acción pendiente del autor:** completar placeholders con la corrida que decida citar y
  sustituir las capturas de UI.
- **¿Requiere ejecutar código?** No (usa los CSV ya generados).

---

## Tabla resumen

| Observación | Estado | Entregable | Acción autor | ¿Ejecutar? |
|---|---|---|---|---|
| 1. Offline (RNF 02) | EXISTENTE (PARCIAL) | `offline_diagnostico.md` | Decidir interpretación y corregir afirmaciones | No |
| 2. Métricas de traducción | EXISTENTE + GENERADO | `metricas_traduccion.csv`, `metricas_traduccion_rk.csv`, `scripts/eval_traduccion.py` | Declarar «cobertura» vs «generalización» | Sí (hecho) |
| 3. Desempeño | GENERADO | `metricas_desempeno.csv`, `metricas_desempeno_rk.csv`, `scripts/eval_desempeno.py` | Separar latencia motor/HTTP; aclarar @k | Sí (hecho) |
| 4. Descarte de modelos | EXISTENTE | `descarte_modelos.md` | Citar; corregir «modelo entrenado» | No |
| 5. Historias XP | NO VERIFICABLE (catálogo) | `historias_usuario.md` | Mapear IDs oficiales RF/RNF/CU | No |
| 6. Plantillas Cap. 6/7 | GENERADO | `plantillas_cap6_cap7.md` | Completar `[X]`/`[Y]` y capturas | No |

## Archivos producidos

```
evidencia/
├── informe.md
├── offline_diagnostico.md
├── descarte_modelos.md
├── historias_usuario.md
├── plantillas_cap6_cap7.md
├── metricas_traduccion.csv
├── metricas_traduccion_rk.csv
├── metricas_desempeno.csv
├── metricas_desempeno_rk.csv
└── tabla_resumen.md
scripts/
├── common_eval.py
├── eval_traduccion.py
├── eval_desempeno.py
└── diagnostico_offline.sh
```
