// The page's own seal.js, run by Node, speaking to a test over lines of JSON:
// it prints each request for the carrier and reads the answer; `{"do": ...}` asks it for something.
import { readFileSync } from 'node:fs';
import { createInterface } from 'node:readline';

(0, eval)(readFileSync(new URL('../server/vault_trial/seal.js', import.meta.url), 'utf8'));
const lines = createInterface({ input: process.stdin })[Symbol.asyncIterator]();
const next = async () => JSON.parse((await lines.next()).value);
const say = (message) => process.stdout.write(`${JSON.stringify(message)}\n`);
const call = async (request) => {
  say({ call: request });
  return next();
};

let ask = null;
for await (const line of { [Symbol.asyncIterator]: () => lines }) {
  const { do: what, ...given } = JSON.parse(line);
  try {
    if (what === 'connect') {
      ask = await VaultSeal.connect(call);
      say({ done: true });
    } else if (what === 'ask') say({ done: await ask(given.message) });
    else if (what === 'share') say({ done: await VaultSeal.newShare(given.code) });
    else if (what === 'unmask') say({ done: await VaultSeal.openShare(given.kept, given.code) });
  } catch (error) {
    say({ failed: error.message });
  }
}
