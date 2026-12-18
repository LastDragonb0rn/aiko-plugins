// Builds the checkers board page into one self-contained HTML file, the form
// the plugin hands to `ctx.add_app(...)`: index.html with main.ts (and
// everything it imports, three.js included) inlined. Run before packing:
//
//   npm ci && npm run build
//
// The little players, the camera fit, the sounds, the walking lanes and the
// move queue are the chess board's own (`official/chess/page`), imported from
// there so both boards stay one design. `three` and `@pixiv/three-vrm` (her
// own VRM on the board) always resolve to this page's copies, so a file from
// the chess folder never pulls in a second one or needs the chess folder's
// packages installed.
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'rolldown';

const here = dirname(fileURLToPath(import.meta.url));
const target = join(here, '..', 'server', 'checkers_game', 'board.html');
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
console.log(`checkers: ${(code.length / 1024).toFixed(0)} KB -> ${target}`);
