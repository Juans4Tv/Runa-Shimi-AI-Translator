# Ampliación Parte B (Experimento 1) — Pares bilingües verificados

Fecha: 2026-08-21 · Solo kichwa_ecuador · Sin datos inventados · Sin Caquiona/Yanakona.

## Objetivo
Aumentar la Parte B de 47 oraciones sin sacrificar calidad, incorporando pares
**realmente alineados** encontrados en el material ya procesado (RK intro/anexos
y OCR de la Gramática Yunga), con **verificación manual contra la fuente**.

## Resultado
- **47 → 167** oraciones/frases bilingües (kichwa↔español).
- **120 nuevas pares curados y verificados** + 47 del fraseario original (ANEXO 4).
- Fuentes de las nuevas:
  - **RK** (12): págs 30, 226, 227, 230, 231 (morfología del infinitivo y derivación).
  - **Gramática Yunga** (108): págs 31, 32, 33, 36, 37, 44, 64, 75, 76, 79, 80, 81
    (paradigmas verbales, imperativos, interrogativas, desiderativas, interjecciones).

## Descartados (y por qué)
El extractor automático produjo muchos candidatos que se **rechazaron**:
1. **Glosas de diccionario** (págs 160–224 RK y glosario Yunga 83–160): pares
   palabra→definición, no traducciones de frases → excluidos por regla.
2. **Entrelazado de columnas** (OCR): pares cruzados entre columnas adyacentes
   (ej. `wiwakunami wañushka => Se han caído las casas`, `mayllarayanki =>
   observarás continuamente`) → se eliminaron o re-verificaron contra la página.
3. **OCR ambiguo/no verificable**: líneas truncadas, mezcla kichwa/español en una
   línea, cifras/páginas → fuera.
4. **Pares con reconstrucción ambigua** (ej. "ñukapa llamkayka takiymi" partido en
   3 líneas) → excluidos para no arriesgar calidad.

## Métricas (híbrido, Parte B ampliada, n=167)

| Dirección | BLEU | chrF2 | Exact |
|---|---|---|---|
| kch→es | 3.19 | 31.66 | 0.0% |
| es→kch | 2.27 | 23.82 | 0.0% |

(Con 47: kch→es 7.20/35.15; es→kch 4.52/21.30)

**Interpretación**: al añadir 120 construcciones verbales/exclamaciones, el exacto
sigue en 0% y el chrF baja: el sistema léxico-morfológico **no traduce a nivel de
oración/construcción conjugada** (los sufijos de persona/temporalidad no se
resuelven en una glosa sintáctica). Esto documenta con más datos la brecha abierta
que debería atacar un cabezal generativo (Experimento 4) — es la señal honesta que
buscábamos.

## Verificación / tests
- `src/tests/test_exp1.py` → **8 passed** (incluye: parte B ≥150, fuente verificable
  en cada par, sin duplicados, sin etiquetas Caquiona).
- Suite total: **32 passed**.
- `src/eval/exp1b_curated.py` genera `data/eval/exp1/parteB_oraciones.jsonl`
  (auditable: cada par registra su fuente página/obra).

## Archivos
- Nuevos: `src/eval/exp1b_curated.py`, `data/eval/exp1/parteB_oraciones.jsonl` (167)
- Actualizados: `src/eval/exp1_eval.py` (usa dataset ampliado), `data/eval/exp1/{metrics,statistics,coverage}.json`, `ejemplos_revision.txt`, `src/tests/test_exp1.py`

## Siguiente (pendiente de decisión)
No se continúa a los experimentos 3–6.
