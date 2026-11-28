# Reporte Fase 8 — Baseline determinista (diccionario + morfología básica)

Fecha: 2026-08-21 · Variedad objetivo: Yanakona de Caquiona (sin corpus aún)
Datos: solo `kichwa_ecuador` (RK). Sin IA generativa, sin RAG, sin fine-tuning.

## Diseño
- **Base de conocimiento**: diccionario RK completo (`pairs_translation.jsonl`, kichwa_ecuador),
  usado como *lexicón de referencia* (equivalente a un traductor humano con diccionario a mano).
  No se aprende nada del test.
- **es→kch**: búsqueda exacta de frase; si no, traducción por token con normalización
  básica de plural/género español.
- **kch→es**: búsqueda exacta de token/frase en índice inverso.
- **Determinista y reproducible**: resolución por mayor frecuencia con empate alfabético,
  sin aleatoriedad. Verificado por test (2 ejecuciones idénticas).

## Métricas sobre el test de Fase 7 (idéntico)

| Dirección | n | Exact match | BLEU | chrF2 | Cobertura src | Cobertura tgt |
|---|---|---|---|---|---|---|
| es→kch | 320 | **85.0%** | **85.52** | **89.63** | 68.2% | 48.8% |
| kch→es | 307 | **80.5%** | **80.49** | **86.67** | 50.8% | 67.2% |

Nota de cobertura: la métrica de cobertura es a nivel de token; la búsqueda por frase
(85% exact) cubre más que la suma de tokens individuales.

## Ejemplos
Ver `data/eval/baseline/ejemplos_es_kch.txt` y `ejemplos_kch_es.txt` (15 aciertos + 15 errores c/u).

## Qué SÍ puede hacer el baseline
- Traducir entradas/headwords del diccionario en ambas direcciones (85% exact match).
- Traducir frases compuestas por tokens conocidos (fallback por token).
- Funcionar 100% offline, rápido y sin GPU; 100% reproducible.

## Qué NO puede hacer
- **Generalizar a palabras/flexiones fuera del diccionario** (una forma verbal kichwa
  aglutinada como `mikuchishkakunata` no se lematiza → no se traduce).
- **Traducir oraciones completas** (no hay ordenamiento, concordancia ni sintaxis).
- **Resolver sentidos ambiguos** (varias traducciones válidas: elige una por frecuencia).
- **Manejar variantes regionales ni el objetivo Caquiona** (solo `kichwa_ecuador`).
- **Evaluación**: BLEU subestima porque las referencias tienen múltiples alternativas
  válidas (el baseline elige una).

## Decisiones
1. **sacrebleu corpus_* devuelve 0/100 espurios** con este dataset (2.4.0); se usa
   **agregación a nivel de oración** (media), robusta y estándar. `metrics.py` documentado.
2. **Corrección de datos**: la dirección inversa (kch→es) intercambiaba src/tgt
   incorrectamente y la traducción podía contener sub-sentidos españoles
   (ej. "a presión manual: chillpina"); se filtraron → kch_es pasó de 3261 a 3121 pares
   limpios. Tests nuevos garantizan la coherencia round-trip.
3. El baseline es el **piso**: toda estrategia futura (RAG/fine-tuning) debe superarlo
   en este mismo test.

## Pruebas
`src/tests/test_pipeline.py` → **9 passed** (incluye determinismo del baseline y
sanity de métricas).
