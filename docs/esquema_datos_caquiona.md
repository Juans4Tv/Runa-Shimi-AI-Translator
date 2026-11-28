# Esquema del corpus Yanakona de Caquiona (provenance=caquiona)

Versión: 1.0 · Fecha: 2026-08-21 · Estado: infraestructura lista; sin datos reales aún.

Este documento define cómo se registrará **cada** dato real de la variedad Yanakona
de Caquiona. La validación programática está en `data/caquiona/schema.json` y se
aplica en `src/caquiona/schema.py`.

## Regla de oro
- Todo dato de esta carpeta tiene `provenance="caquiona"`.
- **Nunca** se etiqueta como `kichwa_ecuador`, `inga`, `sintetico` ni como dato humano
  si no lo es.
- Los datos sintéticos (si algún día los hubiera) van en `data/sintetico/`, separados.

## Formato
JSONL, una fila por dato. Forma canónica (campos con `*` son **obligatorios**):

| Campo | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| `id` | string | sí | Identificador único (p. ej. `caq-2026-0001`) |
| `text_kch` | string | sí | **Texto original** en yanakona/kichwa de Caquiona |
| `text_es` | string | sí | **Traducción al español** |
| `direction` | enum | sí | `kch_es` (text_kch→text_es) o `es_kch` |
| `community` | string | sí | Comunidad/localidad (p. ej. "Caquiona, Almaguer, Cauca") |
| `source_anon` | string | no* | Hablante o fuente **anonimizada** (se recomienda) |
| `date` | string (ISO) | no* | Fecha de recopilación (recomendado) |
| `context` | string | no | Contexto de uso (tipo de texto, situación) |
| `orthography` | string | no | Convención ortográfica utilizada |
| `validator` | string | sí | Quién validó la traducción (hablante/mayor/lingüista) |
| `confidence` | enum | sí | `alta` / `media` / `baja` (nivel de confianza de la validación) |
| `consent` | string | sí | Referencia a autorización/consentimiento (nº acta, cabildo, protocolo) |
| `provenance` | enum | sí | **Debe ser `caquiona`** (fijado por el schema) |
| `notes` | string | no | Notas opcionales (variante, dudas, etc.) |

## Reglas de validación (`schema.py`)
1. `provenance` debe ser exactamente `caquiona`.
2. `direction` en `{kch_es, es_kch}`; `confidence` en `{alta, media, baja}`.
3. `text_kch` y `text_es` no vacíos, longitud ≥ 1.
4. `validator` y `consent` presentes.
5. `id` único en el dataset.
6. Un registro con el mismo par `(text_kch, text_es, direction)` no se duplica al ingerir.
7. Fecha en formato ISO `YYYY-MM-DD` si se incluye.

## Flujo de ingesta
`python -m src.caquiona.ingest --file <nuevos.jsonl>`
1. Valida cada registro contra el schema.
2. Rechaza los que no cumplan (reporta errores, sin mezclar).
3. Añade los válidos a `data/caquiona/glosses.jsonl` (deduplicando).
4. Registra la ingesta en `data/caquiona/_ingest_log.jsonl`.

## Integración con el pipeline (cuando haya datos)
- **Overlay**: el híbrido da prioridad a `data/caquiona/glosses.jsonl`
  (`method="caquiona_overlay"`, `compatible_caquiona="validado"`).
- **RAG**: se construye un retriever que añade los registros caquiona (kind=`caquiona`).
- **Evaluación/curva**: `python -m src.caquiona.pipeline --n 10,25,50,100`
  crea splits sin contaminación y mide mejora vs el híbrido base a cada tamaño.
