import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    // The API refuses changes from another origin, so the Host header must stay the page's own
    proxy: { '/api': { target: 'http://127.0.0.1:8100', changeOrigin: false } },
  },
  test: { environment: 'jsdom' },
})
