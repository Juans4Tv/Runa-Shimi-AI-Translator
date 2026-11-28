# Tabla resumen de observaciones

| Observación | Estado | Entregable | Acción autor | ¿Ejecutar? |
|---|---|---|---|---|
| 1. Diagnóstico offline (RNF 02) | EXISTENTE — veredicto PARCIAL | `evidencia/offline_diagnostico.md` | Decidir interpretación (motor sin nube vs app sin red) y corregir afirmaciones de «offline total» | No |
| 2. Conjunto de prueba y métricas de traducción | EXISTENTE (splits/corpus) + GENERADO (corrida) | `evidencia/metricas_traduccion.csv`, `evidencia/metricas_traduccion_rk.csv`, `scripts/eval_traduccion.py` | Declarar que el 100 % en Caquiona es cobertura del corpus, no generalización | Sí (ya ejecutado) |
| 3. Métricas de desempeño | GENERADO | `evidencia/metricas_desempeno.csv`, `evidencia/metricas_desempeno_rk.csv`, `scripts/eval_desempeno.py` | Separar latencia motor/HTTP y aclarar que @k es del recuperador | Sí (ya ejecutado) |
| 4. Evidencia de descarte de modelos | EXISTENTE | `evidencia/descarte_modelos.md` | Citar la tabla; corregir cualquier afirmación de «modelo entrenado» | No |
| 5. Historias de Usuario XP | NO VERIFICABLE (catálogo RF/RNF/CU ausente) | `evidencia/historias_usuario.md` | Mapear IDs oficiales RF/RNF/CU | No |
| 6. Plantillas Cap. 6 y Cap. 7 | GENERADO | `evidencia/plantillas_cap6_cap7.md` | Completar `[X]`/`[Y]` y capturas de UI | No |

## Cifras clave (resumen)

- Corpus Caquiona: **80/80 = 100 %** exact (chrF 100, BLEU 100) — **cobertura del corpus**.
- Split RK: exact global **21.2 %**; kch→es **12.5 %** (chrF 27.4), es→kch **30.0 %** (chrF 48.5).
- Latencia motor (RK): mediana **0.10 ms**, p95 **1065.10 ms**; HTTP mediana **45.60 ms**, p95 **1112.48 ms**.
- Recuperador (RK): R@1 **0.825**, R@3 **0.950**, R@5 **0.963**.
- Umbral de producción: **0.32** (sin modificar).
