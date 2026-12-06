import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import fs from 'fs';
import path from 'path';

const OUTPUT_DIR = path.resolve(__dirname, '..', 'output');
const REPO_ROOT = path.resolve(__dirname, '..');

const outputJsonPlugin = {
  name: 'serve-market-output',
  configureServer(server) {
    server.middlewares.use((req, res, next) => {
      const pathname = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
      const prefix = ['/market-status/output/', '/output/'].find((item) => pathname.startsWith(item));
      if (!prefix) {
        next();
        return;
      }
      const fileName = pathname.slice(prefix.length);
      const candidates = [
        path.resolve(OUTPUT_DIR, fileName),       // output/... (run_daily.py / state, charty)
        path.resolve(REPO_ROOT, fileName),        // repo root (np. history/signals.json)
      ];
      let filePath = null;
      for (const cand of candidates) {
        if (cand.startsWith(OUTPUT_DIR + path.sep) || cand.startsWith(REPO_ROOT + path.sep)) {
          if (fs.existsSync(cand) && fs.statSync(cand).isFile()) {
            filePath = cand;
            break;
          }
        }
      }
      if (!filePath) {
        res.writeHead(404, { 'Content-Type': 'text/plain' });
        res.end('Not found');
        return;
      }
      res.writeHead(200, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
      res.end(fs.readFileSync(filePath));
    });
  },
};

export default defineConfig({
  plugins: [react(), outputJsonPlugin],
  root: '.',
  publicDir: 'public',
  base: '/market-status/',
  build: {
    outDir: 'dist',
    emptyOutDir: true,
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setupTests.js'],
  },
});