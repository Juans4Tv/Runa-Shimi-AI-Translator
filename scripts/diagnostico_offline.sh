#!/usr/bin/env bash
# Diagnóstico offline (RNF 02): localiza dependencias de red en los frontends y verifica
# que el motor no tenga llamadas externas. Solo lectura (no modifica código).
set -u
ROOT="${1:-$(cd "$(dirname "$0")/.." && pwd)}"
WS="$(cd "$ROOT/.." && pwd)"

echo "== 1) URL base hardcodeada en React =="
grep -n "DEFAULT_BASE_URL\|http://\|https://" "$WS/SmartFC-EstudiantesOri/SmartFC-Estudiantes/src/config.js" 2>/dev/null

echo
echo "== 2) API del traductor (React) =="
grep -rn "API_URL" "$WS/SmartFC-EstudiantesOri/SmartFC-Estudiantes/src/components/Translator" 2>/dev/null | head

echo
echo "== 3) Conteo de archivos con llamadas de red (React) =="
grep -rlE "axios\(|fetch\(|http://|https://|getBaseUrl" \
  "$WS/SmartFC-EstudiantesOri/SmartFC-Estudiantes/src" 2>/dev/null | wc -l

echo
echo "== 4) URL base del panel del profesor (Angular) =="
grep -n "DEFAULT_API_URL\|http://\|https://" "$WS/SMARTFC-Frontend-profesor/src/app/services/api-config.ts" 2>/dev/null
grep -rn "httpClient\.\(get\|post\|put\|delete\)" "$WS/SMARTFC-Frontend-profesor/src/app/services" 2>/dev/null | head

echo
echo "== 5) Motor: llamadas de red externas (debe salir vacío) =="
grep -rnE "requests\.(get|post)|urllib\.request|httpx|aiohttp|socket\." "$ROOT/src" --include="*.py" 2>/dev/null | grep -v "/tests/"

echo
echo "== 6) Procesos/endpoints esperados (informativo) =="
echo "  Node/Express: 0.0.0.0:3000 (API + proxy /traductor/* + estáticos)"
echo "  FastAPI/uvicorn: 127.0.0.1:8000 (solo loopback)"
