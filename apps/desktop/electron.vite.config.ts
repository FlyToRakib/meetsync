import { resolve } from 'node:path';
import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig } from 'electron-vite';

const alias = {
  '@contracts': resolve('../../contracts/index.ts'),
  '@shared': resolve('src/shared'),
  '@': resolve('src/renderer'),
};

export default defineConfig({
  main: { resolve: { alias } },
  preload: {
    resolve: { alias },
    // Sandboxed preload scripts must be CommonJS.
    build: { rolldownOptions: { output: { format: 'cjs', entryFileNames: '[name].cjs' } } },
  },
  renderer: {
    root: 'src/renderer',
    resolve: { alias },
    build: { rolldownOptions: { input: resolve('src/renderer/index.html') } },
    plugins: [react(), tailwindcss()],
  },
});
