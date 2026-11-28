# Historias de Usuario (XP) — trazabilidad a RF/RNF/CU

> **Advertencia de verificación.** Se buscó el catálogo **RF 01–05, RNF 01–04 y CU 01–07** en
> todo el repositorio y **no se encontró** (no hay documento de requisitos en el árbol del
> proyecto). Comando: `grep -rniE "RF[ -]?0?[1-5]|RNF[ -]?0?[1-4]|CU[ -]?0?[1-7]"` sobre el
> workspace → sin coincidencias de catálogo.
> Por tanto, los identificadores oficiales quedan como **[REQUIERE AUTOR]**. Las historias de
> abajo se derivan **estrictamente de funcionalidades implementadas** (endpoint/archivo real); no
> se inventaron requisitos. El autor debe sustituir los IDs propuestos por los de su documento.

## Mapeo propuesto (capacidad implementada → RF/CU)

| ID propuesto | Capacidad implementada | Evidencia real (endpoint / archivo) | RF/CU oficial |
|---|---|---|---|
| H-01 | Login de estudiante | `POST /api/loginEstudiante` (`authE/authE_routes.js`) | [REQUIERE AUTOR] |
| H-02 | Login de docente / administrador | `POST /api/loginDocente`, `/api/loginAdmin` (`authD`, `authAdmin`) | [REQUIERE AUTOR] |
| H-03 | Crear actividad didáctica | `POST /api/createActivity` (`activities/activities_routes.js`) | [REQUIERE AUTOR] |
| H-04 | Consultar taller en PDF | `Workshop.jsx` + `GET /repositorio/<archivo>` | [REQUIERE AUTOR] |
| H-05 | Traducir Runa Shimi ↔ Español | `POST /traductor/translate` (`src/app/main.py:189`) | [REQUIERE AUTOR] |
| H-06 | Auditar la evidencia de una traducción | `POST /traductor/evidence` (`src/app/main.py:221`) | [REQUIERE AUTOR] |
| H-07 | Importar diccionario del usuario | `POST /traductor/dictionary/import` (`src/app/main.py:252`) | [REQUIERE AUTOR] |
| H-08 | Eliminar entrada del diccionario | `DELETE /traductor/dictionary/{id}` (`src/app/main.py:301`) | [REQUIERE AUTOR] |
| H-09 | Registrar progreso del estudiante | `POST /api/createEventos` (`eventos/eventos_routes.js`) | [REQUIERE AUTOR] |
| H-10 | Consultar métricas del estudiante | `POST /api/generateMetrica`, `GET /api/loadAllEventoForAngular` | [REQUIERE AUTOR] |
| H-11 | Resolver dudas (FAQ) | CRUD `dudas` (`dudas/dudas_routes.js`) | [REQUIERE AUTOR] |
| H-12 | Gestionar contenido REA | CRUD `contentREA` + `POST /subir` | [REQUIERE AUTOR] |
| H-13 | Trazabilidad de la traducción (RNF) | campos `provenance`, `compatible_caquiona`, `evidence`, `confidence` (`DOCUMENTACION_TECNICA_TRADUCTOR.md` §5) | [REQUIERE AUTOR] |
| H-14 | Funcionamiento offline (RNF) | `offline_diagnostico.md` → **PARCIAL** | [REQUIERE AUTOR] |
| H-15 | Desempeño/latencia (RNF) | `metricas_desempeno*.csv` | [REQUIERE AUTOR] |
| H-16 | Seguridad de credenciales/JWT (RNF) | `ARQUITECTURA.md` §7.2 (contraseñas en texto plano, JWT no verificado) | [REQUIERE AUTOR] |

---

## H-01 — Inicio de sesión del estudiante
**Como** estudiante, **quiero** iniciar sesión con mi correo y contraseña, **para** acceder a mis
cursos y actividades.
- **Criterios de aceptación:** (1) credenciales válidas → retorna los datos del estudiante;
  (2) credenciales inválidas → respuesta de error; (3) no requiere JWT para las rutas de estudiante.
