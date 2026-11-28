# Gobernanza de datos y procedencia

Fecha: 2026-08-21 · Autor: pipeline del proyecto · Estado: aprobado (decisión del responsable)

## 1. Variedad objetivo
- **Yanakona de Caquiona** (resguardo de Caquiona, Almaguer, Cauca, Colombia).
- **No** se llama "traductor Inga" ni se asume que Caquiona sea Inga.
- La ortografía Yanakona de Caquiona está **por confirmar**; no se copia de Inga ni de kichwa ecuatoriano sin evidencia.

## 2. Rol de los documentos del proyecto
| Documento | Rol |
|---|---|
| RK_diccionario_kichwa_castellano.pdf | Referencia/transferencia (kichwa ecuatoriano) |
| diccionario-castellano-kichwa-alki.pdf | Referencia/transferencia (kichwa ecuatoriano) |
| Gramatica-kichwa-Raul-Yunga.pdf | Referencia (kichwa ecuatoriano) |

## 3. Taxonomía de procedencia
| Categoría | Prioridad | Uso |
|---|---|---|
| `caquiona` | Máxima | Ground truth, evaluación, entrenamiento |
| `yanacona` | Alta | Variedad objetivo ampliada (con etiqueta de comunidad) |
| `inga` | Baja | Solo comparativo |
| `kichwa_ecuador` | Media | Referencia/transferencia, con provincia |
| `otras_variantes` | Baja | Referencia comparativa |
| `bibliografia_externa` | Informativa | Con cita; nunca dato de entrenamiento sin aprobación |
| `sintetico` | Excluida de eval | Nunca como dato humano real |

## 4. Reglas de hierro
1. Todo registro lleva `provenance` + `source` + `variant`.
2. Ningún rasgo de Inga o kichwa ecuatoriano se asume automáticamente como Yanakona de Caquiona.
3. Los datos sintéticos se etiquetan y se excluyen de evaluación y de cualquier uso como verdad humana.
4. Información de Internet solo como `bibliografia_externa` con cita.
5. El Diccionario Inga 1997 (Tandioy/Levinsohn) se usa **solo comparativamente**, respetando su copyright.

## 5. Brechas conocidas
- **No existe corpus lingüístico de Caquiona en el proyecto** (pendiente: Fase 9, recopilación comunitaria).
- **Ortografía objetivo**: pendiente de confirmar con evidencia comunitaria.
