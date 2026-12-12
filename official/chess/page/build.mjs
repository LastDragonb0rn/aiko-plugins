// Builds the chess board page into one self-contained HTML file, the form the
// plugin hands to `ctx.add_app(...)`: index.html with main.ts (and everything
// it imports, three.js included) inlined. Run before packing:
//
//   npm ci && npm run build
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'rolldown';

const here = dirname(fileURLToPath(import.meta.url));
const target = join(here, '..', 'server', 'chess_game', 'board.html');

const out = await build({
  input: join(here, 'main.ts'),
  output: { format: 'iife', minify: true },
  write: false,
  logLevel: 'warn',
});
const code = out.output[0].code.replaceAll('</script', '<\\/script');
const html = readFileSync(join(here, 'index.html'), 'utf8');
if (!html.includes('/*BUNDLE*/')) throw new Error('index.html has no /*BUNDLE*/ place');
writeFileSync(target, html.replace('/*BUNDLE*/', () => code));
console.log(`chess: ${(code.length / 1024).toFixed(0)} KB -> ${target}`);
