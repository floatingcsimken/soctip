import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

import { FRAME_HEADERS, cspPlugin } from './csp.ts'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), cspPlugin()],
  server: {
    // 127.0.0.1 instead of localhost: on Windows localhost resolves to ::1 first, so
    // the dev server would listen on IPv6 only and the proxy would wait ~2 s for the
    // IPv4 fallback
    host: '127.0.0.1',
    proxy: { '/api': 'http://127.0.0.1:8000' },
    headers: FRAME_HEADERS,
  },
  preview: { headers: FRAME_HEADERS },
})
