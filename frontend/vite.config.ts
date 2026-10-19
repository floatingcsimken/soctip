import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

import { FRAME_HEADERS, cspPlugin } from './csp.ts'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), cspPlugin()],
  server: {
    // 127.0.0.1 instead of localhost: avoids the ~2 s IPv6 fallback on Windows
    proxy: { '/api': 'http://127.0.0.1:8000' },
    headers: FRAME_HEADERS,
  },
  preview: { headers: FRAME_HEADERS },
})
