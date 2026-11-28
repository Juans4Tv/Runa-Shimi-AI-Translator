# Traductor Runa Shimi / Yanakona de Caquiona

Sistema de traducción **español ↔ Runa Shimi** (kichwa/quechua norteño, Quechua II-B) de
**Caquiona**, Almaguer, Cauca, Colombia.

El motor es **híbrido simbólico**: diccionarios, morfología, reglas lingüísticas y
recuperación por similitud (RAG), con **traza de evidencia por token**. No hay un modelo
neuronal en producción: cada salida indica de dónde salió y con qué confianza.

> Los 3 PDFs de la raíz son corpus de **referencia/transferencia** (kichwa ecuatoriano),
> **no** ground truth de Caquiona. El conocimiento de Caquiona vive en
> `data/caquiona/glosses.jsonl`.

## Estado actual

- **406 glosas reales de Caquiona** (`data/caquiona/glosses.jsonl`: 397 de certeza alta,
  9 media), cada una con PDF/página de origen, validador y consentimiento registrados.
- Dirección principal `kch_es`; la inversa `es_kch` se construye en memoria a partir del
  mismo corpus, más pares y reglas de referencia.
- Arquitectura base: híbrido simbólico (diccionario + morfología + RAG). El motor de
  producción no se modifica.
- Diccionario del usuario en MongoDB (`fcunicauca.dictionary`), editable desde el panel
  del profesor, con caché e invalidación automática tras import/delete.
- Experimentos neuronales (NLLB zero-shot, mT5+RAG, LoRA) cerrados como **NO-GO**
  (`docs/decision_exp6_nogo.md`, `evidencia/descarte_modelos.md`).
- Interfaz web React/Vite en `frontend/` y API FastAPI en `src/app/main.py`.

## Inicio rápido

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
python -m src.rag.retriever                 # reconstruye data/processed/rag/index.pkl
```

> El índice RAG y el adaptador del experimento 6 están alojados con **Git LFS**. Si
> clonaste sin `git-lfs`, verás archivos puntero de unos bytes: instala Git LFS y ejecuta
> `git lfs pull`, o regenera el índice con el comando anterior.

Traducir por CLI:

```bash
python -m src.app.cli "Kan kamuta killkanki" kch_es --json
python -m src.app.cli "lunes" es_kch --json
```

Levantar la API y el frontend:

```bash
python -m uvicorn src.app.main:app --host 0.0.0.0 --port 8000
cd frontend && npm install && npm run dev
```

Pruebas:

```bash
python -m pytest src/tests/ -q
```

## Documentos de referencia

| Documento | Páginas | Capa de texto | Rol |
|---|---|---|---|
| `RK_diccionario_kichwa_castellano.pdf` | 262 | Sí | Referencia/transferencia |
| `diccionario-castellano-kichwa-alki.pdf` | 103 | No (OCR) | Referencia/transferencia |
| `Gramatica-kichwa-Raul-Yunga.pdf` | 180 | No (OCR) | Referencia |

## Cómo funciona el traductor por dentro

### 1. Puntos de entrada y motor real

Hay tres formas de usarlo: la **CLI** (`src/app/cli.py`), la **API FastAPI**
(`src/app/main.py`) y la llamada directa desde Python. Las tres instancian el mismo
objeto: `ContextualTranslator`.

La jerarquía de clases es:

```
HybridTranslator          (índices, normalización, morfología, RAG)
        ↑ hereda
FidelityEngine            (resolución conservadora + traza por token)
        ↑ hereda
ContextualTranslator      (motor de producción: Caquiona, usuario, reglas, composición)
```

`hybrid.py` es el prototipo de referencia y `fidelity.py` el motor "nunca inventa";
ambos siguen vivos como base y como fuente de pruebas/evaluación, pero quien traduce es
`ContextualTranslator` (`contextual.py:94`, `main.py:40,77`, `cli.py:19,29`).

### 2. Flujo de una traducción

```
texto
  │
  ├─ 1. norm(): minúsculas, espacios colapsados, sin . , ; :
  │
  ├─ 2. CAPA CAQUIONA (prioridad absoluta)
  │      frase/oración literal → palabra literal → reglas generativas
  │      (casos, interrogativas, negación, enclíticos, numerales, conjugación)
  │      → si hay respuesta, se devuelve aquí con provenance=caquiona
  │
  ├─ 3. overlay de glosses.jsonl (equivalencia validada, confianza 1.0)
  │
  ├─ 4. diccionario del usuario (MongoDB;phrase/palabra completa, confianza 1.0)
  │
  ├─ 5. equivalencia canónica ida↔vuelta (1.0; 0.6 si es ambigua)
  │
  ├─ 6. expresión documentada multi-palabra (1.0)
  │
  ├─ 7. resolución por token
  │      Caquiona → usuario → canónico → morfología/diccionario → RAG → inferencia
  │
  ├─ 8. composición: adjetivo+sustantivo, orden SOV (es→kch), persona/tiempo del verbo
  │
  └─ 9. _finalize(): confianza, evidencia, procedencia y traza por token
