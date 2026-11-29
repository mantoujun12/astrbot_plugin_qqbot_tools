import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'
import vuetify from 'vite-plugin-vuetify'

// https://vite.dev/config/
export default defineConfig({
  // vuetify() must come after vue(), otherwise on-demand auto-import of
  // Vuetify components/directives stops working. styles.configFile injects
  // our settings (the ported AstrBot Dashboard variables: radius tokens,
  // typography scale, fonts) into every per-component sass compilation —
  // without it, auto-imported component styles fall back to Vuetify 4
  // defaults (4px radii, M3 type scale).
  plugins: [
    vue(),
    vuetify({ autoImport: true, styles: { configFile: 'src/scss/settings.scss' } }),
  ],
  // AstrBot loads plugin views in a sandboxed iframe and serves static assets
  // under /api/v1/plugins/<plugin>/views/<view>/_t/<token>/; only relative
  // paths resolve along that prefix, absolute /assets/... paths would 404.
  base: './',
  server: {
    // Dedicated dev port: 5173 is Vite's default and is commonly occupied by
    // the AstrBot docs (VitePress) dev server, whose cached / ->
    // /what-is-astrbot redirect then hijacks this view's dev URL.
    port: 5178,
  },
  build: {
    // The bundle lands directly in the plugin view directory; AstrBot only
    // scans <view>/index.html, so outDir must point at the view itself.
    outDir: '../../views/custom',
    emptyOutDir: true,
    rollupOptions: {
      output: {
        // No content hashes in filenames: the host serves view assets with
        // Cache-Control: no-store, so hashes buy nothing, and stable names
        // keep rebuilt artifacts from being renamed wholesale in git.
        entryFileNames: 'assets/[name].js',
        chunkFileNames: 'assets/[name].js',
        assetFileNames: 'assets/[name][extname]',
      },
    },
  },
})
