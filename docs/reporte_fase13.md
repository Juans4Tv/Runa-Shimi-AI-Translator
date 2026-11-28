# Reporte Fase 13 — Auditoría final de calidad

Fecha: 2026-08-21 · Análisis exclusivamente del estado actual (FidelityEngine) sobre las
167 referencias congeladas. Sin generar datos, sin entrenar, sin descargar.

## 1. Clasificación A/B/C/D/E por dirección (heurística: chrF + solapamiento de contenido con raíz compartida)

| Clase | kch→es | es→kch |
|---|---|---|
| A — correcta y respaldada | **7.8%** | 1.2% |
| B — parcialmente correcta | **16.2%** | 3.0% |
| C — léxicamente correcta, gramática incompleta | **13.2%** | 1.2% |
| D — incorrecta | 29.3% | 10.2% |
| E — sin evidencia suficiente | 33.5% | **84.4%** |

## 2. ¿Cuántas conservan realmente el significado de la referencia?
| Criterio | kch→es | es→kch |
|---|---|---|
| A (correctas) | 7.8% | 1.2% |
| A + B (conservan significado, al menos parcial) | **24.0%** | **4.2%** |
| A + B + C (incluye léxicamente correctas) | **37.1%** | 5.4% |

## 3. Matriz confianza vs calidad (¿la confianza predice calidad?)
| Banda confianza | n | A+B | D | E |
|---|---|---|---|---|
| 0.0–0.4 | 83 | 0% | 0% | **100%** |
| 0.4–0.7 | 112 | 1% | 9% | **89%** |
| 0.7–1.0 | 139 | **33%** | **40%** | 10% |

**Conclusión**: la confianza separa bien "sin evidencia" (E) del resto, pero **NO predice
corrección**: a confianza alta, 40% son D (incorrectas) y solo 33% A+B. La confianza mide
resolución de evidencia, no acierto semántico (homónimos y selección errónea puntúan alto).

## 4. Las 14 regresiones restantes
- **8 falsas**: el sistema anterior inflaba chrF con anotaciones `(-sufijo=…)`; la morfología
  ahora vive en la traza. No son pérdida real de calidad.
- **5 sin solución** (documentadas): lexicalizaciones del fraseario fuera del diccionario
  (`ashakama`, `kipallakama`) y homónimos (`puñu`=cántaro/dormir, `wiwa`=domesticar/animal).
- **1** composición menor.

## 5. Homónimos y lexicalizados (errores de alta confianza, clase D)
`ninanta`→"Rapidísimo, veloz" (ref ¡Qué horror!), `hala hala`→"aysana aysana", `coman`→"llakta",
`ananay`→"ananay", `kuyaylla`→(glosa sucia). El sistema es **confidente pero se equivoca** en
selección de candidato: patrón (d) del análisis es→kch.

## 6. Patrón de sintaxis implementable con evidencia existente
Clase C en es→kch muestra pocos marcadores (3sg, pl, fut1pl). El patrón recurrente es:
**los sufijos de persona/tiempo kichwa no se reflejan en la salida española (queda infinitivo)**.
Conjugación española genérica **no** está respaldada por el corpus (sería inventar reglas / dato
externo). Mejora segura posible: **anotar persona/tiempo en la salida** (p. ej. "comer [3sg]")
desde los sufijos documentados — no fluidez, pero sí transparencia. No hay regla de sintaxis
que produzca oraciones fluidas solo con evidencia actual.

## 7. 30 mejores / 30 peores
`data/eval/fidelity/fase13.json` → `mejores_30` / `peores_30`. Mejores: construcciones
`-sha+niy` (Miku-sha nini→"quiero comer", chrF 100), `-naya`, preposiciones de caso
(Haku urayman→"Vámos hacia abajo", chrF 91.8). Peores: todas con `evidencia=baja` + unsupported
o D por homónimo (nunca presentadas como confirmadas).

## 8. Errores principales
1. **es→kch**: 84% E — lematización española insuficiente (conjugados, artículos, función).
2. **kch→es**: 33% E (fraseario lexicalizado, exclamaciones sin entrada) y 29% D.
3. **Homónimos/selectividad** a alta confianza (D=40% en banda alta).
4. **Gramática**: salida en infinitivo (C) — sin conjugación posible con datos actuales.

## 9. Mejoras posibles con los datos actuales
- Más construcciones documentadas: prohibitiva `ama…-chu` y pregunta `-chu/-tak` (RK p34, Yunga p44) como plantillas.
- Anotar persona/tiempo desde sufijos (transparencia, no fluidez).
- Mejor desambiguación de homónimos por POS/contexto (preferir verbo en construcciones).
- Limpiar glosas residuales; ampliar cobertura de expresiones multi-palabra del diccionario.
- **Límite**: no produce oraciones fluidas; es consulta léxica-morfológica.

## 10. Mejoras que requieren obligatoriamente datos Caquiona
- Validación contra la variedad objetivo (hoy imposible).
- Fluidez/gramática de oraciones del objetivo.
- Fine-tuning/adaptación (si algún día se justifica).

## 11. Recomendación final
**NO construir la aplicación como traductor automático general.** Con los datos actuales:
- **kch→es es utilizable como herramienta de consulta lingüística asistida** (37% al menos
  léxicamente correcto; 24% parcial/correcto) con confianza/evidencia/unsupported explícitos.
- **es→kch NO es utilizable** (84% sin evidencia).
- Diseño recomendado de la app: mostrar traducción **solo** cuando `evidencia=alta` y clase A/B;
  todo lo demás como "asistido" con `unsupported` visible y opción de rechazo. Así se evita
  presentar como traducción confirmada lo que no tiene evidencia.
- **GATE**: construir la app en modo consulta-conservador ahora; volver a evaluar como traductor
  automático solo cuando existan datos reales Caquiona (infraestructura de ingesta ya lista).

## Archivos
`src/eval/audit_fase13.py` · `data/eval/fidelity/fase13.json` · `docs/reporte_fase13.md` ·
ajustes a `src/translate/fidelity.py` (construcciones marcan tokens resueltos; glosas `snc,`).
