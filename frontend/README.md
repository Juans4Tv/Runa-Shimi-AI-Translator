# Frontend React + Vite del traductor Kichwa (referencia)

Interfaz sencilla que consume `POST /translate` del backend.

## Requisitos
- Node >= 18 y npm.
- Backend corriendo en `http://localhost:8000` (ver `src/app/README.md`).

## Instalación
```bash
cd frontend
npm install
```

## Desarrollo (con proxy)
```bash
npm run dev            # sirve en http://localhost:5173
```
En dev, el frontend llama a rutas relativas (`/translate`, `/health`) que el
proxy de Vite reenvía al backend (`http://localhost:8000` por defecto).

Configuración:
- `VITE_BACKEND_URL`: URL del backend para llamadas directas (producción) o para
  cambiar el destino del proxy en dev. Ver `.env.example`.
- Backend CORS: `CORS_ORIGINS` (comma-separated) en el backend.

## Producción
```bash
npm run build          # genera frontend/dist
# Sirve dist con tu servidor y apunta VITE_BACKEND_URL al backend.
```

## Verificación de integración
Con backend en 8000 y `npm run dev` en 5173:
- `GET  http://localhost:5173/` → sirve la app.
- `POST http://localhost:5173/translate` → proxy al backend.
- `POST http://localhost:8000/translate` con `Origin: http://localhost:5173`
  → respuesta con `access-control-allow-origin`.
