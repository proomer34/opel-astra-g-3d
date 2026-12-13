// Vite yapılandırması — Ajan D
// /data/*            -> ../data/* (proje kökündeki veri klasörü, yalnızca okuma)
// /__astra/index.json -> mevcut model (.glb) ve veri (.json) dosyalarının listesi
// Derlemede (vite build) data/ klasörü ve dizin dist/ içine kopyalanır.
import { defineConfig } from 'vite';
import path from 'node:path';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DATA_DIR = path.resolve(HERE, '../data');
const MODELS_DIR = path.resolve(HERE, 'public/models');

function walk(dir, base = dir, out = []) {
  let entries = [];
  try { entries = fs.readdirSync(dir, { withFileTypes: true }); } catch { return out; }
  for (const e of entries) {
    if (e.name.startsWith('.')) continue;
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walk(p, base, out);
    else out.push(path.relative(base, p).split(path.sep).join('/'));
  }
  return out;
}

function buildIndex() {
  const models = walk(MODELS_DIR).filter((f) => f.endsWith('.glb') || f.endsWith('.gltf'));
  const data = walk(DATA_DIR).filter((f) => f.endsWith('.json'));
  const mtime = {};
  for (const f of models) { try { mtime['models/' + f] = fs.statSync(path.join(MODELS_DIR, f)).mtimeMs; } catch { /* yok */ } }
  for (const f of data) { try { mtime['data/' + f] = fs.statSync(path.join(DATA_DIR, f)).mtimeMs; } catch { /* yok */ } }
  return { models, data, mtime };
}

function astraData() {
  let outDir = 'dist';
  return {
    name: 'astra-data',
    configResolved(c) { outDir = path.resolve(c.root, c.build.outDir); },
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const url = decodeURIComponent((req.url || '').split('?')[0]);
        if (url === '/__astra/index.json') {
          res.setHeader('Content-Type', 'application/json; charset=utf-8');
          res.setHeader('Cache-Control', 'no-store');
          res.end(JSON.stringify(buildIndex()));
          return;
        }
        if (url.startsWith('/data/')) {
          const p = path.resolve(DATA_DIR, url.slice(6));
          if (!p.startsWith(DATA_DIR + path.sep) || !fs.existsSync(p) || !fs.statSync(p).isFile()) {
            res.statusCode = 404; res.end('not found'); return;
          }
          res.setHeader('Content-Type', p.endsWith('.json') ? 'application/json; charset=utf-8' : 'application/octet-stream');
          res.setHeader('Cache-Control', 'no-store');
          fs.createReadStream(p).pipe(res);
          return;
        }
        next();
      });
      // Veri ya da model değişince istemciye haber ver (otomatik yenileme yok; kullanıcıya bildirim)
      server.watcher.add(DATA_DIR);
      const notify = (file) => {
        const f = path.resolve(file);
        if (f.startsWith(DATA_DIR) || f.startsWith(MODELS_DIR)) {
          server.ws.send({ type: 'custom', event: 'astra:changed', data: { file: path.basename(f) } });
        }
      };
      server.watcher.on('change', notify);
      server.watcher.on('add', notify);
    },
    closeBundle() {
      // derleme çıktısına veri ve dizin
      if (!fs.existsSync(outDir)) return;
      for (const f of walk(DATA_DIR)) {
        const dst = path.join(outDir, 'data', f);
        fs.mkdirSync(path.dirname(dst), { recursive: true });
        fs.copyFileSync(path.join(DATA_DIR, f), dst);
      }
      fs.mkdirSync(path.join(outDir, '__astra'), { recursive: true });
      fs.writeFileSync(path.join(outDir, '__astra', 'index.json'), JSON.stringify(buildIndex()));
      const draco = path.resolve(HERE, 'node_modules/three/examples/jsm/libs/draco/gltf');
      if (fs.existsSync(draco)) {
        fs.mkdirSync(path.join(outDir, 'draco'), { recursive: true });
        for (const f of fs.readdirSync(draco)) fs.copyFileSync(path.join(draco, f), path.join(outDir, 'draco', f));
      }
    },
  };
}

export default defineConfig({
  plugins: [astraData()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    watch: { ignored: ['**/blender/**', '**/work/**'] },
  },
  build: { chunkSizeWarningLimit: 1500 },
});
