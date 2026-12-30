# Vault trial

A trial of the open vault: a page and a process of its own talk in sealed messages, and the closed part of Aiko carries them without being able to read them.

Source: [`trials/vault-trial`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/trials/vault-trial). Licence: MIT. It is not in the store and is not the vault: it keeps a made-up value in memory only. Never type a real password into it.

## What it does

You lock a made-up value with a made-up six-digit code, then open it again. The page also shows what the frame and the process may and may not do on this device, each thing tried for real. That answers, before any real secret is moved, whether the vault can live in a plugin at all.

## How it works

```mermaid
flowchart LR
    P["Page in the frame<br/>open: page.html, seal.js"] <-->|sealed| A["Aiko app and Core<br/>closed"]
    A <-->|sealed| V["Process of its own<br/>open: seal.py, box.py"]
    A --- K[("On this device:<br/>its bytes, masked by the code")]
    V --- M[("In memory:<br/>the locked value")]
```

```mermaid
sequenceDiagram
    participant P as Page (open)
    participant C as App and Core (closed)
    participant V as Process (open)
    P->>C: hello
    C->>V: hello
    V-->>P: session, one-time key
    Note over P,V: ECDH P-256, HKDF-SHA256: one AES-256-GCM key each way
    P->>P: code + kept bytes give this device's bytes
    P->>C: number, iv, data (code and device's bytes inside)
    C->>V: the same
    V->>V: counts the try, opens the lock
    V-->>P: number, iv, data (the value inside)
```

- **The seal** ([`seal.js`](server/vault_trial/seal.js), [`seal.py`](server/vault_trial/seal.py)): both sides make a one-time key for each talk. A message has its direction and number bound in, so it cannot be carried twice or turned round, and is filled up to 1 KB steps, so a wrong code and a value given look the same from outside.
- **The lock** ([`box.py`](server/vault_trial/box.py)): the key of the value is made from the code (scrypt) and 32 random bytes of the device together. Five wrong codes shut it.
- **The device's bytes**: a page in Aiko's frame has no storage of its own, so the closed app has to keep them. It gets them masked by the code (PBKDF2, 600,000 rounds). Every code, right or wrong, unmasks to some 32 bytes, so from the kept bytes alone a guess cannot be checked.
- **The page** ([`page.html`](server/vault_trial/page.html)) carries its own policy that allows it no address at all. The frame by itself does not stop a page from sending something to the internet.

### What it does not prove

- **A dishonest Core is not kept out.** Core hands over the page and carries the first keys. One that is made to cheat can show another page, or put its own keys in the middle and read everything. This trial keeps out logs, memory dumps, backups and anybody who reads what is carried. The test `test_a_carrier_that_swaps_the_keys_reads_everything` holds that limit in the open.
- **Six digits are few.** Whoever has both the masked bytes from the device and the locked value from the vault's store can try a million codes at home. Each half alone is useless.
- **The process is not behind a wall.** Core's limits stop plain Python code, not code that calls the system through `cffi`, and the page shows that («native libraries through cffi: allowed»). This plugin's code is open and does not do it; a stranger's plugin could.
- **A finger or a face** does not come with a code, so there is nothing to mask the bytes with: that needs a key inside the phone's hardware, which only the closed app can reach.

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the plugin hands to Core, «takes» is what it gets back.

| Call | Gives | Takes |
|---|---|---|
| `ctx.add_app` | the page, its name | the page's messages, sealed |
| `ctx.data_dir` | nothing | the name of its folder, only to try whether a file outside it can be read |

The page uses `aiko.call` (carries a message), `aiko.keep` and `aiko.kept` (the masked bytes on this device).

## What leaves the computer

Nothing. The process may open no connection and the page's policy allows no address.

## Permissions

None. It has to run in Core's sandbox (a process of its own), which is what an imported package gets by itself.

## Its data

The value is in memory only: a restart of Core forgets it. The app keeps one entry on the device, `aiko.device`, the masked bytes. The button that removes the plugin erases it on the device where it is pressed; on other devices, and when the plugin is removed another way, it stays. Without the value it opens nothing.

## Its own API

**In the open, readable by Core**

| Request | Fields | Answer |
|---|---|---|
| `hello` | none (`op` only) | `protocol`, `session`, `key`: the process's one-time public key |
| `sealed` | `op`, `session`, `key`: the page's one-time public key, `n`: the message's number, `iv`, `data`: the sealed message | `n`, `iv`, `data`; or `gone` when the message was not accepted, with no reason |

**Inside the seal, for the page and the process only**

| `op` | Fields | Answer |
|---|---|---|
| `setup` | `code`, `share`: the device's bytes, `value` | `ok`, or `reason`: `full`, `bad` |
| `open` | `code`, `share` | `ok` and `value`, or `reason`: `wrong` with `left`, `locked`, `empty`, `bad` |
| `forget` | none | `ok` |
| `limits` | none | what the process may not do, see [`limits.py`](server/vault_trial/limits.py) |

## Build and test

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins
cd aiko-plugins
uv run aiko-registry pack trials/vault-trial -o /tmp/vault-trial.aiko
uv run --no-project --with ./sdk --with cryptography --with pytest pytest -q trials/vault-trial/tests
```

Nothing is built: the package holds the sources as they are. Import the file in the app under Settings → Plugins, turn it on and open it from Apps. The tests run the page's real `seal.js` in Node against the process, with a carrier in between that writes down everything it sees. From a Core checkout (`cd <aiko>/server && PYTHONPATH=. uv run pytest <aiko-plugins>/trials/vault-trial/tests`) they also run it in Core's real sandbox. What a person checks by hand is in [`CASES.md`](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/trials/vault-trial/CASES.md).
