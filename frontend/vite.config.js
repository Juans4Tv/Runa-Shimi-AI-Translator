import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// URL del backend usada por el proxy de desarrollo.
// Se puede sobrescribir con la variable de entorno VITE_BACKEND_URL.
const backendUrl = process.env.VITE_BACKEND_URL || 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: true,
    proxy: {
      '/translate': { target: backendUrl, changeOrigin: true },
      '/health': { target: backendUrl, changeOrigin: true },
      '/evidence': { target: backendUrl, changeOrigin: true },
    },
  },
  build: {
    outDir: 'dist',
  },
})
