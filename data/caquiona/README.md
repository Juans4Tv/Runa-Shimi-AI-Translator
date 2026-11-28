# data/caquiona/ — Corpus Runa Shimi de Caquiona (provenance=caquiona)

**Fuente principal** del traductor. Contiene conocimiento de una persona conocedora
de Caquiona/Runa Shimi, extraído de PDFs (videos/diapositivas) con página.

## Estado
- `glosses.jsonl`: **406 registros** (397 certeza alta, 9 media) convertidos desde
  `deepseek_jsonl_20260827_212b5c.txt` (408 originales; 2 duplicados eliminados).
- Dirección: `kch_es` (Runa Shimi → español). La inversa (`es_kch`) se construye en
  memoria por `CaquionaKnowledge`.

## Formato (schema.json)
Cada línea JSONL:
```json
{"id":"caq-txt-0000","src":"wasi","tgt":"casa","direction":"kch_es",
 "provenance":"caquiona","pos":"sustantivo","meaning":"...","example":null,
 "source":"14_video 13 wasi.pdf, p.1","context":"casa","certainty":"alta",
 "confidence":"alta","clasificacion":4,"idioma_variedad":"Runa Shimi",
 "ortografia_original":"wasi","community":"Caquiona, Almaguer, Cauca",
 "validator":"persona conocedora de Caquiona/Runa Shimi ...",
 "consent":"aportado por el responsable del proyecto","notes":"equivalencia directa"}
```

## Campos
- `src` = Runa Shimi · `tgt` = español · `direction` = kch_es (o es_kch en futuro).
- `source`: PDF + página exacta (trazabilidad).
- `certainty`: `alta`/`media` (media cuando observaciones indican inferencia/ambigüedad).
- `pos`: categoría gramatical (sustantivo, verbo, frase, oración, número, ...).
- `meaning`, `example`, `context`, `notes` (observaciones/reglas), `ortografia_original`.

## Regenerar desde el TXT
```bash
python -m src.caquiona.ingest_txt --file deepseek_jsonl_20260827_212b5c.txt
```

## Prioridad en el traductor
El `ContextualTranslator` consulta `CaquionaKnowledge` con **prioridad absoluta**
(frase/oración completa → palabra), y cae a kichwa_ecuador solo cuando no hay
evidencia Caquiona. La salida con uso Caquiona lleva `provenance=caquiona`,
`compatible_caquiona=validado` y `analysis.caquiona` con las entradas+fuentes usadas.