- **Trazabilidad:** `POST /api/loginEstudiante` (`authE/authE_routes.js`); RF/CU **[REQUIERE AUTOR]**.

## H-02 — Inicio de sesión del docente/administrador
**Como** docente o administrador, **quiero** autenticarme, **para** gestionar contenidos y usuarios.
- **Criterios:** credenciales válidas → JWT con expiración de 24 h; inválidas → error.
- **Trazabilidad:** `POST /api/loginDocente`, `/api/loginAdmin`; JWT 24 h (`ARQUITECTURA.md` §3.1).
  **Hallazgo:** el JWT se genera pero **no se verifica** en las rutas (`ARQUITECTURA.md` §7.2).
  RF/CU **[REQUIERE AUTOR]**.

## H-03 — Crear una actividad didáctica
**Como** docente, **quiero** crear una actividad con video, documento, taller, quizz y examen,
**para** asignarla a mis estudiantes.
- **Criterios:** `createActivity` persiste la actividad con sus secciones; los archivos se suben a
  `/repositorio`; la actividad queda disponible para el estudiante.
- **Trazabilidad:** `POST /api/createActivity` (`activities/activities_routes.js`).
  RF/CU **[REQUIERE AUTOR]**.

## H-04 — Consultar el taller en PDF
**Como** estudiante, **quiero** abrir el PDF del taller de una actividad, **para** realizar la
actividad asignada.
- **Criterios:** el visor resuelve la URL del taller y la sirve; si no está disponible muestra
  «El PDF de esta actividad no está disponible».
- **Trazabilidad:** `SmartFC-Estudiantes/src/components/Workshop.jsx`; `GET /repositorio/<archivo>`.
  RF/CU **[REQUIERE AUTOR]**.

## H-05 — Traducir texto Runa Shimi ↔ Español
**Como** usuario, **quiero** traducir texto en ambas direcciones, **para** comprender y producir
Runa Shimi.
- **Criterios:** `direction ∈ {kch_es, es_kch}`; texto 1–2000 caracteres; respuesta con
  `translation`, `confidence`, `method`, `evidence`, `provenance`; dirección inválida → **HTTP 422**.
- **Trazabilidad:** `POST /traductor/translate` (`src/app/main.py:189`); contrato en
  `DOCUMENTACION_TECNICA_TRADUCTOR.md` §6.2. RF/CU **[REQUIERE AUTOR]**.

## H-06 — Auditar la evidencia de una traducción
**Como** evaluador/docente, **quiero** ver la fuente y la confianza de una traducción, **para**
verificar su validez.
- **Criterios:** `/evidence` retorna `hits` con `doc_id`, `kind`, `headword`, `text`, `score`.
- **Trazabilidad:** `POST /traductor/evidence` (`src/app/main.py:221`). RF/CU **[REQUIERE AUTOR]**.

## H-07 — Importar el diccionario del usuario
**Como** docente, **quiero** importar un diccionario (Excel) de equivalencias, **para** ampliar el
léxico del traductor.
- **Criterios:** mismo `source`+`target` → duplicada (se omite); `source` existe con otro `target`
  → actualiza; `source` nuevo → inserta; retorna `{insertadas, actualizadas, duplicadas, total}`.
- **Trazabilidad:** `POST /traductor/dictionary/import` (`src/app/main.py:252`); reglas en
  `ARQUITECTURA.md` §6.4. RF/CU **[REQUIERE AUTOR]**.

## H-08 — Eliminar una entrada del diccionario
**Como** docente, **quiero** eliminar una entrada, **para** corregir el diccionario.
- **Criterios:** `DELETE` elimina por `id` y refresca la caché del motor sin reiniciar.
- **Trazabilidad:** `DELETE /traductor/dictionary/{entry_id}` (`src/app/main.py:301`).
  RF/CU **[REQUIERE AUTOR]**.

