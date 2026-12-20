import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// В dev запросы к API идут через прокси на backend (make api, порт 8080): CORS не нужен.
const API_TARGET = process.env.API_TARGET ?? 'http://localhost:8080'

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: {
      '/api': { target: API_TARGET, changeOrigin: true },
      '/health': { target: API_TARGET, changeOrigin: true },
    },
  },
})
