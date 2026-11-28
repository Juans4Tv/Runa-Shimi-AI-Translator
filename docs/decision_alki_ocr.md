# Decisión: ALKI (OCR) no se estructura como pares de referencia

Fecha: 2026-08-21 · Estado: decisión documentada (Fase 4/5)

## Contexto
`diccionario-castellano-kichwa-alki.pdf` (103 págs, solo imagen) fue OCR con
EasyOCR (GPU). Confianza media 0.75; 1 página <0.6.

## Resultado del parseo best-effort
- 5338 registros brutos, pero con **contaminación por entrelazado de columnas**
  (una entrada contiene texto de la entrada adyacente de la otra columna).
- Solo 1530 registros con POS limpio.
- Ejemplo de ruido: `guisante (arveja). v alwish 11 . pushak exclusivamente de`.

## Decisión
1. **No** se genera dataset de pares desde el OCR de ALKI (evita contaminar el
   corpus de referencia con datos ruidosos).
2. El **texto OCR crudo por página** (`data/interim/alki_raw/`) se conserva como
   **referencia** para uso posterior (p. ej. contexto en RAG), nunca como par
   de entrenamiento.
3. Si en el futuro se necesita ALKI estructurado, será necesario **re-OCR con un
   motor/mejora superior** (p. ej. corrección de columnas, búsqueda de la versión
   digital, o revisión humana).

## Alternativas consideradas
- Re-OCR con Tesseract spa: no disponible (binario ausente); instalar es posible
  pero no garantiza mejor columna.
- Cloud OCR: mejoraría columnas y diacríticos, pero es pago y requiere aprobación.
- Anotación humana: costosa, no justificada para una fuente secundaria.

## Consecuencia para el plan
- El corpus de referencia queda formado por **RK estructurado** (2030 + 2755
  entradas limpias) + **texto crudo** de ALKI y Gramática como contexto.
- Fase 9 (corpus Caquiona) y la calidad lingüística siguen siendo el objetivo
  central; ALKI no es bloqueante.
