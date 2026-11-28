# Reporte Fase 8/11 — Motor híbrido de fidelidad (morfología + composición + RAG)

Fecha: 2026-08-21 · Sobre las 167 oraciones reales **congeladas** (sin modificar).
Sin sintéticos nuevos, sin fine-tuning, sin NLLB/LoRA. Provenance: kichwa_ecuador.

## Qué se construyó
`src/translate/fidelity.py` — `FidelityEngine`, extensión del híbrido original que:
1. **Análisis morfológico completo** por token (raíz + morfemas con categoría).
2. **Resolución por prioridad de evidencia**: diccionario exacto (conf 1.0) →
   morfología (0.8) → **RAG participa en la resolución** (0.6, solo con solapamiento
   real, nunca inventa) → sin evidencia (conservador: devuelve el token y lo marca).
3. **Composición documentada**: `[ADJ NOUN]→[NOUN ADJ]` (Yunga p40), `[NUM NOUN]`
   (Yunga p74).
4. **Puntuación de confianza y traza** por token: palabras encontradas, morfemas,
   reglas aplicadas, evidencia RAG (doc_id), partes no respaldadas.

## Métricas antes / después (167 reales)

| Dirección | chrF2 antes→después | BLEU antes→después | exact |
|---|---|---|---|
| kch→es | 31.66 → **34.26** | 3.19 → **6.82** | 0% |
| es→kch | 23.82 → **36.33** | 2.27 → 1.71 | 0% |

## Cobertura real (% tokens resueltos por método)
| Dirección | exacto | morfología | RAG | sin evidencia | conf media |
|---|---|---|---|---|---|
| kch→es | 18.0% | 52.4% | 12.0% | 17.7% | 0.71 |
| es→kch | 25.0% | 0% | 30.6% | 44.4% | 0.52 |

## Errores
- **Corregidos**: 99 (mejora chrF ≥5) · **Regresados**: 25 · **Sin solución**: 304 (la mayoría es→kch).
- **Regresiones** (clase documentada): palabras **lexicalizadas** del fraseario que no
  están en el diccionario (p. ej. `ashakama`→"hasta luego" se descompone como asha+kama)
  y pérdida de la anotación de sufijos en la salida (la morfología queda en la traza).

## Fidelidad / trazabilidad (por traducción)
Cada salida registra: palabras encontradas directamente, morfemas analizados, reglas
aplicadas, evidencia RAG (doc_id), confianza y **partes no respaldadas** → `data/eval/fidelity/traces.jsonl`.

## 50 ejemplos comparativos
`data/eval/fidelity/ejemplos_comparativos.txt` (▲ mejorado · ▼ regresado · · igual).
Ejemplos: `Ñami pakarin`→"ya amanecer" (26→96.8 chrF); `kunan rikunki`→"ahora ver" (10.5→49.8).

## Conclusión — qué SÍ y qué NO puede traducir actualmente

**SÍ (con fidelidad trazable):**
- Tokens en el diccionario (exacto) y **formas flexionadas aglutinadas** vía morfología
  (52% de tokens kch→es): `wasiman`, `mikuchishkakuna`, `tushunkichik`.
- Frases de **2 palabras con patrón documentado** (adj+nombre, numeral+nombre).
- Palabras recuperables por RAG con solapamiento real (12% kch→es, 31% es→kch).

**NO (marcado como sin evidencia, nunca inventado):**
- **es→kch en 44% de tokens**: palabras funcionales/conjugadas españolas sin lema
  (lematización española mínima aplicada, pero insuficiente).
- **Palabras lexicalizadas** del fraseario no presentes en el diccionario
  (`ashakama`, `kipallakama`).
- **Sintaxis/oraciones completas**: la salida es composición léxica-morfológica
  (glosas en infinitivo), no español/kichwa conjugado fluido.
- Cualquier cosa sin evidencia se devuelve tal cual con `unsupported=True`.

**Sistema resultante**: más conservador, trazable y lingüísticamente fiel que el
híbrido original; mejora chrF en ambas direcciones. Sigue sin ser un traductor de
oraciones ni un modelo Yanakona.
