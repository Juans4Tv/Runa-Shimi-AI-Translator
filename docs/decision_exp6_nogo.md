# Decisión: Exp6 NO-GO — Fine-tuning/LoRA descartado como vía actual

Fecha: 2026-08-21 · Estado: decisión registrada (inamovible hasta nuevo dato).

## Resultado de la fase de experimentos de modelos (cerrada)

| Experimento | Resultado | Decisión |
|---|---|---|
| Exp3: NLLB-200-600M zero-shot | kch→es chrF 22.95; es→kch 38.99 (quechua **ayacuchano**, variedad equivocada, 0% exact) | **Descartado** |
| Exp4: mT5-small + RAG in-context | 15.93 / 10.94 (emite sentinel; no usa contexto) | **Descartado** |
| Exp6: LoRA NLLB-600M (r16/a32, fp16) | Test held-out (40): kch→es chrF **20.2 < híbrido 31.8 < zero-shot 25.5**; es→kch **35.9 < zero-shot 39.5** > híbrido 27.2 (prior heredado). Fidelidad: redujo ayacuchano (10%→0%) sin kichwa ecuatoriano correcto | **NO-GO** |
| Exp5A: 500 sintéticos controlados | Lingüísticamente seguros (0 fuera de vocab, 0 contaminación) pero **sin señal** en la arquitectura léxica | Solo como regularización futura |

## Conclusión técnica
- Con ~1214 ejemplos (107 reales ×2 + 500 sintéticas ×2), el fine-tuning **no supera al prior** (zero-shot) ni al híbrido; **no redirige** el quechua de NLLB hacia kichwa ecuatoriano de forma útil.
- La brecha oracional (Exp1/1B) sigue abierta: el híbrido simbólico sigue siendo el **mejor sistema disponible** (kch→es chrF 31.66, es→kch 23.82 sobre las 167).
- Se cierra la fase de experimentos de modelos: **no** se harán más LoRA, NLLB, mT5, ni generación masiva de sintéticos por ahora.

## Prioridad del proyecto (nueva)
1. **Mantener el híbrido simbólico + morfología + RAG como arquitectura base** (no se modifica el motor de producción).
2. Mantener **separados** `caquiona` / `yanacona` de `kichwa_ecuador`, `inga` y `sintetico`.
3. **Preparar la infraestructura** para recibir datos reales Yanakona de Caquiona (esquema + pipeline de ingesta/evaluación).
4. Re-evaluar la vía de entrenamiento **solo** cuando existan datos Caquiona reales suficientes.

## Bug registrado (transparencia)
`get_peft_model`/`PeftModel.from_pretrained` comparten el objeto base en memoria; el zero-shot inicial era inválido. Se corrigió con dos cargas independientes + `merge_and_unload`. Resultado final con comparación honesta (arriba).
