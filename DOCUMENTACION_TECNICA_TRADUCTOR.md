# DOCUMENTACIÓN TÉCNICA — Motor de Traducción Híbrido Kichwa ↔ Español

**Alcance:** núcleo lingüístico, arquitectura de datos y tubería de traducción del
traductor Runa Shimi/Caquiona ↔ Español. Documento orientado a integración en otros
sistemas. **No** cubre interfaz gráfica ni detalles de la aplicación web.

| Dato | Valor |
|---|---|
| Módulos clave | `src/translate/contextual.py`, `src/caquiona/rules.py`, `src/caquiona/knowledge.py`, `src/rag/retriever.py`, `src/caquiona/schema.py` |
| API HTTP | `POST /translate`, `POST /evidence`, `GET /health` (`src/app/main.py`) |
| Idiomas | kichwa (variedad Caquiona/Runa Shimi) ↔ español |
| Enfoque | Neuro-simbólico híbrido determinista (reglas + retrieval + red de seguridad) |

---

## 1. Resumen Ejecutivo y Arquitectura

### 1.1 Arquitectura Neuro-Simbólica Híbrida

El motor no es un modelo único de secuencia-a-secuencia sino un **pipeline de capas
ordenadas por prioridad de evidencia**. Cada capa intenta resolver la entrada completa;
si no puede, cede el turno a la siguiente:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  1. CAPA SIMBÓLICA CAQUIONA (prioridad absoluta)                             │
│     • Lookup literal: frase/oración → palabra (CaquionaKnowledge)            │
│     • Reglas algorítmicas (src/caquiona/rules.py + contextual.py):           │
│       ordinal, cardinal, interrogativo, negación, enclítico, caso, plural,   │
│       conjugación verbal, composición es→kch (SOV + concordancia)            │
├─────────────────────────────────────────────────────────────────────────────┤
│  2. CAPA LÉXICO-CANÓNICA Y MORFOLÓGICA (kichwa_ecuador)                      │
│     • Equivalencias canónicas bidireccionales (consistencia ida↔vuelta)      │
│     • Expresiones documentadas (headwords multi-palabra)                     │
│     • Segmentación morfológica (raíz + sufijos) y construcciones             │
│       documentadas (-sha + niy; -y-ta + usha; [ADJ NOM]; [NUM NOM])          │
├─────────────────────────────────────────────────────────────────────────────┤
│  3. CAPA RETRIEVAL (RAG)                                                     │
│     • Índice TF-IDF de n-gramas de caracteres (coseno, GPU/CPU) sobre        │
│       diccionario + morfología + páginas de gramática                        │
│     • Participa en la RESOLUCIÓN de tokens solo con coincidencia             │
│       conservadora (prefijo/superposición), no solo como evidencia           │
├─────────────────────────────────────────────────────────────────────────────┤
│  4. RED DE SEGURIDAD (FidelityEngine)                                        │
│     • Nunca deja la frase sin salida: inferencia contextual etiquetada       │
│     • Todo lo sintetizado se marca inferred=True                             │
│     • Los tokens sin evidencia se anotan en unsupported / analysis.tokens    │
│     • provenance/compatible_caquiona impiden afirmar inventos como Caquiona  │
└─────────────────────────────────────────────────────────────────────────────┘
```

Clases: `ContextualTranslator(FidelityEngine)` → `FidelityEngine(HybridTranslator)`.
La clase final (`ContextualTranslator`) es la que expone `translate_traced(text, direction)`
y la que consulta `CaquionaKnowledge` con prioridad absoluta.

### 1.2 Por qué supera al fine-tuning estándar (NLLB/LoRA)

En **lenguas de escasos recursos** (LRL), el corpus es demasiado pequeño para que un
fine-tuning genere generalización confiable. Este diseño resuelve las cuatro fallas
típicas del fine-tuning:

| Problema del fine-tuning (NLLB/LoRA) | Mitigación en el motor híbrido |
|---|---|
| **Escasez de datos**: requiere miles/millones de pares; aquí solo hay ~406 glosas reales Caquiona | Las reglas deterministas generan formas compuestas (casos, conjugación, números) con **evidencia atestiguada** sin necesidad de datos nuevos |
| **Falta de trazabilidad**: la salida es una caja negra | Cada salida expone `provenance`, `compatible_caquiona`, `method`, `evidence` y `analysis.caquiona.entradas` con la **fuente exacta** (PDF + página) |
| **Alucinación**: inventa equivalencias plausibles pero falsas | Red de seguridad: sin evidencia no se inventa; lo inferido se marca `inferred=True` y nunca se etiqueta como Caquiona (`compatible_caquiona='referencia'` o `provenance='kichwa_ecuador'`) |
| **Inconsistencia ida↔vuelta** | Capa canónica bidireccional y reglas simétricas (misma definición en `es→kch` que en `kch→es`) |

Otro beneficio operativo: el sistema es **auditable por humanos** (cada traducción indica
en qué registro del corpus o qué regla se basó), algo imposible con pesos de una red.

---

## 2. Prioridad y Fuentes de Datos (Data Provenance)

### 2.1 Jerarquía de evidencia

`caquiona (prioridad absoluta) → kichwa_ecuador (respaldo) → RAG`

```
frase/oración literal Caquiona  >  palabra literal Caquiona  >  regla generativa
Caquiona (tallo atestiguado)  >  overlay/rules Caquiona  >  canónico /
diccionario kichwa_ecuador  >  RAG  >  inferencia contextual (marcada)
```

- **`provenance = "caquiona"`**: la salida proviene de datos o reglas sobre tallos
  atestiguados en el corpus Caquiona. Es la única provenance que afirma conocimiento
  Caquiona; nunca se asigna a datos sintéticos.
- **`compatible_caquiona`** matiza *cuánto* de la morfología es Caquiona (ver §5):
  - `"validado"` — raíz y morfemas atestiguados en el corpus Caquiona.
  - `"referencia"` — la raíz es Caquiona pero el morfema (sufijo de tiempo, enclítico
    sin atestiguar, caso sin atestiguar) proviene de la referencia Yunga/RK
    (`kichwa_ecuador`). No se afirma validación Caquiona.
  - `"unknown"` — sin uso de conocimiento Caquiona (backup puro).
- **`provenance = "kichwa_ecuador"`**: respaldo sin afirmación sobre Caquiona.

### 2.2 Esquema CaquionaKnowledge

`CaquionaKnowledge` (`src/caquiona/knowledge.py`) carga `data/caquiona/glosses.jsonl`
y construye en memoria:

| Atributo | Tipo | Contenido |
|---|---|---|
| `records` | `list[dict]` | Registros crudos del corpus |
| `kch2es` | `dict[str, list[dict]]` | Índice Runa Shimi → entradas (src normalizado → lista) |
| `es2kch` | `dict[str, list[dict]]` | Índice inverso español → entradas (construido en memoria) |
| `sentences` | `dict[str, list[dict]]` | Frases/oraciones completas (tienen espacio en `src`) |
| `ambig_kch` / `ambig_es` | `dict[str, list[str]]` | Palabras con más de una equivalencia (desambiguación) |
| `rules` | `dict[str, list[str]]` | Reglas lingüísticas detectadas en observaciones (`notes`) |
| `tokens` | `set[str]` | Todo token kch atestiguado (base para las reglas generativas) |

La normalización previa a lookup: minúsculas + colapso de espacios (`CaquionaKnowledge.norm`).

#### `data/caquiona/glosses.jsonl` (corpus real, provenance = caquiona)

406 registros (397 certeza alta, 9 media), convertidos desde el TXT de conocimiento
vía `src/caquiona/ingest_txt.py` (dedupe por `(src, tgt, direction)`). Formato por línea:

```json
{"id": "caq-txt-0000", "src": "awaki puncha", "tgt": "lunes", "direction": "kch_es",
 "provenance": "caquiona", "pos": "sustantivo", "meaning": "día de la semana",
 "example": null, "source": "1_VIDEO 9 DIAS DE LA SEMANA Y LOS MESES (Video).pdf, p.3",
 "context": "días de la semana", "certainty": "alta", "confidence": "alta",
 "clasificacion": 4, "idioma_variedad": "Runa Shimi",
 "ortografia_original": "awaki puncha",
 "community": "Caquiona, Almaguer, Cauca",
 "validator": "persona conocedora de Caquiona/Runa Shimi (aportado por el responsable del proyecto)",
 "consent": "aportado por el responsable del proyecto", "notes": "equivalencia directa"}
