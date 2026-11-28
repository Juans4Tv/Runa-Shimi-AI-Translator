# Traductor Yanakona de Caquiona (Almaguer, Cauca, Colombia)

Proyecto para construir un sistema de traducción de la variedad lingüística
**Yanakona de Caquiona** (Kichwa/quechua norteño, Quechua II-B).

## Estado actual
- Fase 0 completada: andamiaje, manifiesto de datos y procedencia.
- Los 3 PDFs del proyecto son **corpus de referencia/transferencia** (kichwa ecuatoriano), NO ground truth de Caquiona.

## Documentos de referencia
| Documento | Páginas | Capa de texto | Rol |
|---|---|---|---|
| RK_diccionario_kichwa_castellano.pdf | 262 | Sí | Referencia/transferencia |
| diccionario-castellano-kichwa-alki.pdf | 103 | No (OCR) | Referencia/transferencia |
| Gramatica-kichwa-Raul-Yunga.pdf | 180 | No (OCR) | Referencia |

## Taxonomía de procedencia
`caquiona` (objetivo) · `yanacona` · `inga` (comparativo) · `kichwa_ecuador`
(referencia) · `otras_variantes` · `bibliografia_externa` · `sintetico`

Regla: las categorías **nunca se mezclan silenciosamente**.

## Prioridad actual (2026-08)
- **Arquitectura base**: híbrido simbólico (diccionario + morfología + RAG). El motor
  de producción no se modifica.
- **Diccionario del usuario (IMPLEMENTADO 2026-09-01)**: colección `dictionary` de Mongo
  (BD `fcunicauca`), editable desde el panel del profesor, integrada como **fuente
  prioritaria en ambas direcciones** (es→kch por `source`, kch→es por `target`) con caché
  en memoria e invalidación en cada import/delete (sin reiniciar). Endpoints
  `/dictionary`, `/dictionary/import`, `DELETE /dictionary/{id}`. Detalle: §6.6 de
  `DOCUMENTACION_TECNICA_TRADUCTOR.md` y `TRADUCTOR_MOTOR.md`.
- Experimentos de modelos (NLLB zero-shot, mT5+RAG, LoRA) cerrados como
  descartados/NO-GO (ver `docs/decision_exp6_nogo.md`).
- **Infraestructura para datos reales Yanakona de Caquiona lista**:
  - Esquema de corpus: `data/caquiona/schema.json` + `docs/esquema_datos_caquiona.md`.
  - Ingesta: `python -m src.caquiona.ingest --file <nuevos.jsonl>`.
  - Curva de aprendizaje (10/25/50/100): `python -m src.caquiona.pipeline`.
  - Sin datos Caquiona aún; el pipeline reporta "sin datos" hasta que existan ≥20
    registros validados.

## Ver más
- `PLAN_MAESTRO.md` — plan completo por fases
- `docs/procedencia.md` — gobernanza de datos
- `docs/investigacion/` — investigación lingüística y fuentes
- `docs/corpus_caquiona_fuentes.md` — inventario de fuentes Caquiona
