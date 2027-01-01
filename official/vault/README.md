# Vault

Keeps your passwords and codes. Aiko gives them to you and never knows them.

Source: [`official/vault`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/vault). Licence: MIT.
Everything that touches a secret is in this folder. Nothing is built or minified: the page that runs is the page you read here.

## What it does

You type a secret into the vault's page. It is locked at once and lies in the system's own credential store, on your home computer.
When you ask Aiko for it, the vault's page opens on your device and asks for a six-digit code, a face or a finger. Then the value is
on the screen for half a minute, and, if you asked for it, Aiko's voice says it. Her brain, the chat and the log never get it.

A switch on the page, off at first, also copies the value to that device's clipboard as soon as you confirm it, for a minute.

## How it works

```mermaid
flowchart LR
    You -->|code, secrets| Page[The vault's page on your device]
    Page <-->|sealed: Aiko carries it and cannot read it| Core[Aiko's Core]
    Core <-->|the same sealed messages| Vault[The vault, a process of its own]
    Vault <-->|locked values| Store[The system's credential store]
    Core -->|names only, «was it given?»| Brain[Aiko's brain]
    Vault -.->|once, only if you asked to hear it| Voice[Aiko's voice]
```

A value is locked by a key, and the key by two things together: your code and 32 random bytes that only your device has. On
the device these bytes lie masked by the code, so a copy of the device alone does not tell whether a guess is right. A copy of the
home computer's store alone lacks the bytes.

```mermaid
sequenceDiagram
    participant Y as You
    participant P as The page
    participant A as Aiko
    participant V as The vault
    Y->>A: «Tell me the door code»
    A->>V: begin: this secret, on this device
    A->>P: opens the page
    P->>V: hello: both make a new key
    Y->>P: the code
    P->>V: sealed: the code and the device's bytes
    V->>V: counts the try, then checks it
    V->>P: sealed: the value
    P->>Y: on the screen, 30 seconds
```

Five wrong codes in a row lock the vault for a minute, the next five for ten minutes, then for an hour, six hours, a day. The page
says how many wrong codes there were since the last right one.

| File | What is in it |
|---|---|
| [`vault.py`](server/aiko_vault/vault.py) | The values: how they are locked and where they lie |
| [`vault_step.py`](server/aiko_vault/vault_step.py) | The code, the tries, the devices, a face or a finger |
| [`pages.py`](server/aiko_vault/pages.py), [`service.py`](server/aiko_vault/service.py) | All that the page may ask, and all that Core may ask |
| [`seal.py`](server/aiko_vault/seal.py), [`seal.js`](server/aiko_vault/seal.js) | The sealed messages, on both ends |
| [`page.html`](server/aiko_vault/page.html), [`page.js`](server/aiko_vault/page.js), [`words.js`](server/aiko_vault/words.js) | The page and its words in five languages |
| [`vault_names.py`](server/aiko_vault/vault_names.py) | Which secret your words name |
| [`vault_traces.py`](server/aiko_vault/vault_traces.py) | After a secret was given: looks whether it was left in one of Aiko's files |

## What it takes from Core and what it gives

Every call is described in the [SDK reference](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/sdk/PLUGINS.md). «Gives» is what the
vault hands to Core, «takes» is what it gets back. These are all of them; `ctx.vault` is there for this plugin alone.

| Call | Gives | Takes |
|---|---|---|
| `ctx.vault.serve` | answers to the requests in the next table | those requests |
| `ctx.vault.names` | the file `vault.json`: the names and dates of the secrets, no values | where that file lies |
| `ctx.vault.look_in` | nothing | where Aiko's logs, memory and chats lie, to look for a value left there |
| `ctx.add_app` | its page | the page's sealed messages, whose device sent them, and whether the way to it is protected |

## What leaves the computer

The vault has no network. What it sends goes through Core to your own device, sealed. A value said aloud is made into speech by the voice you
chose for Aiko.

With «Copy a secret to the clipboard at once» on, the page gives the value, after a right code, face or finger, to the Aiko app on
your device in the open, since a page cannot write to the clipboard by itself. The app puts it there marked as a secret, so that Windows keeps it
out of the clipboard's history and of its copy in the cloud, and takes it away after a minute, unless you have copied something else by then. With the
switch off the app never sees a value. Only an app on Windows, macOS, Linux or Android can do it; elsewhere there is no switch.

