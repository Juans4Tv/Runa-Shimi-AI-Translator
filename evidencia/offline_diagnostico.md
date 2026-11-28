# Diagnóstico de funcionamiento offline — RNF 02

> **Método:** inspección de código + ejecución de búsquedas. No se modificó el motor.
> **Fecha:** 2026-11-17
> **Alcance:** determinar si SMARTFC (app del estudiante, panel del profesor y motor de
> traducción) funciona 100 % sin red o depende de HTTP a un servidor con IP pública.

## Veredicto

**PARCIAL.**

- El **motor de traducción** (corpus + reglas + índice TF-IDF) es **autocontenido y no realiza
  llamadas externas**: una vez desplegado, traduce sin acceso a internet. → *offline-capable*.
- La **plataforma SMARTFC** (React/Angular + backend Node) es **cliente–servidor** y **requiere
  conectividad HTTP** con el servidor `45.231.184.246:3000`. → **no es offline de extremo a extremo**.

Si el RNF 02 exige que la **aplicación completa** funcione sin red, el veredicto es **NO CUMPLE**.
Si exige que el **motor lingüístico** no dependa de servicios externos/nube, es **CUMPLE**.
La lectura técnicamente correcta es **PARCIAL** (motor local, plataforma en línea).

## Evidencia — componentes remotos (la app depende de red)

| # | Evidencia | Archivo:línea | Tipo |
|---|---|---|---|
| 1 | URL base **hardcodeada** con IP pública | `SmartFC-EstudiantesOri/SmartFC-Estudiantes/src/config.js:1` → `DEFAULT_BASE_URL = 'http://45.231.184.246:3000'` | [EXISTENTE] |
| 2 | El módulo traductor usa ruta relativa al servidor | `SmartFC-EstudiantesOri/SmartFC-Estudiantes/src/components/Translator/data.js:1` → `API_URL = "/traductor"` | [EXISTENTE] |
| 3 | Llamada HTTP al traductor | `.../src/components/Translator/Translator.jsx:112` → `fetch(`${API_URL}/translate`, ...)` | [EXISTENTE] |
| 4 | Llamada HTTP al traductor (componente) | `.../src/components/Translator/components/Traductor.jsx:35` → `fetch(`${API_URL}/translate`, ...)` | [EXISTENTE] |
| 5 | 42 archivos del frontend estudiantil usan `axios`/`fetch`/`getBaseUrl` | `grep -rlE "axios\(|fetch\(|http://|https://|getBaseUrl" src \| wc -l` → `42` | [EXISTENTE] |
| 6 | URL base del panel del profesor también hardcodeada | `SMARTFC-Frontend-profesor/src/app/services/api-config.ts:1` → `DEFAULT_API_URL = 'http://45.231.184.246:3000'` | [EXISTENTE] |
| 7 | Llamadas HTTP del panel | `SMARTFC-Frontend-profesor/src/app/services/auth-admin.service.ts:81` → `this.httpClient.get(`${getApiUrl()}/prueba`)` | [EXISTENTE] |
| 8 | Backend Node expone API y estáticos en `0.0.0.0:3000` | `/home/fcserver/server.js` (`app.listen(3000,'0.0.0.0',...)`) | [EXISTENTE] |
| 9 | Proxy HTTP interno hacia FastAPI | `/home/fcserver/server.js` → `app.use('/traductor/*', proxyTraductor)` (reescribe a `127.0.0.1:8000`) | [EXISTENTE] |

## Evidencia — componentes locales (no requieren internet)

| # | Evidencia | Fuente | Tipo |
|---|---|---|---|
| 1 | El motor no hace llamadas de red externas | `grep -rnE "requests\.(get|post)|urllib\.request|httpx|aiohttp|socket\." TranslateOpen/src --include=*.py` → **sin resultados** | [EXISTENTE] |
| 2 | Corpus Caquiona local | `TranslateOpen/data/caquiona/glosses.jsonl` → **406 registros** | [EXISTENTE] |
| 3 | Índice de recuperación local | `TranslateOpen/src/rag/retriever.py:123` → `TfidfVectorizer(analyzer="char_wb", ngram_range=(2,4), sublinear_tf=True)` | [EXISTENTE] |
| 4 | Reglas y morfología locales | `TranslateOpen/src/caquiona/rules.py`, `src/analyzer/morphology.py` | [EXISTENTE] |
| 5 | Diccionario del usuario local (MongoDB del servidor) | `contextual.py` (`set_user_dict`) + `main.py` (`DICT_MONGO_URI`, por defecto `mongodb://127.0.0.1:27017/fcunicauca`) | [EXISTENTE] |

> **Nota:** el motor escucha solo en **loopback** (`127.0.0.1:8000`) y se consume a través del
> proxy del Node; por eso el motor es local, pero el cliente igual necesita red para llegar al proxy.

## App móvil

No se encontró un cliente móvil nativo en el repositorio. El frontend de estudiante es una **web
responsive** (React). El backend incluye variantes de endpoints `*Movil`, pero no hay app móvil
en el árbol del proyecto. → **[NO VERIFICABLE]** para una app móvil; **[EXISTENTE]** para la web.

## Redacción neutral para unificar afirmaciones contradictorias

> El motor de traducción es local y no depende de servicios externos: el corpus, las reglas y el
> índice TF-IDF se cargan en el servidor y no realizan llamadas a internet. Sin embargo, SMARTFC es
> una plataforma cliente–servidor: la app del estudiante y el panel del profesor requieren
> conectividad HTTP con el servidor (`45.231.184.246:3000`). Por tanto, el sistema **no es offline
> de extremo a extremo**; es correcto afirmar que el **motor es offline-capable**, pero no que la
> **plataforma funcione sin red**.

## Acción pendiente del autor

1. Decidir la interpretación del RNF 02: ¿«motor sin dependencias de nube» o «app usable sin red»?
2. Si se exige app offline, marcar el requisito como **NO CUMPLIDO** (o replantearlo).
3. Sustituir en Cap. 6.3.4, 6.4, 6.5, 7.1 y 7.2 cualquier afirmación de «offline total» por la
   redacción neutral de arriba.
