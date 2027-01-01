import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The app's screens. Tauri loads them from dist/ in a build, and from the dev server with `tauri dev`.
export default defineConfig({
  plugins: [react()],
  clearScreen: false,
  server: { host: '127.0.0.1', port: 5190, strictPort: true },
  build: { target: ['es2021', 'safari15', 'chrome100'] },
  test: { environment: 'jsdom', setupFiles: ['./tests/setup.js'] },
})
