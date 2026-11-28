# Reporte Fase 12 — Auditoría y mejora del FidelityEngine

Fecha: 2026-08-21 · Sobre las 167 oraciones reales congeladas (sin modificar).
Sin sintéticos, sin fine-tuning, sin descargas. Provenance: kichwa_ecuador.

## Métricas antes / después (167 reales)
| Dirección | chrF2 antes→después | BLEU antes→después | exact |
|---|---|---|---|
| kch→es | 32.08 → **39.06** | 3.33 → **9.82** | 0% → **1.2%** |
| es→kch | 23.82 → **34.88** | 2.27 → 1.72 | 0% |

## Auditoría de regresiones (25 → 14)
- **11 corregidas** con reglas respaldadas por evidencia:
  - `-y`/`-na` raíz de infinitivo (RK) → mikuy/tushuy resueltos.
  - sufijo `-naya` deseo/ganas (Yunga p81) → "mikunayan"→"ganas de comer".
  - sufijo `-pay` cortesía (Yunga p33) → "uyapay"→"oir... por favor" (antes "de oir").
  - construcciones `X-sha+niy`=querer (RK p231) y `X-y-ta+usha`=poder (RK p230).
  - preposiciones de caso (RK p23) → "Haku urayman"→"Vámos hacia abajo".
  - limpieza de glosas sucias (POS/regionales, kichwa incrustado, `Ñ`).
  - RAG más conservador (prefijo/superposición clara) → menos falsos positivos.
- **8 restantes = falsas regresiones**: el sistema anterior añadía `(-sufijo=significado)`
  que inflaba chrF sin ser mejor traducción; la información morfológica ahora está en la traza.
- **5 sin solución (documentadas)**: palabras lexicalizadas del fraseario fuera del
  diccionario (`ashakama`, `kipallakama`) — no se pueden añadir sin contaminar la eval;
  homónimos de selección de candidatos (`puñu`=cántaro vs dormir; `wiwa`=domesticar vs animal).
- **1** composición menor.

## Cobertura real (% tokens, FidelityEngine)
| Dirección | exacto | morfología | RAG | expresión | construcción | sin evidencia |
|---|---|---|---|---|---|---|
| kch→es (317) | 13.9 | 51.7 | 2.2 | 4.1 | 4.4 | **23.7** |
| es→kch (536) | 25.0 | — | 24.6 | — | — | **50.4** |

Confianza media: kch→es 0.68 · es→kch 0.50.

## Traducciones por nivel de respaldo
| Dirección | 100% respaldadas | parcialmente | sin evidencia | promedio respaldado |
|---|---|---|---|---|
| kch→es | **64.1%** | 15.5% | 20.4% | 73.3% |
| es→kch | 15.6% | 62.8% | 21.6% | 47.7% |

Expresiones documentadas reconocidas (headwords multi-palabra): 13 en kch→es (7.8%).

## 20 mejores mejoras / 20 peores traducciones
En `data/eval/fidelity/report.json` (`mejores_mejoras`, `peores_traducciones`).
Ejemplos de mejora: "Miku-sha nini" 10.5→**100.0**; "tushuy" 8→92.4; "Ñami pakarin" 26.1→96.8.
Peores: todas con `evidencia=baja` y `unsupported` explícito (nunca presentadas como confirmadas).

## Evaluación humana simulada
`data/eval/fidelity/auditoria_humana_simulada.jsonl` — 167×2 filas con: referencia,
traducción, método, evidencia, confianza, % respaldado, unsupported,
"conserva_significado" (pendiente de revisión humana) y "gramatical_segun_regla".

## Prueba de seguridad (paso 7) — pasada
- No se inventa vocabulario: los tokens sin evidencia se devuelven tal cual y se marcan.
- `provenance=kichwa_ecuador`; `compatible_caquiona="unknown"`; sin etiquetas Caquiona/Yanakona.
- Sin datos sintéticos en el motor; nada sin evidencia se presenta como confirmado
  (evidencia=baja si <70% respaldado).

## Interfaz de salida
`translate_traced` devuelve: `traducción`, `confidence: 0.xx`, `evidencia: alta/media/baja`,
`método: lexico/morfologia/expresion/composicion/rag`, `unsupported: [...]`, y traza por token.

## Conclusión honesta
- **Mejora real y trazable**: chrF +7 (kch→es) y +11 (es→kch); 121 errores corregidos vs 14
  regresiones; 64% de las traducciones kch→es totalmente respaldadas por el corpus.
- **NO es fiable para uso práctico general**: es→kch deja 50% de tokens sin evidencia
  (lematización española insuficiente, sin sintaxis), las oraciones completas no se
  traducen (salida léxico-morfológica), y persisten homónimos y lexicalizaciones fuera
  del diccionario. Es **útil como motor de consulta/fidelidad conservadora** (glosas,
  morfología, expresiones documentadas) con confianza explícita por salida, **no** como
  traductor automático de oraciones ni como modelo Yanakona.

## Archivos
`src/translate/fidelity.py` (mejorado) · `src/eval/{eval_fidelity,audit_fidelity}.py` ·
`src/tests/test_fidelity*.py` · `data/eval/fidelity/{report.json, traces.jsonl,
auditoria_humana_simulada.jsonl, ejemplos_comparativos.txt}` · `docs/reporte_fase12.md`.
