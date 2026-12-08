import { svelte } from '@sveltejs/vite-plugin-svelte'
import tailwindcss from '@tailwindcss/vite'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'

export default defineConfig({
  // Relative asset paths, so the build works under any path (Workers, a subfolder, an iframe)
  base: './',
  plugins: [tailwindcss(), svelte()],
  // TEMPORARY: the crop specs are read from ../params until the API serves them (src/lib/catalog.ts)
  server: { fs: { allow: ['.', '../params'] } },
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  // ECharts is loaded on demand with the chart; prebundle it so the dev server doesn't reload on first use
  optimizeDeps: {
    include: ['echarts/core', 'echarts/charts', 'echarts/components', 'echarts/renderers'],
  },
})