```

Campos obligatorios (validados por `src/caquiona/schema.py::validate_record` y
`schema.json`): `id`, `src`, `tgt`, `direction` (`kch_es`|`es_kch`), `provenance`
(**debe ser `"caquiona"`**). Complementarios: `pos`, `meaning`, `example`, `source`
(PDF + página exacta, trazabilidad), `context`, `certainty`/`confidence`
(`alta`|`media`|`baja`), `clasificacion`, `idioma_variedad`, `ortografia_original`,
`community`, `validator`, `consent`, `notes` (observaciones → reglas).

#### `data/caquiona/_ingest_log.jsonl` (auditoría de ingesta)

Una línea por ejecución de la ingesta: `{archivo, origen, escritos, certeza, pos,
provenance}`. Última corrida: `origen: 408 → escritos: 406` (2 duplicados eliminados);
`pos` incluye sustantivo(184), verbo(53), número(36), frase(36), oración(25), etc.

> **Nota de integridad:** el archivo `community_slides.jsonl` mencionado en algunos
> formatos **no existe** en el repositorio actual. El corpus de diapositivas
> comunitarias se materializa únicamente en `glosses.jsonl` (con `source` apuntando a
> los PDFs de vídeo/diapositivas). Si tu sistema espera ese archivo, debe generarlo o
> consultar únicamente `glosses.jsonl`.

### 2.3 Fuentes de respaldo (kichwa_ecuador)

- `data/processed/clean/entries_kichwa_castellano.jsonl` y
  `data/processed/clean/entries_castellano_kichwa.jsonl` (diccionario limpio).
- Páginas de gramática con paradigmas: `data/interim/gramatica_raw/` (Yunga) y
  `data/interim/rk_raw/` (Runakuna Kawsaykapak) — usadas por el RAG y como referencia
  para morfemas no atestiguados en Caquiona (ver §4.4/CASO_SUFIJOS).

---

## 3. Pipeline de Traducción (Paso a Paso)

### 3.1 Flujo general

```
Entrada (text, direction)
  → 1. Normalización (norm: minúsculas + espacios colapsados)
  → 2. Coincidencia literal Caquiona (frase > palabra)
  → 3. Módulo de Reglas Algorítmicas (frase completa o por pieza)
  → 4. Desambiguación / morfología / construcciones / composición (backup kch_ec)
  → 5. RAG (resolución conservadora + evidencia)
  → 6. Red de seguridad (inferencia etiquetada; nunca salida vacía)
  → Salida trazable (provenance, compatible_caquiona, analysis, confidence)