## Permissions

None to choose. Core gives this one plugin the system's credential store, and lets it read Aiko's logs, memory and chats, but
none of the files with her keys.

## Its data

The locked values lie in the credential store, the names in `vault.json`. If you kept secrets in Aiko
before the vault was a plugin, it opens them with the same code and devices. If you take the vault away, both stay and stay locked: install it again and
your code opens them. «Erase the vault» on its page, on the home computer, removes them for good.

## Its own API

There is no other way in or out.

| Core asks | The vault answers |
|---|---|
| `available`, `ready`, `has_biometry` | Yes or no: is there a safe store, is a code set, does a face or a finger open it on this device |
| `names`, `find` | Names and dates; never a value |
| `begin` | A secret was asked for: an id and how long it waits |
| `wait` | How it ended, and the value, once, only if you asked to hear it |
| `seen` | Whether the page has the value on the screen |
| `cancel`, `end` | Nothing |
| `forget_device` | Whether nothing of a device you took away is left |
| `offer`, then `confirmed` | A new version of the vault is there; whether your code confirmed that very package |

| The page asks, sealed | The vault answers, sealed |
|---|---|
| `state` | What is set, the names, which secret waits on this device, how many wrong codes there were, which new version waits |
| `setup`, `code`, `edit`, `admit`, `ask_in` | Done, or why not and how many tries are left |
| `update` | The code confirms the new version that is on the screen |
| `enrol`, `drop_key` | A face or a finger is on or off here |
| `to_sign`, then `by_key` | What the device's key signs, then what a right code would get |
| `add`, `change`, `remove`, `erase` | Done, or why not |
| `knows` | Whether bytes the app kept before there was this page fit. Of masked bytes it always says no |
| `give`, then `shown`; or `cancel` | The value of the one secret that waits, for a right code |

## A new version

One bad version would reach every vault, so none is installed silently. The vault that runs shows the new version, its commit and its SHA-256, and
says which one is installed now, warns if the new one is older, and asks for your code; until then the new one gets nothing. If you take the vault away and install it anew, there is nobody to ask: check it first.

## How to check it

1. The vault's page in the store leads to the commit it was built from; the window for a new version shows its commit and SHA-256.
2. `gh attestation verify vault-<version>.aiko --repo LastDragonb0rn/aiko-plugins` says that GitHub built it from that commit.
3. `git checkout <commit>`, then `python official/vault/check.py` compares every file on your computer with the open code. It needs
   nothing of Aiko's, and names every file that is not in the open code, compiled ones too. Give it a `.aiko` file and it compares that.

## Build and test

Nothing to build: what is in this folder is what goes into the package, and packing it twice gives the same bytes:

```bash
uv run aiko-registry pack official/vault   # the package, to compare its SHA-256
python official/vault/check.py             # the installed vault against this folder
```

What a tester checks before a release is in [CASES.md](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/official/vault/CASES.md). The automatic tests
are in [`tests`](https://github.com/LastDragonb0rn/aiko-plugins/tree/main/official/vault/tests): they try what this page promises on
the vault itself, with made-up secrets, without Aiko. They need Node, for the page's own code:

```bash
uv run --no-project --with ./sdk --with cryptography --with pytest pytest -q official/vault/tests
```

How the vault and Aiko's Core fit together is tested in Aiko's own repository, which is not open.

## What it cannot promise

- **Aiko carries what she cannot read, but the frame around the page is hers and closed.** A Core made to cheat could show you another page. Reading
  this code does not rule that out.
- **Six digits hold because the tries are counted.** Somebody who has a copy of your device's storage *and* of the home computer's store can
  guess the code on their own machine. If a face or a finger is on, both copies open the values without it.
- While a value is in the clipboard, every program on that device can read it, and one made to collect clipboards can ignore the mark. On a Mac,
  Apple's shared clipboard may hand it to your other Apple devices. On Android the clipboard is emptied after a minute even if you have copied something else
  since: Android does not tell an app in the background what is there.
- Another program of the same user on the home computer can read the credential store. It finds locked values.
- Only on Windows is there a wall made by the system between the vault and other plugins nobody reviewed.
- A code nobody remembers cannot be looked up. A face or a finger can set a new one; without them the vault can only be erased.

Found a hole? [Report it privately](https://github.com/LastDragonb0rn/aiko-plugins/blob/main/SECURITY.md).
