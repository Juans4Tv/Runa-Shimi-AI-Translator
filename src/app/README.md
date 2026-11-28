# Interfaz / API del traductor (Caquiona/Runa Shimi principal)

Fuente principal: corpus Runa Shimi de Caquiona (`data/caquiona/glosses.jsonl`,
provenance=caquiona). Kichwa ecuatoriano queda como respaldo. Los datos sintéticos
solo como apoyo compositivo, con prioridad inferior.

## API REST (FastAPI)
```bash
python -m uvicorn src.app.main:app --host 0.0.0.0 --port 8000
```
Endpoints:
- `GET  /health` — estado, dispositivo (cuda/cpu), tamaños de índices.
- `POST /translate` — `{"text": "...", "direction": "kch_es|es_kch"}`.
- `POST /evidence` — `{"query": "...", "k": 5}` (RAG).

## Campos de respuesta de /translate
`translation`, `direction`, `confidence`, `method`, `evidence`, `inferred`,
`provenance` (caquiona | kichwa_ecuador), `compatible_caquiona`,
`analysis` (tokens, reglas, unsupported, porcentaje_respaldado, `caquiona` con
las entradas y fuentes Caquiona usadas).

## CLI
```bash
python -m src.app.cli "Kan kamuta killkanki" kch_es --json
python -m src.app.cli "lunes" es_kch --json
```

## Pruebas end-to-end
```bash
python -m pytest src/tests/test_e2e.py src/tests/test_caquiona_integration.py -q
```
