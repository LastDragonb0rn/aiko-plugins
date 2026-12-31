/*
 * The page's side of the seal, the same scheme as `seal.py`, and the lock on
 * this device's own bytes. Nothing here but the browser's own cryptography.
 */
globalThis.VaultSeal = (() => {
  const PROTOCOL = 'aiko-vault-page-1';
  const CURVE = { name: 'ECDH', namedCurve: 'P-256' };
  const BLOCK = 1024;
  const ROUNDS = 600000;
  const text = new TextEncoder();
  const subtle = () => globalThis.crypto.subtle;

  const b64 = (bytes) => btoa(String.fromCharCode(...new Uint8Array(bytes)));
  const unb64 = (value) => Uint8Array.from(atob(value), (c) => c.charCodeAt(0));

  /** Each part after its length, as `fields` in seal.py. */
  const fields = (...parts) => {
    const raw = parts.map((part) => (typeof part === 'string' ? text.encode(part) : part));
    const out = new Uint8Array(raw.reduce((size, part) => size + 4 + part.length, 0));
    const view = new DataView(out.buffer);
    let at = 0;
    for (const part of raw) {
      view.setUint32(at, part.length);
      out.set(part, at + 4);
      at += 4 + part.length;
    }
    return out;
  };

  const pad = (message) => {
    const body = fields(JSON.stringify(message));
    const out = new Uint8Array(Math.ceil(body.length / BLOCK) * BLOCK);
    out.set(body);
    return out;
  };

  const unpad = (bytes) => {
    const size = new DataView(bytes).getUint32(0);
    return JSON.parse(new TextDecoder().decode(new Uint8Array(bytes, 4, size)));
  };

  /**
   * A talk with the vault's process. `call` is what carries it (`aiko.call`).
   * Returns `ask(message)`: seals it, has it carried, opens the answer.
   */
  const connect = async (call) => {
    const hello = await call({ op: 'hello' });
    if (hello.insecure) throw Object.assign(new Error('no protected connection'), { insecure: true });
    if (hello.protocol !== PROTOCOL) throw new Error('the vault speaks another version');
    const mine = await subtle().generateKey(CURVE, false, ['deriveBits']);
    const key = new Uint8Array(await subtle().exportKey('raw', mine.publicKey));
    const peer = await subtle().importKey('raw', unb64(hello.key), CURVE, false, []);
    const shared = await subtle().deriveBits({ name: 'ECDH', public: peer }, mine.privateKey, 256);
    const base = await subtle().importKey('raw', shared, 'HKDF', false, ['deriveKey']);
    const salt = await subtle().digest('SHA-256', fields(PROTOCOL, hello.session, unb64(hello.key), key));
    const derive = (way, use) =>
      subtle().deriveKey(
        { name: 'HKDF', hash: 'SHA-256', salt, info: fields(PROTOCOL, way) },
        base,
        { name: 'AES-GCM', length: 256 },
        false,
        [use],
      );
    const toVault = await derive('to-vault', 'encrypt');
    const toPage = await derive('to-page', 'decrypt');
    let sent = 0;
    return async (message) => {
      const n = ++sent;
      const iv = crypto.getRandomValues(new Uint8Array(12));
      const bound = (way) => ({ name: 'AES-GCM', additionalData: fields(PROTOCOL, way, String(n)) });
      const data = await subtle().encrypt({ ...bound('to-vault'), iv }, toVault, pad(message));
      const answer = await call({ op: 'sealed', session: hello.session, key: b64(key), n, iv: b64(iv), data: b64(data) });
      if (answer.gone) throw Object.assign(new Error('the vault does not know this talk any more'), { gone: true });
      if (answer.n !== n) throw new Error('an answer to another message');
      return unpad(await subtle().decrypt({ ...bound('to-page'), iv: unb64(answer.iv) }, toPage, unb64(answer.data)));
    };
  };

  /** The mask a code gives: without the code the kept bytes are noise. */
  const mask = async (code, salt) => {
    const base = await subtle().importKey('raw', text.encode(code), 'PBKDF2', false, ['deriveBits']);
    return new Uint8Array(await subtle().deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt, iterations: ROUNDS }, base, 256));
  };
  const xor = (a, b) => a.map((byte, i) => byte ^ b[i]);

  /**
   * This device's 32 random bytes, and the form in which the closed app keeps
   * them: masked by the code. Any code unmasks to some 32 bytes, so the app
   * cannot tell a right guess from a wrong one; only the vault's process can.
   */
  const newShare = () => b64(crypto.getRandomValues(new Uint8Array(32)));
  const maskShare = async (share, code) => {
    const salt = crypto.getRandomValues(new Uint8Array(16));
    return `${b64(salt)}.${b64(xor(unb64(share), await mask(code, salt)))}`;
  };
  const openShare = async (kept, code) => {
    const [salt, masked] = kept.split('.').map(unb64);
    return b64(xor(masked, await mask(code, salt)));
  };

  return { connect, newShare, maskShare, openShare };
})();
