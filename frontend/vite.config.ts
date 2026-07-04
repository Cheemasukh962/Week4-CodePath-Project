import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Proxy API routes to the Flask backend so the frontend needs no CORS setup.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/submit': 'http://localhost:5000',
      '/appeal': 'http://localhost:5000',
      '/log': 'http://localhost:5000',
      '/health': 'http://localhost:5000',
    },
  },
})