```

### 3.2 kch → es (`translate_kch_es_traced`)

Orden exacto de intentos sobre la entrada normalizada `q`:

1. **Literal Caquiona** (`_caquiona_kch_es`):
   a. `CaquionaKnowledge.lookup_sentence(q)` → si hay frase/oración → método
      `caquiona_frase`.
   b. `lookup_kch(q)` → palabra → método `caquiona`.
   c. Si nada literal → `_caquiona_regla_kch_es(q)` (ver §4).
2. **Overlay Caquiona** `(q, 'kch_es')` → método `overlay` (confianza 1.0).
3. **Canónico** (`_canon_kch2es`), solo palabra simple → método `canonico`.
4. **Expresión documentada** (`k2c_head`), solo multi-palabra → método `expresion`.
5. **Tokenización + construcciones**: se divide por espacios y cada token se resuelve
   con `_resolve_kch_infer` (Caquiona → canónico/morfología verbal → RAG → inferencia).
   Antes de componer se intentan construcciones documentadas `_try_constructions`
   (`-sha + niy` desear/querer; `-y-ta + usha` poder): si cubren tokens, se imponen.
   Para token único verbal se naturaliza persona/tiempo (`_naturalize_verb`).
   Varios tokens sin verbo → composición `_compose_kch` (invertir [ADJ NOM],
   mismo orden [NUM NOM]).
6. **Finalización** `_finalize`: calcula `confidence` (media de confianzas por token),
   `%respaldado`, `evidence` (alta ≥ 0.9, media ≥ 0.7, baja) y propaga `analysis.caquiona`
   si algún token se resolvió como Caquiona (entonces `provenance=caquiona`,
   `compatible=validado`).

### 3.3 es → kch (`translate_es_kch_traced`)

1. **Literal Caquiona inverso** (`_caquiona_es_kch`): `lookup_es(q)` → palabra;
   si no, reglas generativas `_caquiona_regla_es_kch` (interrogativos → casos
   "prep(+art)+sust" → negación "no" → ordinal/cardinal).
2. **Overlay** `(q, 'es_kch')`.
3. **Canónico inverso** `_canon_es2kch` (palabra simple).
4. **Expresión documentada** `c2k_head` (multi-palabra).
5. **Tokenización + resolución** `_resolve_es_infer` (Caquiona inverso → canónico →
   diccionario → RAG → inferencia) con lematización de candidatos `_es_candidates`
   (plural/género/infinitivo verbal).
6. **Composición SOV + concordancia**: se detectan pronombre sujeto y verbo; se descartan
   palabras función (`SPANISH_FUNCTION`); orden `[sujeto] [otros] [verbo final]`; el verbo
   kichwa se deja sin infinitivo (`-na`/`-y`) y se le añade el sufijo de persona
   `PERSON_SUFFIX_KCH = [ni, nki, n, nchik, nkichik, nkuna]` según sujeto (yo→ni, tú→nki, …).
7. `inferred` = true si hubo resolución RAG/inferencia; `unsupported` lista los tokens
   no resueltos (excepto palabras función).

### 3.4 Normalización

`hybrid_mod.norm(text)`: `re.sub(r"\s+", " ", s.strip().lower())` — minúsculas y
colapso de whitespace, aplicada antes de todo lookup.

---

## 4. Motor de Reglas y Morfología Algorítmica (`src/caquiona/rules.py`)

Toda regla es **productiva pero conservadora**: dispara solo si el tallo está
atestiguado (`CaquionaKnowledge.is_token`) o si el patrón completo está documentado
(negación `mana/ama … -chu`). La evidencia textual de cada regla está en
`EVIDENCE` dentro del módulo.

### 4.1 Casos y posposiciones (sufijación nominal)

Tabla `CASO_SUFIJOS = [(sufijo, función, preposición_es, evidencia, atestiguado_en_Caquiona)]`
(ordenados por longitud desc para *longest match*):

| Sufijo | Función | Preposición ES | Atestiguado Caquiona (raíz o patrón) |
|---|---|---|---|
| `-kaman` | limitativo | hasta | ✅ `KAYA-KAMAN`, `CHISHI-KAMAN` |
| `-manta` | ablativo | desde | ✅ `PIKUNA-MANTA` |
| `-rayku` | causal | por | ❌ (RK p.23) |
| `-kama` | limitativo | hasta | ✅ |
| `-shina` | comparativo | como | ❌ (RK p.23) |
| `-pura` | recíproco | entre | ❌ (RK p.23) |
| `-pak` | dativo/benefactivo | para | ✅ `ñuka-pak`, `PIKUNA-PAK` |
| `-man` | alativo | hacia | ❌ (RK p.23: `Pakcha-man`) |
| `-wan` | instrumental/comitativo | con | ❌ (RK p.23) |
| `-pi` | locativo | en | ✅ `mayu-pi`, `ñan-pi` |
| `-pa` | genitivo/posesivo | de | ❌ (RK p.23) |
| `-ta` | acusativo/OD | _(sin prep.)_ | ✅ `kamu-ta` |

- **kch → es**: `detectar_caso(tok)` → `(sufijo, tallo)`; la capa traductora busca el
  tallo en Caquiona (`_caq_token_entry`) y emite `"<prep> <glosa>"` (sin preposición para
  acusativo `-ta`). Ej.: `wasipi → en casa`, `kamuta → libro`, `mayupi → en río`.
- **es → kch**: `parsear_caso_es("prep (+art) + sust")` usa `ES_PREP_TO_CASO`
  (`en→pi, hacia→man, hasta→kama, desde→manta, con→wan, para→pak, entre→pura,
  como→shina, por→rayku, de→pa`) e ignora artículos (`ES_DETS`). Ej.: `en la casa → wasipi`.
- `compatible_caquiona` se marca `validado` si el sufijo está atestiguado Caquiona,
  `referencia` si viene de RK.

### 4.2 Números y ordinales

- **Cardinales kch → es**: `kichwa_to_number(tokens)` parsea la estructura
  `[X hunu] [X waranka] [X patsak] [X chunka [unidad]] [unidad]` usando
  `KICHWA_DIGITS` (0–9: shuk…iskun) y bases (`chunka=10, patsak=100, waranka=1000, hunu=1e6`).
  La salida es en **dígitos** con separador de miles (`number_to_spanish`), p.ej.
  `kimsa chunka shuk → 31`, `ishkay waranka ishkay chunka sukta → 2,026`.
- **Cardinales es → kch**: `spanish_cardinal_to_int` (reconoce dígitos y cardinales
  españoles `unidad/decena/cien/ciento/mil/millón`, con "y") y `number_to_kichwa(n)`
  compone la forma atestiguada. Ej.: `31 → kimsa chunka shuk`.
- **Ordinales kch → es**: regla `número + niki` (`KICHWA_ORDINAL_SUFFIX`). El último token
  pierde `niki`, se parsea como cardinal y se expande a ordinal español estándar
  (`number_to_spanish_ordinal`): `chunka shukniki → décimo primero`,
  `kimsa chunka shukniki → trigésimo primero`.
- **Ordinales es → kch**: `spanish_ordinal_to_int` (apoya compuestos tipo
  "trigésimo primero") y `ordinal_to_kichwa(n)` = cardinal + `niki`.
- **Plural**: `-kuna` conservador — solo si el singular `tallo` está atestiguado y la
  forma completa NO es léxica; `spanish_plural` produce el plural español estándar
  (vocal → +s, consonante → +es, `z→ces`, `-ión→iones`). Ej.: `wasikuna → casas`.
- **Límite conocido**: cardinales compuestos españoles tipo "mil quinientos" o
  "doscientos" no se parsean (se recomendó entrada numérica o forma simple).

### 4.3 Conjugación verbal (kch → es)

Segmentación en `VERBO_PERSONA` (sufijo → índice español → etiqueta) y `TIEMPO_MARCA`:

| Sufijo persona | Índice | Persona |
|---|---|---|
| `-ni` | 0 | yo |
| `-nki` | 1 | tú |
| `-n` | 2 | él/ella |
| `-nchik` | 3 | nosotros |
| `-nkichik` | 4 | ustedes |
| `-nkuna` | 5 | ellos |

| Sufijo tiempo | Tiempo |
|---|---|
| `-rka-` | pasado (pretérito) |
| `-shka-` | pasado (imperfecto/perfecto) |
| `-sha` / `-nka` / `-shun` | futuro |

`_analizar_verbo(tok)` segmenta en este orden: condicional `…-man` → gerundio `-shpa` →
subordinador `-kpi`/`-kpi-ka` → subjuntivo `-chun`/`-chun-kuna` → imperativo inclusivo
`-shun`/`-shunchik` → imperativo cortés `-pay` → imperativo plural `-ychik` → imperativo
singular `-y` → indicativo **tiempo antes de persona** (p.ej. `-rka-ni`) → tiempo solo.
Post-proceso `marcar_causativo` quita `-chi-` (causativo) de la raíz.

| Modo / morfema | Sufijo | Ejemplo kch | Salida |
|---|---|---|---|
| presente | persona final | `killkanki` | escribes |
| pasado/imperfecto | `-rka/-shka` + persona | `armashkani` | (se) bañaba |
| futuro | `-sha/-nka/-shun` + persona | `pukllashun` | vamos a jugar |
| imperativo singular | `-y` | `mikuy` | come |
| imperativo plural | `-ychik` | `tushuychik` | bailen |
| imperativo inclusivo | `-shun` | `pukllashun` | vamos a {infinitivo} |
| imperativo cortés | `-pay` | `shamupay` | {imperativo} por favor |
| subjuntivo | `-chun` | `mikuchun` | que coma |
| gerundio | `-shpa` | `mikushpa` | comiendo |
| subordinador | `-kpi` | `shamukpi` | cuando/si {verbo} |
| condicional | `-man` | `mikuman` | {condicional} |
| causativo | `-chi-` | `mikuchini` | hago comer |

La naturalización al español usa `conjuga_es(infinitivo, persona, tiempo, modo)` con
tablas de irregulares (`SPANISH_PRESENTE_IRREG`, `IRREG_TIEMPOS` para ser/estar/ir/querer/
poder/…), reflexivos (`-se`, p.ej. `armana → bañarse`), participios y perfecto
(`haber` + participio). `_caq_conjugar` prioriza la raíz lingüística y coloca el token
crudo al final de candidatos para evitar colisiones léxicas (`kani` = morder vs `ka-ni` = soy).

**Compatibilidad**: si todos los morfemas pertenecen al conjunto atestiguado Caquiona
`{ni, nki, n, nchik, nkichik, nkuna, kuna, y, ychik, pay, chi}` → `validado`; cualquier
morfema de tiempo reflexivo (`rka/shka/sha/nka/shun`) → `referencia` (proviene de
Yunga/RK p.54-56). Solo dispara si el **tallo es atestiguado Caquiona** (nunca para
raíces genéricas kichwa_ecuador no presentes en el corpus Caquiona).

### 4.4 Interrogativas, negación y enclíticos

**Interrogativas** (`detectar_interrogativo`, `KICHWA_PREGUNTA`):
- Formas exactas atestiguadas (`PREGUNTA_EXACTA`): `pitak → ¿quién?`,
  `maytatak → ¿por dónde?`, `imatak → ¿qué?`, `maypitak → ¿dónde?`,
  `mashnatak → ¿cuánto?`, `pikunapak → ¿de quiénes?`, `pikunamanta → ¿por quiénes?`.
- Productivas: `base interrogativa + -tak` (`may+pachak`, …) y las bases
  `pi/ima/imata/may/maypi/mayta/maymanta/maykan/mashna/imashina/ima pacha/pikuna`.
- **es → kch**: `ES_PREGUNTA_TO_KCH` (`quién→pitak, qué→imatak, cuándo→?,
  dónde→maypitak, cuánto→mashnatak, de dónde→maymanta, …`).
- Pregunta sí/no: `sustantivo + -chu` → `¿{glosa}?` (`wasichu → ¿casa?`), solo si el
  tallo es Caquiona y la forma no es léxica.

**Negación** (estructura discontinua documentada RK p.34 / Yunga p.31):
- `mana … -chu` (indicativo): `mana shamunchu → no viene`; el núcleo intra-palabra se
  resuelve con `_caq_resolver_kch` (permite `loose=True` para el patrón productivo).
- `ama … -chu` (prohibitivo): el verbo interior se conjuga **subjuntivo 2ª/tú** →
  `ama tushuychu → no bailes`.
- es → kch: `no → mana`.

**Enclíticos de enfoque/validación** (`ENCLITICOS`, todos con evidencia RK p.30/RK p.34):

| Sufijo | Función | Salida es | Atestiguado Caquiona |
|---|---|---|---|
| `-mi` | constatativo | (sin marcador) | ✅ `Allin-mi kanchik` |
| `-shi` | citativo | «dicen que …» | ❌ (RK p.30) |
| `-si` | citativo (variante sh→s) | «dicen que …» | ✅ |
| `-cha` | conjetural | «quizás …» | ❌ |
| `-lla` | limitativo | «solamente/solo …» | ❌ |
| `-pash` | aditivo | «… también» | ❌ |
| `-rak` | continuativo | «… todavía» | ❌ |
| `-ña` | discontinuativo | «ya …» | ❌ |
| `-ka` | tópico | (sin marcador) | ❌ |

Ej.: `wawashi → dicen que niño`, `paycha → quizás él/ella`, `paypash → él/ella también`,
`paylla → solo él/ella`. `compatible` = `validado` solo para `-mi` y `-si`.

### 4.5 Reglas es → kch (resumen)

`_caquiona_regla_es_kch` en orden: interrogativos → casos (`prep + [art] + sust`)
con singularización/`z→c` para plurales → `no → mana` → ordinal → cardinal.

---

## 5. Trazabilidad y Métricas de Confianza (Fidelity Engine)

### 5.1 Campos de trazabilidad

| Campo | Valores | Significado |
|---|---|---|
| `provenance` | `caquiona` \| `kichwa_ecuador` | De qué conocimiento proviene la salida |
| `compatible_caquiona` | `validado` \| `referencia` \| `unknown` | Grado de confirmación del uso Caquiona |
| `method` | `caquiona_frase`, `caquiona`, `caquiona_regla`, `overlay`, `canonico`, `expresion`, `morfologia`, `composicion`, `lexico`, `rag`, `inferencia` | Capa que produjo la salida |
| `evidence` | `alta` \| `media` \| `baja` | `alta` si ≥90% tokens respaldados, `media` ≥70%, `baja` <70% |
| `confidence` | 0–1 | Media ponderada de confianza (literal Caquiona: 0.85 alta / 0.6 media; reglas: 0.55–0.85 según atestiguación) |
| `inferred` | bool | `true` si hubo inferencia contextual (nunca afirmada como dato real) |
| `unsupported` | `list[str]` | Tokens sin evidencia (device con la red de seguridad) |
| `porcentaje_respaldado` | 0–100 | % de tokens resueltos con evidencia |

### 5.2 Objeto `analysis.caquiona`

Presente cuando la salida usó conocimiento/regla Caquiona. Variantes:

- **Literal (frase o palabra)**:
  ```json
  {"usada": true, "entradas": [{"src": "...", "tgt": "...", "pos": "...",
    "meaning": "...", "context": "...", "source": "<PDF, p.N>",
    "certainty": "alta", "notes": "..."}]}
  ```
- **Generado por regla** (`caquiona_regla`) — incluye la regla, el entero `n` (si
  aplica a números), `compatible` y las entradas con **evidencia**, **tallo base**
  y **detalle**:
  ```json
  {"usada": true, "regla": "caso_pi", "n": null, "compatible": "validado",
   "entradas": [{"src": "wasipi", "tgt": "en casa", "regla": "caso_pi",
     "evidence": "sufijos de caso atestiguados (RK p.23 + corpus Caquiona: mayu-pi, ñan-pi, kamu-ta, kaya-kaman)",
     "notes": "generado por regla caso_pi (...)",
     "base": {"src": "wasi", "tgt": "casa", "source": "14_video 13 wasi.pdf, p.1"},
     "detalle": {"caso": "pi", "prep": "en"}}]}
  ```

  El subobjeto `base` es la **evidencia del tallo** (glosa Caquiona y su fuente exacta);
  `evidence` es la del morfema/regla. Ambos juntos constituyen la traza auditable.

Reglas y su `regla` canónica en `analysis.caquiona.regla`:
`ordinal`, `cardinal`, `interrogativo`, `negacion`, `enclitico_<sufijo>`,
`caso_<sufijo>`, `plural_kuna`, `conjugacion`.

### 5.3 Semántica de `compatible_caquiona` (regla generativa)

Sufijos/casos y enclíticos declarados con bandera `atestado` en las tablas de §4;
conjugación: si `morfemas ⊆ {ni,nki,n,nchik,nkichik,nkuna,kuna,y,ychik,pay,chi}` →
`validado`, si incluye morfemas de la referencia (`rka, shka, sha, nka, shun, man,
chun, kpi, shpa, …`) → `referencia`. La red de seguridad garantiza:
> **Un tallo no atestiguado en Caquiona nunca se presenta como Caquiona.** P.ej.
> `llamka-…` (raíz del diccionario general, no Caquiona) cae a `provenance=kichwa_ecuador`,
> mientras `arma-…` (atestiguado) se marca correctamente como Caquiona.

---

## 6. Guía de Integración API / SDK

### 6.1 Instancia por código (SDK)

```python
# desde la raíz del proyecto:
from contextual import ContextualTranslator   # src/translate
t = ContextualTranslator()                     # carga CaquionaKnowledge + índices una sola vez
r = t.translate_traced("wasipi", "kch_es")     # dict completo con traza interna
r = t.translate_traced("en la casa", "es_kch")
```

### 6.2 Endpoint `POST /translate` — contrato exacto

**Petición** (JSON):
```json
{
  "text": "wasipi",
  "direction": "kch_es",     // "kch_es" | "es_kch" (otro valor → HTTP 422)
  "k": 3                      // nº de evidencias RAG incluidas (0..10); opcional (default 3)
}
```
Restricciones: `text` 1–2000 caracteres (`min_length=1, max_length=2000`).

**Respuesta `200 OK`** (campos estables para integradores):
| Campo | Tipo | Descripción |
|---|---|---|
| `translation` | `str` | Traducción final |
| `direction` | `str` | Eco de la dirección solicitada |
| `confidence` | `float` | 0–1 |
| `method` | `str` | Capa ganadora (ver tabla §5.1) |
| `evidence` | `str` | `alta`/`media`/`baja` |
| `analysis` | `object` | `{tokens, reglas, unsupported, porcentaje_respaldado, caquiona}` |
| `inferred` | `bool` | true si hubo inferencia contextual |
| `compatible_caquiona` | `str` | `validado`/`referencia`/`unknown` |
| `provenance` | `str` | `caquiona`/`kichwa_ecuador` |
| `latency_ms` | `float` | Tiempo de resolución en milisegundos |

`analysis.caquiona` es `null` si la capa Caquiona no participó.

### 6.3 Ejemplo completo — `POST /translate {"text":"wasipi","direction":"kch_es"}`

```json
{
  "translation": "en casa",
  "direction": "kch_es",
  "confidence": 0.85,
  "method": "caquiona_regla",
  "evidence": "media",
  "analysis": {
    "tokens": [],
    "reglas": ["caso_pi"],
    "unsupported": [],
    "porcentaje_respaldado": 100.0,
    "caquiona": {
      "usada": true,
      "regla": "caso_pi",
      "n": null,
      "compatible": "validado",
      "entradas": [
        {
          "src": "wasipi",
          "tgt": "en casa",
          "regla": "caso_pi",
          "evidence": "sufijos de caso atestiguados (RK p.23 + corpus Caquiona: mayu-pi, ñan-pi, kamu-ta, kaya-kaman)",
          "notes": "generado por regla caso_pi (sufijos de caso atestiguados (RK p.23 + corpus Caquiona: mayu-pi, ñan-pi, kamu-ta, kaya-kaman))",
          "base": {
            "src": "wasi",
            "tgt": "casa",
            "source": "14_video 13 wasi.pdf, p.1"
          },
          "detalle": {
            "caso": "pi",
            "prep": "en"
          }
        }
      ]
    }
  },
  "inferred": false,
  "compatible_caquiona": "validado",
  "provenance": "caquiona",
  "latency_ms": 1.2
}
```

Otros ejemplos reales verificados:

| Entrada/dirección | `translation` | `method` | `regla` | `compatible` |
|---|---|---|---|---|
| `mana shamunchu` / kch_es | no viene | `caquiona_regla` | `negacion` | `validado` |
| `maypitak` / kch_es | ¿dónde? | `caquiona_regla` | `interrogativo` | `validado` |
| `31` / es_kch | kimsa chunka shuk | `caquiona_regla` | `cardinal` | `validado` |
| `en la casa` / es_kch | wasipi | `caquiona_regla` | `caso_pi` | `validado` |
| `killkanki` / kch_es | escribes | `caquiona_regla` | `conjugacion` | `validado` |
| `armashkani` / kch_es | (me) bañaba | `caquiona_regla` | `conjugacion` | `referencia` |
| `llamkarkani` / kch_es | (backup) | `morfologia` | — | `unknown` |

### 6.4 Endpoints auxiliares

- `POST /evidence {"query": str, "k": int(1..20)}` → `{"query": …, "hits": [{doc_id,
  kind, headword, text, score}]}` — RAG puro, útil para AUDITORÍA externa de la evidencia.
- `GET /health` → `{status, device, indices{k2c_head, c2k_head, pairs_es2kch,
  pairs_kch2es}, caquiona_overlay, version}`.

### 6.5 Notas operativas para integradores

- **Determinismo**: sin RAG, el mismo input produce el mismo output (reglas y lookups
  deterministas). El RAG es necesario solo para palabras fuera de diccionarios.
- **Concurrencia / carga**: los índices se cargan una sola vez (lazy, con `threading.Lock`);
  el servidor es stateless después del arranque.
- **Reproducibilidad del índice RAG**: `retriever.load()` verifica que el número de
  documentos del `index.pkl` coincide con el actual; si cambió los datos, reconstruir con
  `python -m src.rag.retriever`.
- **Ciclo de datos**: añadir glosas reales a `data/caquiona/glosses.jsonl` (formato §2.2)
  amplía la capa literal y la base de tallos para todas las reglas. No añadir datos
  sintéticos marcados como Caquiona (nunca se etiquetan como tales).
- **Pruebas**: `python -m pytest src/tests/ -q` (150 pruebas: reglas, contextual,
  fidelity, E2E, RAG).

### 6.6 Diccionario del usuario (MongoDB) — fuente prioritaria (IMPLEMENTADO 2026-09-01)

El motor se integra con un **diccionario personalizado** persistido en MongoDB (BD
`fcunicauca`, colección `dictionary`) y lo usa como **fuente prioritaria en ambas
direcciones**, con caché en memoria e **invalidación sin reiniciar** el proceso.

- **Entrada:** `{source: Español, target: Runa Shimi, type: tipo de palabra}`.
- **URI:** `DICT_MONGO_URI` (default `mongodb://127.0.0.1:27017/fcunicauca`).
- **Lookups:**
  - `es→kch`: directo por `source` (Español) → `target`.
  - `kch→es`: índice invertido por `target` (Runa Shimi) → `source`.
- **Prioridad de resolución completa** (mayor a menor):
  `Caquiona → diccionario del usuario → overlay → canónico → diccionario interno →
  morfología → RAG → inferencia`.
- **Invalidación:** se recarga al `/dictionary/import` y al `DELETE /dictionary/{id}`
  (sin reiniciar el proceso); carga inicial en el arranque.
- **Implementación:**
  - `contextual.py`: `set_user_dict`, `_user_es2kch`, `_user_kch2es`, lookups al inicio de
    `_resolve_es_infer`/`_resolve_kch_infer` y de `translate_*_traced`; `_finalize` reconoce
    `method=dict_personalizado` y `provenance=user_dictionary`.
  - `main.py`: `_get_user_dict_entries`, `_refresh_user_dict`, `_ensure_user_dict_loaded`.
- **Verificado en vivo:** importar `computador→yupana` cambia `/translate` en el acto
  (antes daba `paktachishka`); `DELETE` revierte sin reiniciar.

> ⚠️ El diccionario del usuario es una fuente **funcionalmente distinta** del diccionario
> interno (`data/processed/clean/`), que se carga al arranque y no es editable. El diccionario
> Mongo añade/antepone entradas sin modificar los datos del motor.