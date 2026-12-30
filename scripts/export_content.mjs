// Exports the website's default content (frontend/src/data) into temple/seed/catalog.json. Needs Node.js 22.15+.
// usage: node scripts/export_content.mjs [frontend/src/data] [output file]
import fs from 'node:fs';
import path from 'node:path';
import { registerHooks } from 'node:module';
import { pathToFileURL } from 'node:url';

const dataDir = path.resolve(process.argv[2] || path.join(import.meta.dirname, '../../frontend/src/data'));
const out = path.resolve(process.argv[3] || path.join(import.meta.dirname, '../temple/seed/catalog.json'));

// The frontend's files import each other the way Next.js allows: './site' without ".js", as ES modules
registerHooks({
  resolve: (name, context, next) => next(name.startsWith('./') && !path.extname(name) ? `${name}.js` : name, context),
  load: (url, context, next) => next(url, url.startsWith(pathToFileURL(dataDir).href) ? { ...context, format: 'module' } : context),
});

const { DEFAULT_CONTENT } = await import(pathToFileURL(path.join(dataDir, 'index.js')).href);
fs.writeFileSync(out, JSON.stringify(DEFAULT_CONTENT, null, 1));
console.log('Wrote', out, Object.entries(DEFAULT_CONTENT).map(([name, v]) => `${name}:${Array.isArray(v) ? v.length : 'object'}`).join(' '));
