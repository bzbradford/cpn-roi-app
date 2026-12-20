import { svelte } from '@sveltejs/vite-plugin-svelte'
import tailwindcss from '@tailwindcss/vite'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'

export default defineConfig({
  // Relative asset paths, so the build works under any path (Workers, a subfolder, an iframe)
  base: './',
  // The Svelte inspector (built into vite-plugin-svelte; dev server only, never in the build): Alt+X or the
  // button at the bottom right, then click an element to open its component in the editor (LAUNCH_EDITOR)
  plugins: [
    tailwindcss(),
    svelte({ inspector: { showToggleButton: 'always', toggleButtonPos: 'bottom-right' } }),
  ],
  // The API in development (uv run uvicorn cpn_roi.api.app:app, or bin/dev): /api/v1/... → :8000/v1/...
  server: {
    proxy: {
      '/api': {
        target: process.env.API_PROXY_TARGET ?? 'http://127.0.0.1:8000',
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  // ECharts (about 575 kB minified, 190 kB gzipped) is its own chunk, loaded with the first chart: above
  // Vite's 500 kB warning, but off the first page load, so the limit is raised rather than the chunk split.
  build: { chunkSizeWarningLimit: 650 },
  // ECharts is loaded on demand with the chart; prebundle it so the dev server doesn't reload on first use
  optimizeDeps: {
    include: [
      'echarts/core',
      'echarts/charts',
      'echarts/components',
      'echarts/features',
      'echarts/renderers',
    ],
  },
})
