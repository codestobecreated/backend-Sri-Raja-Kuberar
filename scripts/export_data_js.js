// Exports the website content from the frontend's assets/data.js into temple/seed/catalog.json.
// usage: node scripts/export_data_js.js ../frontend/public/assets/data.js
const fs = require('fs'), path = require('path'), vm = require('vm');
const src = process.argv[2] || path.join(__dirname, '../../frontend/public/assets/data.js');
const NAMES = ['POOJAS', 'TEMPLES', 'PRIESTS', 'SUB_PLANS', 'PRODUCT_GROUPS', 'PRODUCTS', 'PRASADAM', 'DONATIONS', 'MEMBERSHIP',
  'EVENTS', 'LIVE', 'MANTRAS', 'ARTICLES', 'REVIEWS', 'FAQS', 'SITE', 'HOSPITAL', 'DAKSHINAI'];
const ctx = {}; vm.createContext(ctx);
vm.runInContext(fs.readFileSync(src, 'utf8') + `;this.__out = { ${NAMES.join(', ')} };`, ctx);
const out = path.join(__dirname, '../temple/seed/catalog.json');
fs.writeFileSync(out, JSON.stringify(ctx.__out, null, 1));
console.log('Wrote', out, NAMES.map(n => `${n}:${Array.isArray(ctx.__out[n]) ? ctx.__out[n].length : 'object'}`).join(' '));
