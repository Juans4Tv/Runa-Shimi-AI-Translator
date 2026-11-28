# PLAN MAESTRO — Traductor Yanakona de Caquiona (Almaguer, Cauca)

> Archivo de planificación permanente. Se actualiza al final de cada fase.
> Última actualización: 2026-08-21 (Fase 0 completada).

## 1. Objetivo
Traductor de la variedad **Yanakona de Caquiona** (Almaguer, Cauca, Colombia) con
**API + interfaz web**. Calidad lingüística antes que interfaz. Offline/local = futuro.

**Variedad objetivo:** `yanacona` (comunidad Caquiona).
**No es:** Inga (solo comparativo) ni kichwa ecuatoriano (solo referencia/transferencia).

## 2. Principios
- Corpus Caquiona actualmente **inexistente** en el proyecto → brecha que aborda la Fase 9.
- Ortografía objetivo **por confirmar** con evidencia comunitaria.
- Modelo final **no decidido**: baseline → comparar estrategias → decidir con datos.
- Taxonomía de procedencia nunca se mezcla (ver `docs/procedencia.md`).

## 3. Fases

### ✅ Fase 0 — Andamiaje y gobierno de datos (COMPLETADA)
- **Objetivo:** repositorio reproducible + manifiesto de procedencia.
- **Archivos:** `PLAN_MAESTRO.md`, `README.md`, `requirements.txt`, `config/config.yaml`,
  `.gitignore`, `src/inventory.py`, `data/raw/manifest.json`, `docs/procedencia.md`.
- **Salida verificada:** 3 documentos, 545 páginas, hashes SHA-256, capa de texto
  (RK=sí, ALKI/Gramática=no), procedencia `kichwa_ecuador`.
- **Pruebas:** hashes reproducibles; conteo 262/103/180; etiquetas correctas.
- **Criterio de fin:** ✅ cumplido (manifest.json validado y reproducible).

### 📝 Fase 1 — Investigación y documentación lingüística
- **Objetivo:** documentar la variedad Yanakona de Caquiona (vocabulario, gramática,
  ortografía, diferencias vs Inga/kichwa). Inventario de fuentes.
- **1a (hecha en plan mode):** clasificación Quechua II-B; Caquiona = resguardo Yanakona;
  inventario inicial de fuentes (Inga 1997, kichwa ecuatoriano, etc.).
- **1b (parcial):** volcar hallazgos a `docs/investigacion/` y `docs/fuentes.json`.
  Pendiente: investigación específica Yanakona cuando sea necesaria.
- **Criterio de fin:** informe de fuentes aprobado; ortografía objetivo documentada.

### ⏳ Fase 2 — Extracción de texto (RK)
- **Objetivo:** volcar texto con secciones y metadatos de provincia ecuatoriana.
- **Archivos:** `src/extract/extract_rk.py`, `data/interim/rk_raw/`.
- **Pruebas:** acentos correctos; secciones detectadas (39/160/245); marcas `amz./im./co.…`.

### ⏳ Fase 3 — OCR (ALKI + Gramática)
- **Objetivo:** texto de 283 págs con confianza; benchmark Tesseract `spa` vs EasyOCR.
- **Archivos:** `src/ocr/ocr.py`, `data/interim/alki_raw/`, `data/interim/gramatica_raw/`.

### ⏳ Fase 4 — Segmentación y estructuración (etiquetado dialectal)
- **Objetivo:** parsear entradas a JSON con `{headword, pos, phonetic, gloss, examples, synonyms, provenance, variant}`.
- **Archivos:** `src/parse/parse_entries.py`, `data/processed/entries_*.jsonl`.

### ⏳ Fase 5 — Limpieza y normalización
- Dedup, ortografía consistente, variantes como metadatos, corrección OCR.

### ⏳ Fase 6 — Generación y validación de pares (referencia)
- Pares bidireccionales etiquetados; regla glosa ≠ traducción del ejemplo.

### ⏳ Fase 7 — Corpus de evaluación (referencia) + harness
- Split train/val/test + chrF, BLEU, cobertura. Evalúa referencia, no Caquiona.

### ⏳ Fase 8 — Baseline determinista (diccionario + morfología)

### ⭐ Fase 9 — Construcción del corpus Yanakona de Caquiona (bloqueante para fine-tuning)
- Identificación → adquisición/digitalización → OCR → extracción → estructuración →
  normalización → etiquetado de procedencia → **validación lingüística humana** →
  pares → eval independiente.
- **Estado:** brecha abierta (sin corpus actualmente).

### ⏳ Fase 10 — Evaluación comparativa de estrategias → decisión de arquitectura

### ⏳ Fase 11 — Implementación de la arquitectura elegida

