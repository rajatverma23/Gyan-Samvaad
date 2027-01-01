import { resolve } from 'node:path'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

const page = (name) => resolve(import.meta.dirname, name)

export default defineConfig({
  plugins: [react()],
  // Two pages: visitors do not download the admin one
  build: { rolldownOptions: { input: { main: page('index.html'), admin: page('admin.html') } } },
  server: {
    host: '127.0.0.1',
    // The API refuses changes from another origin, so the Host header must stay the page's own
    proxy: { '/api': { target: 'http://127.0.0.1:8100', changeOrigin: false } },
  },
  test: { environment: 'jsdom' },
})
