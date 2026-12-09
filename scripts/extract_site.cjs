"use strict";
const fs = require('fs');
const path = require('path');
const UPSTREAM = process.env.RPA_SRC || path.join(__dirname, '..', 'upstream', 'riemann-proof-atlas');
const src = fs.readFileSync(path.join(UPSTREAM, 'docs', 'app.js'), 'utf8');
const BACKTICK = String.fromCharCode(96);

function extract(name) {
  const marker = 'const ' + name + '=';
  const i = src.indexOf(marker);
  if (i < 0) throw new Error('not found: ' + name);
  let j = i + marker.length;
  while (j < src.length && /\s/.test(src[j])) j++;
  const open = src[j];
  if (open !== '{' && open !== '[') throw new Error('bad start for ' + name + ': ' + open);
  const close = open === '{' ? '}' : ']';
  let depth = 0, quote = null, esc = false;
  for (let k = j; k < src.length; k++) {
    const c = src[k];
    if (quote) {
      if (esc) { esc = false; continue; }
      if (c === '\\') { esc = true; continue; }
      if (c === quote) quote = null;
      continue;
    }
    if (c === '"' || c === "'" || c === BACKTICK) { quote = c; continue; }
    if (c === open) depth++;
    else if (c === close) { depth--; if (depth === 0) return src.slice(j, k + 1); }
  }
  throw new Error('unbalanced ' + name);
}

const val = (name) => {
  const text = extract(name);
  return Function('"use strict"; return (' + text + ');')();
};

const out = {
  ui: val('ui'),
  group: val('group'),
  routes: val('routes'),
  sources: val('sources'),
  editorial: val('editorial'),
};
fs.writeFileSync(path.join(__dirname, '..', 'data', 'site.json'), JSON.stringify(out, null, 1));
console.log('ui keys', Object.keys(out.ui).length, 'routes', out.routes.length, 'sources', Object.keys(out.sources).length, 'editorial', out.editorial.length);
