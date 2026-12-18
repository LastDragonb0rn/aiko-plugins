// Builds the card table page into one self-contained HTML file, the form
// the plugin hands to `ctx.add_app(...)`: index.html with main.ts (and
// everything it imports, three.js included) inlined. Run before packing:
//
//   npm ci && npm run build
//
// The little players and the sounds are the chess board's own
// (`official/chess/page`); the lobby, the table protocol and a friend's
// companion are the shared `official/_table` code. `three` and
// `@pixiv/three-vrm` (her own VRM at the table) always resolve to this
// page's copies, so a file from another folder never pulls in a second one
// or needs that folder's packages installed.
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'rolldown';

const here = dirname(fileURLToPath(import.meta.url));
const target = join(here, '..', 'server', 'cards_game', 'table.html');
const three = join(here, 'node_modules', 'three');
const vrm = join(here, 'node_modules', '@pixiv', 'three-vrm');

const out = await build({
  input: join(here, 'main.ts'),
  resolve: { alias: { three, '@pixiv/three-vrm': vrm } },
  output: { format: 'iife', minify: true },
  write: false,
  logLevel: 'warn',
});
const code = out.output[0].code.replaceAll('</script', '<\\/script');
const html = readFileSync(join(here, 'index.html'), 'utf8');
if (!html.includes('/*BUNDLE*/')) throw new Error('index.html has no /*BUNDLE*/ place');
writeFileSync(target, html.replace('/*BUNDLE*/', () => code));
console.log(`cards: ${(code.length / 1024).toFixed(0)} KB -> ${target}`);