```

La rama Caquiona se corta en cuanto hay evidencia: nunca se sustituye una glosa real de
Caquiona por una regla del kichwa ecuatoriano (`contextual.py:754-759`, `829-839`).

### 3. Prioridad de fuentes y confianza

**Runa Shimi → español (kch_es)**

| Orden | Fuente | Confianza |
|---|---|---|
| 1 | Corpus Caquiona: frase/oración/palabra | 0.85 (certeza alta) / 0.6 (media) |
| 2 | Reglas Caquiona (casos, preguntas, negación, enclíticos, numerales, conjugación) | 0.55–0.85 según si el sufijo/tallo está atestado |
| 3 | Overlay `glosses.jsonl` | 1.0 |
| 4 | Diccionario del usuario | 1.0 |
| 5 | Tabla canónica /expresión documentada | 1.0 (0.6 si ambigua) |
| 6 | Por token: Caquiona → usuario → canónico → morfología verbal → diccionario (head 1.0, raíz 0.8) → RAG (0.6, solo con `score > 0.32` y solapamiento) → rescate RAG (0.4) → inferencia sin evidencia (0.25; token sin evidencia 0.2) |

**Español → Runa Shimi (es_kch)**

Mismo orden, con estas particularidades: el corpus Caquiona se consulta invertido en
memoria; los pares `es2kch` dan 1.0 (0.6 si ambiguos), `c2k_head` da 0.95 (0.6 si
ambiguo) y después se aplican las reglas de orden SOV y la concordancia de persona del
verbo (`contextual.py:829-912`).

**Importante:** `confidence` mide *cuánta evidencia resolvió el token*, **no** aciertos
semánticos. Un 0.9 puede seguir siendo una traducción incorrecta
(`docs/reporte_fase13.md`).

### 4. Qué hace cada módulo

| Módulo | Función |
|---|---|
| `src/translate/canonical.py` | Construye tablas canónicas es↔kch que “hacen el viaje de vuelta”; reduce la confianza en entradas ambiguas. |
| `src/translate/hybrid.py` | Índices (`k2c_head`, `k2c_stem`, `c2k_head`, pares), normalización, limpieza de glosas y `MorphAnalyzer`. Prototipo/base. |
| `src/translate/fidelity.py` | `TokenTrace`, resolución conservadora, RAG como evidencia, composiciones documentadas del RK/Yunga. “Nunca inventa”. |
| `src/translate/contextual.py` | Orquestador: capa Caquiona, reglas, diccionario del usuario, construcciones, conjugación, SOV y salida trazada. |
| `src/caquiona/knowledge.py` | Carga `glosses.jsonl`, construye índices directo/inverso, tokens atestiguados y reglas extraídas de `notes`. |
| `src/caquiona/rules.py` | Reglas deterministas con evidencia de página; solo disparan con tallo atestado o patrón documentado. |
| `src/caquiona/{schema,ingest,pipeline}.py` | Validación, ingesta sin duplicados y curvas 10/25/50/100 sin contaminación. |
| `src/analyzer/morphology.py` | 54 sufijos del kichwa ecuatoriano (Yunga p.28-33, RK p.23) con segmentación recursiva. **No** se asumen como Caquiona. |
| `src/rag/retriever.py` | TF-IDF de n-gramas de caracteres (2-4), coseno en CUDA/CPU, sobre entradas de diccionario, reglas y páginas de gramática OCR. |
| `src/app/main.py` | API FastAPI, carga lazy con `threading.Lock`, inyección del diccionario de Mongo y métricas de latencia. |

### 5. Traza, evidencia y procedencia

Cada respuesta trae `confidence`, `method`, `evidence`, `provenance`,
`compatible_caquiona`, `unsupported`, `porcentaje_respaldado` y `analysis`:

- `analysis.tokens`: uno por token, con `token`, `target`, `method`, `confidence`,
  `morphemes`, `rules_applied`, `rag_evidence` y `unsupported`.
- `analysis.caquiona`: entradas usadas con `src`, `tgt`, `pos`, `source` (PDF + página),
  `certainty` y `notes` cuando se aplicó el corpus.
- `confidence` = promedio de confianzas por token (redondeado a 2 decimales).
- `porcentaje_respaldado` = 100 × tokens con evidencia / tokens. `evidence` es `alta`
  si ≥ 90 %, `media` si ≥ 70 %, `baja` en caso contrario.
- `provenance` = `caquiona` (hay token del corpus), `user_dictionary` o
  `kichwa_ecuador`. `compatible_caquiona=validado` solo en el primer caso.
- `inferred=true` si algún token se resolvió por inferencia; `unsupported` lista los
  tokens sin evidencia (se devuelven tal cual, sin inventar).

### 6. API

| Método | Ruta | Uso |
|---|---|---|
| GET | `/health` | Estado, dispositivo (cuda/cpu), tamaño de índices, versión. |
| POST | `/translate` | Traducción trazada; valida `direction` (`kch_es`/`es_kch`). |
| POST | `/evidence` | RAG puro: documentos y `score` para una consulta. |
| GET | `/dictionary` | Lista/busca entradas del diccionario del usuario. |
| POST | `/dictionary/import` | Importa `{source,target,type}` y refresca la caché. |
| DELETE | `/dictionary/{id}` | Elimina una entrada y refresca la caché. |

### 7. Por qué no hay un modelo neuronal en producción

Con datos reales escasos, un modelo neuronal no superó al motor simbólico y además
usaba la **variedad equivocada** (quechua ayacuchano como proxy):

| Experimento | Resultado | Decisión |
|---|---|---|
| NLLB-200 zero-shot | chrF 22.95 (kch→es), 0 % exacto, 3,5 GB VRAM | Descartado |
| mT5-small + RAG | chrF 15.93 / 10.94, emitía *sentinel* | Descartado |
| LoRA NLLB-600M | kch→es 20.2 < híbrido 31.8 | **NO-GO** |
| 500 / 5.500 sintéticos | Sin señal útil o sobreajuste; nunca se etiquetan como humanos | No escalar |

Detalle en `docs/decision_exp6_nogo.md` y `evidencia/descarte_modelos.md`.

## Taxonomía de procedencia

`caquiona` (objetivo) · `yanacona` · `inga` (comparativo) · `kichwa_ecuador`
(referencia) · `otras_variantes` · `bibliografia_externa` · `sintetico`

Regla: las categorías **nunca se mezclan silenciosamente**. Nada del kichwa
ecuatoriano se presenta como Caquiona; los sintéticos nunca se etiquetan como datos
humanos (`docs/procedencia.md`).

## Regenerar datos

```bash
python -m src.extract.extract_rk        # data/interim/rk_raw
python -m src.parse.parse_entries       # data/processed/*.jsonl
python -m src.clean.clean               # data/processed/clean/*.jsonl
python -m src.pairs.pairs               # data/processed/pairs/*.jsonl
python -m src.rag.retriever             # data/processed/rag/index.pkl