## H-09 — Registrar progreso del estudiante
**Como** estudiante, **quiero** que mi avance se registre automáticamente, **para** que el docente
pueda hacer seguimiento.
- **Criterios:** se registran eventos de inicio, video, descarga, respuesta; `createEventos`
  persiste `id_estudiante`, `id_actividad` y checks.
- **Trazabilidad:** `POST /api/createEventos` (`eventos/eventos_routes.js`). RF/CU **[REQUIERE AUTOR]**.

## H-10 — Consultar métricas
**Como** docente, **quiero** ver métricas de progreso por estudiante, **para** evaluar el avance.
- **Criterios:** `generateMetrica` y `loadAllEventoForAngular` agregan eventos por estudiante/actividad.
- **Trazabilidad:** `eventos/eventos_routes.js`. RF/CU **[REQUIERE AUTOR]**.

## H-11 — Resolver dudas
**Como** docente, **quiero** responder las dudas de los estudiantes, **para** acompañar el aprendizaje.
- **Criterios:** crear/listar/responder/eliminar dudas.
- **Trazabilidad:** `dudas/dudas_routes.js`. RF/CU **[REQUIERE AUTOR]**.

## H-12 — Gestionar contenido REA
**Como** docente, **quiero** subir y administrar recursos educativos abiertos, **para** reutilizarlos.
- **Criterios:** CRUD de contenidos con `urlrepositorio`; subida multipart a `/repositorio`.
- **Trazabilidad:** `contentREA/content_routes.js`; `POST /subir`. RF/CU **[REQUIERE AUTOR]**.

## H-13 — Trazabilidad de la traducción (RNF)
**Como** evaluador, **quiero** que cada traducción indique su procedencia y confianza, **para**
auditarla.
- **Criterios:** respuesta incluye `provenance`, `compatible_caquiona`, `method`, `evidence`,
  `confidence`, `inferred`, `unsupported`, `analysis.caquiona`.
- **Trazabilidad:** `DOCUMENTACION_TECNICA_TRADUCTOR.md` §5; `_finalize` en `fidelity.py`.
  RF/CU **[REQUIERE AUTOR]**.

## H-14 — Funcionamiento offline (RNF)
**Como** institución, **quiero** que el sistema funcione sin internet, **para** operar en zonas
sin conectividad.
- **Criterios:** **[NO CUMPLE / PARCIAL]** — el motor es local, pero la plataforma requiere HTTP
  al servidor (ver `offline_diagnostico.md`).
- **Trazabilidad:** `offline_diagnostico.md`. RNF oficial **[REQUIERE AUTOR]**.

## H-15 — Desempeño del motor (RNF)
**Como** usuario, **quiero** respuestas rápidas, **para** no interrumpir la consulta.
- **Criterios medidos:** motor mediana 0.10 ms / p95 1065.10 ms (split RK);
  HTTP mediana 45.60 ms / p95 1112.48 ms (ver `metricas_desempeno_rk.csv`).
- **Trazabilidad:** [GENERADO]. RNF oficial **[REQUIERE AUTOR]**.

## H-16 — Seguridad de credenciales (RNF)
**Como** institución, **quiero** que las credenciales estén protegidas, **para** evitar accesos
indebidos.
- **Estado real:** contraseñas en **texto plano** y JWT **no verificado** (`ARQUITECTURA.md` §7.2).
  → **[NO CUMPLE]** en la versión actual.
- **Trazabilidad:** `ARQUITECTURA.md` §7.2. RNF oficial **[REQUIERE AUTOR]**.

---

> **Acción del autor:** reemplazar «[REQUIERE AUTOR]» por los IDs oficiales de RF/RNF/CU y
> confirmar/ajustar los criterios de aceptación con el documento de requisitos (que no está en el
> repositorio).
