import { defineConfig } from 'vite';

export default defineConfig({
  build: {
    outDir: '../clipweaver/studio/static',
    emptyOutDir: true,
    chunkSizeWarningLimit: 1500,
    rollupOptions: { input: ['index.html', 'shader-test.html'] },
  },
  worker: { format: 'es' },
  server: { host: '127.0.0.1', proxy: {
      // The studio only answers pages from its own address, so the host has to stay as it is.
      '/api': { target: 'http://127.0.0.1:8765', changeOrigin: false },
    } },
});
