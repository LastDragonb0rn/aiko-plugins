/*
 * The vault's page. Every message to the vault's process goes through
 * `VaultSeal` (`seal.js`): Aiko's app and Core carry it and cannot read it.
 *
 * What this device keeps (`aiko.key({op: 'keep'})`), each under a word of its own: its 32
 * bytes masked by the code, and others for a finger. The word says nothing about them. A code and a value live here only while they are typed.
 *
 * Before there was this page the app kept those bytes in the open (`old`). They open the
 * vault here once; with the first right code the vault takes other bytes in their place.
 */
(() => {
  const DIGITS = 6;
  /** What is kept: `<name>.<word>`, each under a word of its own, so nothing is written over. */
  const DEVICE = 'aiko.device';
  const FINGER = 'aiko.finger';
  /** The setting «copy at once», on this device alone. */
  const COPY = 'aiko.copy.on';
  /** Written down before anything counts on it: the app says so once it is on the disk. */
  const keepOf = (name, word, value) => keep(`${name}.${word}`, value);
  const keep = async (key, value) => {
    const { kept } = await window.aiko.key({ op: 'keep', key, value });
    if (!kept || (kept[key] || '') !== value) throw new Error('not kept');
    window.aiko.kept = kept;
  };
  const ASK_AGAIN_MS = 4000;
  const SHOWN_S = 30;
  const COPIED_S = 60;

  const words = VAULT_WORDS[window.aiko.lang] || {};
  /** The words of the page's language; `{name}` is filled in. */
  const t = (text, values = {}) =>
    (words[text] || text).replace(/\{(\w+)\}/g, (whole, key) => (key in values ? String(values[key]) : whole));

  // ---- small helpers for the screen -------------------------------------------

  /** An element; text goes in as text, never as HTML. */
  const el = (tag, props = {}, ...children) => {
    const made = document.createElement(tag);
    for (const [key, value] of Object.entries(props)) {
      if (key.startsWith('on')) made.addEventListener(key.slice(2), value);
      else if (key in made) made[key] = value;
      else made.setAttribute(key, value);
    }
    made.append(...children.filter((child) => child !== null && child !== undefined && child !== false));
    return made;
  };
  const button = (text, onclick, className = 'line', more = {}) => el('button', { type: 'button', className, onclick, ...more }, text);
  const line = (text, className = 'muted') => el('p', { className }, text);
  document.addEventListener('pointerdown', (event) => {
    const pressed = event.target.closest('button');
    if (!pressed || pressed.disabled) return;
    const box = pressed.getBoundingClientRect();
    const size = Math.hypot(box.width, box.height) * 2;
    const wave = el('span', { className: 'wave' });
    Object.assign(wave.style, { width: `${size}px`, height: `${size}px`, left: `${event.clientX - box.left - size / 2}px`, top: `${event.clientY - box.top - size / 2}px` });
    wave.addEventListener('animationend', () => wave.remove());
    pressed.append(wave);
  });

  // ---- the talk with the vault ----------------------------------------------------

  let talk = null;
  let state = null;
  /** The vault said no: `reason` is its word, `left` or `seconds` its number. */
  class Refused extends Error {
    constructor(answer) {
      super(answer.refused || answer.error);
      this.reason = answer.refused || '';
      this.answer = answer;
    }
  }
  const ask = async (message) => {
    for (let again = 0; ; again += 1) {
      talk ??= await VaultSeal.connect((request) => window.aiko.call(request));
      try {
        const answer = await talk(message);
        if ('ok' in answer) return answer.ok;
        throw new Refused(answer);
      } catch (error) {
        if (error instanceof Refused) throw error;
        talk = null;
        // The vault forgets a talk after ten minutes and never did what it could not open.
        if (!error.gone || again) throw error;
      }
    }
  };

  // ---- this device's bytes ----------------------------------------------------------

  /**
   * The page makes up a word each time it keeps other bytes, and the vault says which words it
   * takes now (`state.words`). So the page knows which bytes are good after an answer that was
   * lost, and which are of no use since the code was changed on another device. Bytes for
   * another Core, or on their way from another page, are left alone.
   */
  const wordOf = (name) => state.words.find((word) => window.aiko.kept[`${name}.${word}`]) || '';
  const read = (name) => window.aiko.kept[`${name}.${wordOf(name)}`] || '';
  const newWord = () => Array.from(crypto.getRandomValues(new Uint8Array(6)), (byte) => byte.toString(16).padStart(2, '0')).join('');
  /** What the vault says now, and what another page of it may have kept since. */
  const look = async () => {
    state = await ask({ op: 'state' });
    window.aiko.kept = (await window.aiko.key({ op: 'kept' })).kept || {};
  };
  /** The bytes masked by the code that is good now, or nothing. */
  const own = () => read(DEVICE);
  /** Bytes this page asked to be let in with; others take their place at the first right code. */
  let fresh = null;
  /** The app's open bytes, and whether they open this vault. The app keeps them for its other Cores. */
  let old = '';
  let oldFits = false;
  let askedOf = null;
  const askOld = async () => {
    if (!state.available || askedOf === state.vault) return undefined;
    const { vault } = state;
    oldFits = false;
    old = await window.aiko.key({ op: 'old' }).then((answer) => answer.old || '', () => '');
    if (!state.code || own()) return void (askedOf = vault);
    // A vault from before devices had bytes takes those of the first right code.
    if (state.bare) old ||= VaultSeal.newShare();
    oldFits = state.bare || (old !== '' && (await ask({ op: 'knows', share: old })));
    askedOf = vault; // not before the answer: it can be lost
    return undefined;
  };
  /**
   * New bytes for this device, masked by `code` and written down. Never the same bytes under
   * two codes, nor masked ones that once lay open: copies of both would give the code away.
   */
  const newBytes = async (code) => {
    const new_share = VaultSeal.newShare();
    const word = newWord();
    await keepOf(DEVICE, word, await VaultSeal.maskShare(new_share, code));
    return { new_share, word };
  };
  /** The vault took what this page sent; `before` is the word of what that took the place of. */
  const taken = async (before = '') => {
    fresh = null;
    oldFits = false;
    try {
      await look();
      if (before && !state.words.includes(before)) await keepOf(DEVICE, before, '');
    } catch {
      // The answer was yes all the same; what is left over is of no use to anybody.
    }
  };
  /**
   * After an error while bytes were on their way under `word`: whether the vault took them all the
   * same. An answer can be lost, and a no can come after the change. They are thrown away
   * only when the vault answered and says itself that it does not take them.
   */
  const landed = async (error, name, word) => {
    try {
      await look();
      if (state.words.includes(word)) return true;
      if (error.reason || error instanceof NoKey) await keepOf(name, word, '');
    } catch {
      // Not known: they stay.
    }
    return false;
  };
  /**
   * Send a code that has to be right, with this device's bytes; `newCode` when it sets one.
   * A finger turned on before there was this page opens by the app's bytes for the code: with
   * the right code it gets others, which may lie open.
   */
  const proven = async (message, newCode = '') => {
    await look();
    const { code } = message;
    const before = wordOf(DEVICE);
    const given = { share: before ? await VaultSeal.openShare(own(), code) : fresh || old };
    if (newCode || !before) Object.assign(given, await newBytes(newCode || code));
    if (newCode) given.new_code = newCode;
    if (state.biometry && !read(FINGER)) {
      given.new_finger = VaultSeal.newShare();
      given.finger_word = newWord();
      await keepOf(FINGER, given.finger_word, given.new_finger);
    }
    let answer = null;
    try {
      answer = await ask({ ...message, ...given });
    } catch (error) {
      const fingers = given.finger_word || message.finger_word;
      if (fingers) await landed(error, FINGER, fingers);
      const done = given.word ? await landed(error, DEVICE, given.word) : false;
      if (!done || !newCode) throw error;
    }
    await taken(given.word ? before : '');
    return answer;
  };
  /** The first code, or a new one by a finger: `send` brings the new bytes. */
  const setCode = async (code, send) => {
    await look();
    const before = wordOf(DEVICE);
    const { new_share: share, word } = await newBytes(code);
    try {
      await send({ new_code: code, share, word });
    } catch (error) {
      if (!(await landed(error, DEVICE, word))) throw error;
    }
    await taken(before);
  };

  // ---- a face or a finger ------------------------------------------------------------------

  /** What opens the key in this device's hardware, or null; the app's shell asks for it. */
  let keyKind = null;
  /** The key said no: `gone` once the faces or fingers of the device changed. */
  class NoKey extends Error {
    constructor(why) {
      super(why);
      this.why = why;
    }
  }
  const key = async (request) => {
    const answer = await window.aiko.key(request);
    if (answer.failed) throw new NoKey(answer.failed);
    return answer;
  };
  const finger = () => read(FINGER) || (oldFits ? old : '');
  const byKey = () => keyKind !== null && state.biometry && !!finger();
  /**
   * Prove it by a face or a finger. The key signs what the vault's process gave for this one
   * request; the bytes in `FINGER` are others than the device's own, so they are no
   * help to somebody who guesses the code.
   */
  const signed = async (what, detail, more = {}) => {
    const { id, bytes } = await ask({ op: 'to_sign', ...what });
    try {
      const { signature } = await key({ op: 'sign', bytes, title: t('Confirm it is you'), detail, cancel: t('Enter the code') });
      return await ask({ op: 'by_key', id, signature, finger: finger(), quiet: what.quiet === true, ...more });
    } catch (error) {
      if (error instanceof NoKey && !what.id) await ask({ op: 'cancel', id }).catch(() => undefined);
      if (error instanceof NoKey && error.why === 'gone') await ask({ op: 'drop_key' }).catch(() => undefined);
      throw error;
    }
  };
  /** Not by the key after all: why, for the window that asks for the code instead. */
  const whyCode = (error) =>
    error instanceof NoKey && error.why === 'gone'
      ? t('The faces or fingerprints on this device have changed. Enter the code, then turn this on again in Settings.')
      : error instanceof NoKey ? '' : why(error);

  // ---- the clipboard ---------------------------------------------------------------------

  /** Whether the app can put a value there and keep it out of the clipboard's history. */
  let canCopy = false;
  const copies = () => canCopy && !!window.aiko.kept[COPY];
  /**
   * The value goes to the app in the open, and the app to the clipboard: nobody else can put it
   * there. Only for who turned it on, and only after a right proof.
   */
  const copy = async (value) => {
    const { copied } = await window.aiko.key({ op: 'copy', value, seconds: COPIED_S }).catch(() => ({}));
    return copied ? t('Copied. In a minute it goes from the clipboard by itself.') : t('Not copied: the clipboard did not take it.');
  };

  // ---- the window for the code --------------------------------------------------------

  const simple = (code) => {
    const digits = [...code].map(Number);
    const steps = new Set(digits.slice(1).map((digit, i) => (digit - digits[i] + 10) % 10));
    const run = steps.size === 1 && (steps.has(1) || steps.has(9));
    return run || [1, 2, 3].some((n) => code === code.slice(0, n).repeat(code.length / n)) || new Set(digits).size < 3;
  };
  const clock = (seconds) => {
    const two = (n) => String(n).padStart(2, '0');
    const minutes = Math.floor(seconds / 60);
    return minutes < 60 ? `${minutes}:${two(seconds % 60)}` : `${Math.floor(minutes / 60)}:${two(minutes % 60)}:${two(seconds % 60)}`;
  };
  const why = (error) => {
    const { reason, answer = {} } = error;
    if (error instanceof NoKey) return error.why === 'gone' ? whyCode(error) : t('Not confirmed.');
    if (error.insecure) return t('There is no protected connection to the home computer here, so nothing can be confirmed. Open the Aiko app.');
    if (reason === 'wrong') return t('Wrong code. Tries left: {n}', { n: answer.left });
    if (reason === 'locked') return t('Too many wrong codes. The next try is in {time}.', { time: clock(answer.seconds) });
    if (reason === 'weak') return t('Too simple: others try such a code first.');
    if (reason === 'busy') return t('Another device is confirming something now. Try again in a minute.');
    if (reason === 'gone') return t('Time ran out. Ask again.');
    if (reason === 'voice') return t('The voice was hard to tell, so only a face or a fingerprint will do. Or type your request.');
    const said = answer.error || '';
    if (said.includes('already there')) return t('Not saved: there is a secret with this name already.');
    if (said.includes('a value is at least')) return t('Not saved: the secret is too short.');
    if (said.includes('name') || said.includes('a value is')) return t('Not saved. Give it a name nobody else uses and a value of one line.');
    return t('It did not work. Try again.');
  };

  /** Wrong codes since the last right proof: the owner hears of somebody else's tries. */
  const wrongs = ({ wrong, wrong_at: at }) =>
    wrong > 0 &&
    line(t('Wrong codes since the last right one: {n}, the last one {time}. If that was not you, somebody tried to open the vault.', { n: wrong, time: new Date(at * 1000).toLocaleString(window.aiko.lang, { dateStyle: 'medium', timeStyle: 'short' }) }), 'error');

  let closeWindow = null;
  /**
   * Ask for a code and do something with it.
   * `stages`: 'old' the present code, 'new' a new one typed twice.
   * `send(old, new)` rejects with `Refused` when the vault says no.
   * `about`: the secret it is for, and a switch below the boxes.
   */
  const codeWindow = (stages, send, about = [], first_note = '') =>
    new Promise((resolve) => {
      let at = stages[0];
      let typed = '';
      let old = '';
      let first = '';
      let busy = false;
      let closed = false;
      const title = el('h2', { id: 'code-title' });
      const hint = line('');
      const boxes = el('div', { className: 'boxes', role: 'img' }, ...Array.from({ length: DIGITS }, () => el('i')));
      const note = el('p', { className: 'note muted', role: 'status' });
      const draw = () => {
        title.textContent = { old: t('Enter the vault code'), new: t('Make up a vault code'), again: t('Repeat the code') }[at];
        hint.textContent = { old: '', new: t('Six digits. You will need them where a face or a fingerprint does not work.'), again: t('To be sure: it cannot be looked up later.') }[at];
        boxes.setAttribute('aria-label', t('Digits typed: {n} of {total}', { n: typed.length, total: DIGITS }));
        [...boxes.children].forEach((box, i) => (box.className = i < typed.length ? 'on' : i === typed.length ? 'now' : ''));
      };
      const say = (text, bad = false) => {
        note.textContent = text;
        note.className = `note ${bad ? 'error' : 'muted'}`;
      };
      const end = (done) => {
        window.removeEventListener('keydown', onKey, true);
        typed = old = first = '';
        over.remove();
        closeWindow = null;
        resolve(done);
      };
      const finish = async (oldCode, newCode) => {
        busy = true;
        say(t('Checking…'));
        try {
          await send(oldCode, newCode);
          end(true);
        } catch (error) {
          at = stages[0];
          old = first = '';
          say(why(error), true);
          // Nothing waits for a code any more, so another one is not asked for.
          if (['gone', 'voice'].includes(error.reason)) pad.remove(), (closed = true);
        }
        busy = false;
        typed = '';
        draw();
      };
      const full = () => {
        const code = typed;
        typed = '';
        say('');
        if (at === 'old') {
          if (stages.length === 1) return void finish(code, '');
          old = code;
          at = 'new';
        } else if (at === 'new') {
          if (simple(code)) say(t('Too simple: others try such a code first.'), true);
          else {
            first = code;
            at = 'again';
          }
        } else if (code !== first) {
          at = 'new';
          say(t('The two codes differ. Once more from the start.'), true);
        } else return void finish(old, code);
        return undefined;
      };
      const digit = (d) => {
        if (busy || closed) return;
        typed += d;
        draw();
        if (typed.length === DIGITS) {
          full();
          if (!busy) draw();
        }
      };
      const erase = () => {
        if (!busy) typed = typed.slice(0, -1);
        draw();
      };
      const onKey = (event) => {
        if (event.ctrlKey || event.metaKey || event.altKey) return;
        if (event.key === 'Escape') end(false);
        else if (/^\d$/.test(event.key)) digit(event.key);
        else if (event.key === 'Backspace') erase();
        else return;
        event.preventDefault();
      };
      window.addEventListener('keydown', onKey, true);
      const pad = el(
        'div',
        { className: 'pad' },
        ...'123456789'.split('').map((d) => button(d, () => digit(d), '')),
        el('span'),
        button('0', () => digit('0'), ''),
        button('⌫', erase, '', { 'aria-label': t('Erase a digit') }),
      );
      const box = el('div', { className: 'window', role: 'dialog', tabIndex: -1, 'aria-modal': 'true', 'aria-labelledby': 'code-title' }, title, ...about, stages[0] === 'old' && wrongs(state), hint, boxes, note, pad, button(t('Cancel'), () => end(false), ''));
      // For a secret asked for it is all there is: the secret comes in its place.
      const over = el('div', { className: giving ? 'over alone' : 'over' }, box);
      closeWindow = () => end(false);
      document.getElementById('over').replaceChildren(over);
      draw();
      if (first_note) say(first_note, true);
      box.focus();
    });

  /** Prove it is the owner: `op` with the code and this device's bytes. */
  const prove = async (op, more = {}, note = '') =>
    codeWindow(['old'], async (code) => {
      await proven({ op, code, ...more });
    }, [], note);
  /** For changes: a face or a finger where it is on, else the code. */
  const proveEdit = async () => {
    if (!byKey()) return prove('edit');
    try {
      await signed({ purpose: 'edit' }, t('Vault'));
      return true;
    } catch (error) {
      return prove('edit', {}, whyCode(error));
    }
  };
  const editing = async () => state.editing || (await proveEdit());

  // ---- a secret asked for in the conversation ------------------------------------------------

  /**
   * The app opened this page for it (`request`): the code alone, and only after the right one
   * the secret, for half a minute.
   * Another page of the vault that was open before leaves it alone.
   */
  let giving = null;
  const give = async () => {
    const { id, name, aloud, biometry_only: noCode } = giving;
    if (noCode && !byKey()) {
      giving.problem = t('The voice was hard to tell, so only a face or a fingerprint will do. Or type your request.');
      return draw();
    }
    const say = el('input', { type: 'checkbox', checked: true, 'aria-label': t('Also say it aloud') });
    const about = [line(name, 'what'), ...(aloud ? [el('label', { className: 'switch' }, el('span', {}, t('Also say it aloud'), line(t('Anyone near you will hear it'))), say)] : [])];
    let value = '';
    let done = false;
    let note = '';
    if (byKey()) {
      main.replaceChildren(el('h1', {}, name), line(t('Confirm it is you')));
      try {
        // Asked for aloud, it is also said; the switch for that is in the code's window.
        ({ value } = await signed({ id }, name));
        done = true;
      } catch (error) {
        note = whyCode(error);
        if (noCode || !known()) {
          giving.problem = note || t('Not confirmed.');
          return draw();
        }
      }
    }
    main.replaceChildren();
    done ||= await codeWindow(['old'], async (code) => {
      ({ value } = await proven({ op: 'give', id, code, quiet: aloud && !say.checked }));
    }, about, note);
    if (!done) {
      await ask({ op: 'cancel', id }).catch(() => undefined);
      return window.aiko.close();
    }
    giving.value = value;
    giving.left = SHOWN_S;
    if (copies())
      void copy(value).then((note) => {
        giving.copied = note;
        if (giving.value) draw();
      });
    value = '';
    draw();
    if (!document.hidden) void ask({ op: 'shown', id }).catch(() => undefined);
    giving.timer = setInterval(() => {
      giving.left -= 1;
      if (giving.left > 0) return void (document.getElementById('left').textContent = clock(giving.left));
      return hide();
    }, 1000);
    return undefined;
  };
  const hide = () => {
    clearInterval(giving.timer);
    giving.value = '';
    main.replaceChildren();
    window.aiko.close();
  };
  const drawGiving = () =>
    main.replaceChildren(
      el('h1', {}, giving.name),
      ...(giving.problem ? [line(giving.problem, 'error')] : []),
      ...(giving.value
        ? [el('p', { className: 'value' }, giving.value), el('p', { className: 'muted' }, t('It goes from the screen by itself.'), ' ', el('span', { id: 'left' }, clock(giving.left)))]
        : []),
      giving.value && giving.copied ? el('p', { className: 'muted', role: 'status' }, giving.copied) : '',
      wrongs(giving) || '',
      button(giving.value ? t('Hide') : t('Close'), hide, 'main'),
    );

  // ---- the page itself -------------------------------------------------------------------

  const main = document.getElementById('vault');
  let form = null; // {kind: 'add'} | {kind: 'change' | 'remove' | 'erase', id}
  let problem = '';
  let forgotten = false;
  /** The code confirmed a new version: this page and its vault are about to be replaced. */
  let renewing = false;

  const act = async (work) => {
    problem = '';
    try {
      await work();
    } catch (error) {
      problem = why(error);
    }
    await refresh();
  };
  const refresh = async () => {
    if (renewing) return draw();
    try {
      await look();
      await askOld();
    } catch (error) {
      problem = why(error);
    }
    return draw();
  };

  const setUp = () =>
    act(async () => {
      await codeWindow(['new'], (_, code) => setCode(code, (given) => ask({ op: 'setup', ...given })));
    });
  const changeCode = () =>
    act(() => codeWindow(['old', 'new'], (old, code) => proven({ op: 'code', code: old }, code)));
  /** The code is forgotten, but a face or a finger is on here: a new one by it. */
  const newCodeByKey = () =>
    act(async () => {
      await codeWindow(['new'], (_, code) => setCode(code, (given) => signed({ purpose: 'code' }, t('Change the code'), given)));
      forgotten = false;
    });
  const turnKey = () =>
    act(async () => {
      if (state.biometry) {
        const word = wordOf(FINGER);
        await ask({ op: 'drop_key' });
        if (word) await keepOf(FINGER, word, '');
        await key({ op: 'remove' });
        return;
      }
      await codeWindow(['old'], async (code) => {
        const { key: device_key } = await key({ op: 'create' });
        const made = { finger: VaultSeal.newShare(), finger_word: newWord() };
        await keepOf(FINGER, made.finger_word, made.finger);
        await proven({ op: 'enrol', code, device_key, ...made });
      });
    });
  const askIn = () =>
    act(async () => {
      const bytes = VaultSeal.newShare();
      await ask({ op: 'ask_in', share: bytes });
      fresh = bytes;
    });

  /** This version of the vault asks for the code: a new one gets nothing before it is confirmed. */
  const newVersion = ({ version, commit, sha256, now, older }, known) =>
    el(
      'section',
      { className: 'card' },
      el('h2', {}, t('New version of the vault: {version}', { version })),
      line(t('It gets nothing until you confirm it with the code. If you did not press «Update», do not confirm it.')),
      older && line(t('This version is older than the one that is installed. Confirm it only if you want to go back.')),
      now && el('p', { className: 'muted print' }, t('Installed now: {version}', { version: now })),
      commit && el('p', { className: 'muted print' }, t('Commit: {commit}', { commit })),
      el('p', { className: 'muted print' }, `SHA-256: ${sha256}`),
      known
        ? button(t('Confirm with the code'), () => act(async () => { renewing = await prove('update', { which: sha256 }); }), 'main')
        : line(t('Confirm it on a device that opens the vault.')),
    );

  const field = (props) => el('input', { autocomplete: 'off', autocapitalize: 'off', spellcheck: false, 'data-lpignore': 'true', ...props });
  const secretField = (label) => field({ type: 'password', autocomplete: 'new-password', placeholder: label, 'aria-label': label, maxLength: 200 });
  const giveUp = () => {
    form = null;
    problem = '';
    draw();
  };

  const newDevice = () =>
    el(
      'section',
      { className: 'card' },
      el('h2', {}, t('This device does not open the vault yet')),
      line(t('Press the button, then allow it on a device that opens the vault already: Settings, Vault, «Allow». The same is needed after the code was changed on another device.')),
      ...(fresh
        ? [line(t('Waiting for you to allow it on the other device…'), ''), line(t('Keep this page open until you type the code: once closed, this device has to ask again.'))]
        : [button(t('Ask to be let in'), askIn, 'main')]),
    );

  const secondCheck = (known) =>
    el(
      'section',
      { className: 'card' },
      el('h2', {}, t('Second check')),
      state.closed
        ? line(t('The record of the vault code is gone from the home computer, so nothing is given out. The vault has to be erased and filled again.'), 'error')
        : line(state.code ? t('Before every secret you confirm that it is you. A similar voice or a recording is not enough.') : t('A similar voice or a recording will not open the vault without you. Until there is a code, no secret is given out.')),
      !state.code && !state.closed && button(t('Make up a code'), setUp, 'main'),
      state.locked > 0 && line(t('Too many wrong codes. The next try is in {time}.', { time: clock(state.locked) }), 'error'),
      wrongs(state),
      known && state.asking && !fresh &&
        el(
          'div',
          { role: 'status' },
          line(state.asking.home ? t('The app on the home computer asks to open the vault.') : state.asking.name ? t('«{name}» asks to open the vault.', { name: state.asking.name }) : t('Another device of yours asks to open the vault.'), ''),
          line(state.asking.home ? t('Better not: its part of the key would lie beside the secrets, and a program on that computer could guess the code.') : t('Allow it only if you are doing this right now.')),
          button(t('Allow'), () => act(() => prove('admit', { which: state.asking.id }))),
        ),
      known && keyKind !== null && state.own_key &&
        el(
          'label',
          { className: 'switch' },
          el('span', {}, { face: 'Face ID', touch: 'Touch ID' }[keyKind] || t('Face or fingerprint'), line(t('On this device. If it does not work, the code is asked for'))),
          el('input', { type: 'checkbox', checked: state.biometry, onclick: (event) => { event.preventDefault(); void turnKey(); } }),
        ),
      known && canCopy &&
        el(
          'label',
          { className: 'switch' },
          el('span', {}, t('Copy a secret to the clipboard at once'), line(t('On this device, as soon as you confirm it. It goes from there after a minute; until then other programs can read it.'))),
          el('input', { type: 'checkbox', checked: copies(), onclick: (event) => { event.preventDefault(); void act(() => keep(COPY, copies() ? '' : '1')); } }),
        ),
      el(
        'div',
        { className: 'row' },
        known && button(t('Change the code'), changeCode),
        state.code && button(t('Forgot the code?'), () => { forgotten = !forgotten; draw(); }, '', { 'aria-expanded': String(forgotten) }),
      ),
      (forgotten || state.closed) &&
        el(
          'div',
          {},
          !state.closed && line(t('The old code cannot be looked up.')),
          !state.closed && byKey() && button(t('Make up a new one'), newCodeByKey),
          state.can_erase
            ? form?.kind === 'erase'
              ? eraseForm()
              : button(t('Erase the vault'), () => { form = { kind: 'erase' }; draw(); }, 'line danger')
            : line(t('The vault can only be erased and started again, in the Aiko app on the home computer itself.')),
        ),
    );

  const eraseForm = () => {
    const word = t('erase');
    const typed = field({ 'aria-label': t('Type «{word}» to go on', { word }), placeholder: t('Type «{word}» to go on', { word }) });
    const go = button(t('Erase'), () => act(async () => { form = null; const mine = [DEVICE, FINGER].map((name) => [name, wordOf(name)]); await ask({ op: 'erase' }); for (const [name, word] of mine) if (word) await keepOf(name, word, ''); }), 'line danger', { disabled: true });
    typed.addEventListener('input', () => (go.disabled = typed.value.trim().toLowerCase() !== word));
    return el('div', {}, line(t('Secrets in it: {n}. They and the code will be gone for good, and you will have to type the secrets in again.', { n: state.secrets.length }), ''), typed, el('div', { className: 'row' }, go, button(t('Cancel'), giveUp)));
  };

  const secretRow = (secret, known) => {
    if (form?.kind === 'change' && form.id === secret.id) {
      const value = secretField(t('New value'));
      const save = button(t('Save'), () => act(async () => {
        const given = value.value;
        if (!(await editing())) return;
        await ask({ op: 'change', id: secret.id, value: given });
        form = null;
      }), 'main', { disabled: true });
      value.addEventListener('input', () => (save.disabled = !value.value));
      return el('div', { className: 'secret' }, el('b', {}, secret.name), value, save, button(t('Cancel'), giveUp));
    }
    const removing = form?.kind === 'remove' && form.id === secret.id;
    return el(
      'div',
      { className: 'secret' },
      el('b', {}, secret.name),
      button(t('New value'), () => { form = { kind: 'change', id: secret.id }; draw(); }, 'line', { disabled: !known }),
      button(removing ? t('Delete for good?') : t('Delete'), () => {
        if (!removing) {
          form = { kind: 'remove', id: secret.id };
          return draw();
        }
        return act(async () => {
          if (!(await editing())) return;
          await ask({ op: 'remove', id: secret.id });
          form = null;
        });
      }, 'line danger', { disabled: !known }),
    );
  };

  const addForm = () => {
    const name = field({ placeholder: t('Name, e.g. door code'), 'aria-label': t('Name, e.g. door code'), maxLength: 60 });
    const value = secretField(t('The secret'));
    const save = button(t('Save'), () => act(async () => {
      const given = value.value;
      value.value = '';
      await ask({ op: 'add', name: name.value, value: given });
      form = null;
    }), 'main', { disabled: true });
    const check = () => (save.disabled = !name.value.trim() || !value.value);
    name.addEventListener('input', check);
    value.addEventListener('input', check);
    return el('div', {}, name, value, el('div', { className: 'row' }, save, button(t('Cancel'), giveUp)));
  };

  const known = () => state.code && (own() !== '' || (fresh ? state.admitted : oldFits));
  const draw = () => {
    const bad = problem && el('p', { className: 'error', role: 'alert' }, problem);
    if (!state) return main.replaceChildren(el('h1', {}, t('Vault')), bad || line(t('Loading…')));
    if (renewing) return main.replaceChildren(el('h1', {}, t('Vault')), line(t('Confirmed. The new version is being installed; open the vault again in a moment.'), ''), button(t('Close'), () => window.aiko.close(), 'main'));
    if (giving) return drawGiving();
    if (!state.available) return main.replaceChildren(el('h1', {}, t('Vault')), line(t('The vault needs the computer’s own credential store, and the home computer has none. Nothing can be kept here.')));
    const opens = known();
    return main.replaceChildren(
      el('h1', {}, t('Vault')),
      line(t('What you type here goes to the vault sealed, and Aiko only carries it. The vault’s code is open for anybody to check.')),
      ...[bad].filter(Boolean),
      ...(state.code && !opens ? [newDevice()] : []),
      ...(fresh && opens ? [el('section', { className: 'card' }, el('h2', {}, t('This device is let in')), line(t('Enter the code once, and it opens the vault from now on.')), line(t('Keep this page open until you type the code: once closed, this device has to ask again.')), button(t('Enter the vault code'), () => act(() => prove('edit')), 'main'))] : []),
      ...(state.update ? [newVersion(state.update, opens)] : []),
      secondCheck(opens),
      el(
        'section',
        { className: 'card' },
        ...state.secrets.map((secret) => secretRow(secret, opens)),
        ...(state.secrets.length || form?.kind === 'add' ? [] : [line(t('No secrets yet.'))]),
        form?.kind === 'add' ? addForm() : button(t('Add a secret'), () => { form = { kind: 'add' }; draw(); }, 'main', { disabled: !state.code }),
      ),
    );
  };

  draw();
  const start = async () => {
    // An app with no such key, or on a computer without one, answers with nothing.
    keyKind = await key({ op: 'kind' }).then((answer) => answer.kind || null, () => null);
    // An app from before this setting knows no such question.
    canCopy = await key({ op: 'can_copy' }).then((answer) => answer.copy === true, () => false);
    await refresh();
    if (!state || !state.request) return undefined;
    // On a device that does not open the vault yet, it says so instead.
    if (!known() && !byKey()) return undefined;
    giving = { ...state.request, wrong: state.wrong, wrong_at: state.wrong_at };
    return give();
  };
  void start();
  // A device that asks to be let in, or is let in, shows up while the page is open;
  // not over something being typed.
  setInterval(() => {
    if (state && !renewing && !giving && !form && !closeWindow && !document.hidden && (state.code || fresh)) void refresh();
  }, ASK_AGAIN_MS);
  // Out of sight, nothing typed stays on the screen.
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) return;
    if (giving) return hide();
    closeWindow?.();
    if (form) giveUp();
    return undefined;
  });
})();