python -m src.caquiona.ingest --file <nuevos.jsonl>
python -m src.caquiona.pipeline --n 10,25,50,100
```

Si cambia cualquier dato de entrada, **reconstruye el índice RAG**: `retriever.load()`
solo avisa (no reconstruye) si cambió el número de documentos.

## Archivos grandes (Git LFS)

Están bajo Git LFS para que el repositorio sea clonable y quede alojado completo:

- `data/processed/rag/index.pkl` (~983 MB, índice TF-IDF generado).
- `data/eval/exp6/adapter/*` (~40 MB, evidencia del experimento descartado).
- Los 3 PDFs de referencia se versionan con Git normal (~63 MB en total).

En el plan gratuito de GitHub hay 10 GiB de almacenamiento LFS y 10 GiB de ancho de
banda mensual; un clon que descarga el índice consume ese ancho de banda. Para un clon
ligero: `GIT_LFS_SKIP_SMUDGE=1 git clone ...`.

## Ver más

- `PLAN_MAESTRO.md` — plan completo por fases.
- `DOCUMENTACION_TECNICA_TRADUCTOR.md` — especificación técnica (API, formatos, §6.6 Mongo).
- `docs/procedencia.md` — gobernanza de datos.
- `docs/investigacion/` — investigación lingüística y fuentes.
- `docs/corpus_caquiona_fuentes.md` — inventario de fuentes Caquiona.
- `data/caquiona/README.md` — formato del corpus y trazabilidad.