### ⏳ Fase 12 — Producto (API + web)

### ⏳ Fase 13 — Documentación final y reproducibilidad

## 4. Riesgos
1. Sin corpus Caquiona → no se puede validar el objetivo hasta Fase 9.
2. Contaminación dialectal → mitigado por taxonomía de procedencia.
3. Calidad OCR (diacríticos kichwa) → doble motor + umbral + revisión.
4. Glosa ≠ traducción en ejemplos → regla estricta en Fase 6.
5. VRAM 8.5 GB → limita fine-tuning; evalúe antes de entrenar.

## 5. Log de fases
| Fase | Estado | Fecha | Notas |
|---|---|---|---|
| 0 | ✅ | 2026-08-21 | Manifest 545 págs; 3 docs kichwa_ecuador |
| 1 | ✅ (1b parcial) | 2026-08-21 | Volcado a docs/investigacion + fuentes.json; investigación Yanakona pendiente |
| 2 | ✅ | 2026-08-21 | RK: 262 págs, 603k chars, 0 vacías, secciones detectadas |
| 3 | ✅ | 2026-08-21 | OCR easyocr: ALKI (103 págs, conf .75), Gramática (180 págs, conf .85); 11 págs baja conf |
| 4 | ✅ (RK) | 2026-08-21 | RK: 2031 k2c + 2756 c2k, cobertura ~100%. ALKI parse: descartado por OCR ruidoso (ver docs/decision_alki_ocr.md) |
| 5 | ✅ (RK) | 2026-08-21 | Clean: 2030 k2c + 2755 c2k, 1 dup c/u, 0 vacíos. ALKI: texto OCR conservado como referencia, sin pares |
| 6 | ✅ | 2026-08-21 | Pares: 3261 es→kch, 3261 kch→es (translation), 1965 kch→es (gloss). Glosas sin kichwa residual |
| 7 | ✅ | 2026-08-21 | Splits sin solape (train/val/test) + harness chrF/BLEU/coverage. Tests: 5 passed |
| 8 | ✅ | 2026-08-21 | Baseline determinista: es→kch BLEU 85.5/chrF 89.6 (85% exact); kch→es BLEU 80.5/chrF 86.7 (80.5% exact). Tests: 9 passed |
| 9 | 📝 (abierta) | 2026-08-21 | Sin corpus Caquiona público. Yanakuna: lengua en revitalización (español hoy + léxico superviviente). Inventario en docs/corpus_caquiona_fuentes.md. Requiere contacto con cabildo/CRIC |
| 10 | ✅ (prototipo) | 2026-08-21 | Híbrido (diccionario+morfología+RAG en GPU) listo para incorporar Caquiona. Iguala baseline en headwords; lematiza 81.75% de 2000 formas flexionadas. Overlay Caquiona con prioridad. Tests: 14 passed |
| 11 | ✅ (API/CLI) | 2026-08-21 | API FastAPI (/health, /translate, /evidence) + CLI. E2E: TestClient + servidor real uvicorn+httpx. Tests totales: 22 passed. Sin fine-tuning |
| 11.1 | ✅ (auditoría) | 2026-08-21 | Auditoría MVP: dirección inválida→ValueError; load() del RAG con error claro+guardia de desactualización; RAM liberada (matrix no duplicada); lock en lazy-init (concurrencia). Tests: 24 passed |
| Exp1 | ✅ | 2026-08-21 | Evaluación honesta: 3363 formas flexionadas (híbrido chrF 88.8/exact 70.9% vs baseline 0%), 47 oraciones reales ANEXO 4 (brecha abierta chrF 21–35), held-out reproduce Fase 8/10. Tests: 31 passed. Detenido (no Exp3–6) |
| Exp1B | ✅ | 2026-08-21 | Parte B ampliada 47→167 con 120 pares curados verificados (RK + Gramática Yunga, págs verificadas). ChrF oraciones 31.7/23.8 (brecha oracional confirmada). Tests: 32 passed |
| Exp4 | ✅ (negativo) | 2026-08-21 | RAG+generativo (mt5-small, caché): NO supera híbrido (kch→es chrF 15.9 vs 31.7; es→kch 10.9 vs 23.8). Modelo genérico sin kichwa no usa el contexto (emite sentinel). Bloqueo: modelo adecuado requiere fine-tuning o descarga grande (NLLB excluido). Tests: 36 passed |
| Exp3 | ✅ (parcial) | 2026-08-21 | NLLB-600M zero-shot con quy_Latn (proxy; NLLB NO cubre kichwa ecuatoriano, documentado). kch→es peor que híbrido (chrF 23.0 vs 31.7); es→kch mejor numéricamente (chrF 39.0 vs 23.8) pero produce QUEICHUA AYACUCHANO (variedad equivocada, 0% exact). No usable. Tests: 39 passed |
| Exp5A | ✅ (viabilidad) | 2026-08-21 | 500 frases sintéticas controladas (provenance=sintetico; combos/plural/flexión/negación/interrogativa/caso/numeral; reglas con evidencia; 0 fuera de vocab, 0 contaminación con la eval). Incorporación al híbrido: SIN señal útil (kch→es 0 preds cambiadas; es→kch +0.87 chrF). Conclusión: arquitectura léxica no compone; sintéticos solo útiles vía modelo compositivo futuro. Tests: 45 passed |
| Exp6 | ✅ (NO-GO) | 2026-08-21 | LoRA NLLB-600M (r16/a32, fp16, 107 reales+500 sintéticas=1214 ejemplos). Test held-out 40: kch→es LoRA chrF 20.2 < híbrido 31.8 < zero-shot 25.5; es→kch LoRA 35.9 < zero-shot 39.5 > híbrido 27.2 (heredado del prior). Fidelidad: redujo ayacuchano (10%→0%) pero sin kichwa ecuatoriano correcto. Sin sobreajuste (train≤test). Bug corregido: get_peft_model comparte base en memoria (zero-shot inválido) → 2 cargas independientes + merge_and_unload. Tests: 50 passed |
| 12 (infra Caquiona) | ✅ | 2026-08-21 | Prioridad: híbrido simbólico como arquitectura base (motor intacto). Esquema de corpus Caquiona (schema.json + validación) y pipeline: ingest → overlay → RAG-augment → curva 10/25/50/100. Decisión Exp6 NO-GO documentada (docs/decision_exp6_nogo.md). Sin datos Caquiona aún; pipeline responde "sin datos". Tests: 58 passed |
| Exp7 | ✅ (NO escalar) | 2026-08-21 | 5.500 sintéticos controlados (5.000 nuevos + 500) con reglas P1-P7 documentadas (0 fuera de vocab, 0 contaminación con las 167). Componente compositivo char-seq2seq entrenado SOLO con sintéticos: kch→es chrF 19.1 < híbrido 31.7; es→kch chrF 27.8 (BLEU 0/exact 0) ≈ híbrido 23.8 sin mejora clara. Ensamble no ayuda. Sobreajuste kch→es: sintéticos 43.5 vs reales 19.1. Decisión: NO escalar sintéticos a 10k/20k. Tests: 62 passed |
| F8/11 | ✅ | 2026-08-21 | Motor de fidelidad (src/translate/fidelity.py): morfología completa + composición documentada + RAG participa en resolución + puntuación confianza/evidencia. Sobre 167 congeladas: kch→es chrF 31.7→34.3, es→kch 23.8→36.3; 99 corregidos vs 25 regresados; cobertura kch→es 82% tokens resueltos. Traza por token (traces.jsonl). Sin sintéticos/fine-tuning. Tests: 68 passed |
| F12 | ✅ | 2026-08-21 | Auditoría/mejora FidelityEngine: corregidas 11/25 regresiones (raíz -y/-na, -naya, -pay, construcciones -sha+niy/-y-ta+usha, preposiciones de caso, glosas limpias, RAG conservador). Resultado: kch→es chrF 39.1, es→kch 34.9; 121 corregidos vs 14 regresiones; 64% kch→es totalmente respaldadas; interfaz confianza/evidencia/método/unsupported; test de seguridad. Conclusión: motor conservador utilizable para consulta, NO traductor automático. Tests: 73 passed |
| F13 | ✅ | 2026-08-21 | Auditoría final: kch→es A7.8/B16.2/C13.2/D29.3/E33.5 (conserva significado 24%, +C 37%); es→kch E84.4% (no utilizable). Confianza NO predice corrección (banda alta: 33% A+B, 40% D). 14 regresiones→8 falsas/5 sin solución/1 comp. Sin patrón de sintaxis implementable (conjugar español no está respaldado). Recomendación: NO app traductora general; construir consulta asistida conservadora; es→kch requiere datos Caquiona. Tests: 73 passed |
| Build traductor | ✅ | 2026-08-21 | Cambio de objetivo: traductor funcional. Motor `src/translate/contextual.py` (ContextualTranslator): inferencia cuando falta evidencia (nunca se queda en unsupported), conjugación de persona/tiempo (mikuni→yo como, tushun→él baila), construcciones -sha+niy/-y-ta+usha/-naya/-pay, es→kch compone SOV + concordancia (yo como→ñuka mikuni, el niño come→wawa mikun). Endpoint /translate devuelve translation/direction/confidence/method/evidence/analysis/inferred. Overlay Caquiona con prioridad. provenance=kichwa_ecuador; inferred=true en salidas inferidas. Tests: 79 passed |
| Frontend | ✅ | 2026-08-21 | Interfaz React+Vite (`frontend/`): selector de dirección, textarea, Traducir, resultado con confidence/evidence/method/unsupported, responsive. Consume /translate. CORS configurable (CORS_ORIGINS) y URL backend vía VITE_BACKEND_URL + proxy de Vite. Verificado: build OK, proxy y CORS funcionando (mikuni→"yo como", CORS allow-origin). Tests: 79 passed |
| Consistencia | ✅ | 2026-08-21 | Tabla canónica bidireccional (`src/translate/canonical.py`): 966 equivalencias es->kch + 1896 kch->es; inversas por construcción → ida↔vuelta consistente (casa→wasi→casa). 173 inconsistencias ida->vuelta corregidas. Confianza reducida (0.6) en palabras ambiguas (844 es + 88 kch). Método "canonico" con prioridad. Tests: 81 passed |
| Caquiona principal | ✅ | 2026-08-21 | Corpus Runa Shimi de Caquiona como FUENTE PRINCIPAL: TXT `deepseek_jsonl_20260827_212b5c.txt` → 406 registros `data/caquinoa/glosses.jsonl` (provenance=caquiona, certeza alta/9 media, fuente+contexto+POS). Módulos `src/caquiona/{ingest_txt,knowledge}.py`. `ContextualTranslator` consulta Caquiona con PRIORIDAD ABSOLUTA (frase/oración→palabra, ambos sentidos); kichwa_ecuador queda como respaldo. Trazabilidad en `analysis.caquiona`. Tests: 88 passed |
| Reglas generativas | ✅ | 2026-08-21 | Capa de reglas deterministas `src/caquiona/rules.py` (evidencia atestiguada): números cardinales (31→kimsa chunka shuk, 154→patsak pichka chunka chusku, 2026→ishkay waranka ishkay chunka sukta; dígitos kch→es), ordinales (número+niki: trigésimo primero→kimsa chunka shukniki), plural -kuna (wasikuna→casas). Prioridad: literal > regla > kichwa_ecuador. Tests: 107 passed |
| Reglas gramaticales completas | ✅ | 2026-08-21 | Informe y producción de 4 bloques en `src/caquiona/rules.py`: (P1) casos -pi/-man/-manta/-wan/-pa/-pak/-ta/-kama/-rayku/-shina/-pura (wasipi→en casa, kamuta→libro, mayupi→en río; es→kch: en la casa→wasipi); (P2) interrogativas/negación -tak (PITAK→¿quién?, imatak→¿qué?, maypitak→¿dónde?), -chu pregunta sí/no, mana/ama…-chu (mana shamunchu→no viene, ama tushuychu→no bailes); (P3) conjugación verbal kch→es solo (presente killkanki→escribes, kallpan→corre, kani→soy; gerundio mikushpa→comiendo; subjuntivo mikuchun→que coma; imperativo mikuy→come, tushuychik→bailen; inclusivo pukllashun→vamos a jugar); (P4) enclíticos -mi (constatativo), -shi/-si (citativo: wawashi→dicen que niño), -cha (quizás), -ka, -lla, -pash, -rak, -ña. Decisiones: sh/s como variantes; conjugación solo kch→es. `CaquionaKnowledge.is_token` indexa tokens atestiguados; compatible_caquiona='validado' si sufijo+raíz atestiguados en Caquiona, 'referencia' si la morfología es de Yunga/RK (ej. -shka). Tests: 150 passed |

## 6. Dataset actual (corpus de referencia)
| Set | Entradas | Fuente | Uso |
|---|---|---|---|
| entries_kichwa_castellano.jsonl | 2030 | RK | Referencia/transferencia |
| entries_castellano_kichwa.jsonl | 2755 | RK | Referencia/transferencia |
| texto OCR ALKI (103 págs) | — | ALKI | Contexto/referencia |
| texto OCR Gramática (180 págs) | — | Yunga | Contexto/referencia |
| pairs_translation.jsonl | 6522 | RK | Pares alineados es↔kch |
| pairs_gloss.jsonl | 1965 | RK | Glosas definicionales (NO traducciones) |
| baseline (preds + metrics) | 320/307 | RK | Piso determinista evaluado (Fase 8) |
| híbrido (preds + metrics) | 320/307 | RK | Prototipo diccionario+morfología+RAG (Fase 10) |
| data/caquiona/ | vacío | — | Reservado para datos Yanakona validados (overlay) |
