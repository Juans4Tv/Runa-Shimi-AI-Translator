# Evidencia de descarte de modelos neuronales

> **Estado:** EXISTENTE. Hay evidencia en el repositorio; **no se inventó nada**.
> **Fuentes primarias:** `docs/decision_exp6_nogo.md`, `data/eval/exp3/results.json`,
> `data/eval/exp4/results.json`, `data/eval/exp6/results.json`, `PLAN_MAESTRO.md` (líneas 100–108).

## Decisión registrada

La fase de experimentos con modelos neuronales se **cerró**. El motor híbrido simbólico
(reglas + morfología + RAG TF-IDF) se mantiene como arquitectura base. No se harán más LoRA,
NLLB, mT5 ni generación masiva de sintéticos mientras no existan datos Caquiona reales suficientes.

## Tabla de descarte (datos reales)

| Modelo / experimento | Métrica principal | Resultado | Motivo del descarte | Fuente |
|---|---|---|---|---|
| **NLLB-200-distilled-600M** (zero-shot) | chrF2 / exact / VRAM / latencia | kch→es **22.95** (híbrido 31.66) · es→kch **38.99** · exact **0 %** · VRAM máx **3531.7 MB** · **267.9 ms/oración** | NLLB **no cubre kichwa ecuatoriano**; se usó `quy_Latn` (quechua ayacuchano) como proxy → **variedad equivocada**, 0 % exact. No usable. | `data/eval/exp3/results.json`; `docs/decision_exp6_nogo.md` |
| **mT5-small + RAG in-context** | chrF2 | kch→es **15.93** (híbrido 31.66) · es→kch **10.94** (híbrido 23.82) · latencia **123.1 ms** | Emite *sentinel* y **no usa el contexto** recuperado; modelo genérico sin kichwa. | `data/eval/exp4/results.json` |
| **LoRA NLLB-600M** (r16/a32, fp16, lr 1e-4, 5 epochs; train 1214, val 40, test 40) | chrF2 (test 40) | kch→es **20.2** < híbrido **31.78** < zero-shot **25.54** · es→kch **35.92** < zero-shot **39.5** > híbrido **27.23** | **NO-GO**: el fine-tuning no supera al prior ni al híbrido y no corrige la variedad (ayacuchano 10 %→0 % sin kichwa ecuatoriano correcto). | `data/eval/exp6/results.json`; `docs/decision_exp6_nogo.md` |
| **char-seq2seq solo sintéticos** (Exp7, 5.500 sintéticos) | chrF2 | kch→es **19.1** < híbrido **31.7** · es→kch **27.8** | Sobreajuste a sintéticos (43.5 vs 19.1 en reales); no mejora; **NO escalar**. | `PLAN_MAESTRO.md` (Exp7) |
| **500 sintéticos controlados** (Exp5A) | señal en el híbrido | kch→es 0 predicciones cambiadas; es→kch +0.87 chrF | Lingüísticamente seguros pero **sin señal útil** en la arquitectura léxica. | `docs/decision_exp6_nogo.md` |

## Contexto de la decisión

- Datos de entrenamiento reales disponibles: **107 pares reales ×2 + 500 sintéticos ×2 = 1214**
  ejemplos (Exp6). Insuficiente para un fine-tuning confiable en una lengua de bajos recursos.
- La **brecha oracional** sigue abierta: el híbrido simbólico es el mejor sistema disponible
  (kch→es chrF **31.66**, es→kch **23.82** sobre 167 oraciones de referencia).
- El corpus objetivo **Caquiona** tiene **406 glosas** (397 certeza alta, 9 media); aún no hay
  datos Caquiona suficientes para re-entrenar.

## Bug registrado (transparencia)

`get_peft_model` / `PeftModel.from_pretrained` compartían el objeto base en memoria; el zero-shot
inicial era inválido. Se corrigió con dos cargas independientes + `merge_and_unload`. Los números
de la tabla corresponden a la comparación honesta posterior.

## Acción pendiente del autor

- Citar esta tabla en el apartado de experimentos/descarte del Cap. 5 o 7.
- Si el documento afirma que «se entrenó un modelo», corregirlo: **no hay modelo neuronal en producción**.
