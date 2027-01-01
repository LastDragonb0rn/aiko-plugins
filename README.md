# aiko-plugins

The catalogue the Aiko plugin store reads.

**This repository hosts no plugin bytes.** A listing says: this plugin, this
version, this GitHub release of the plugin's own repository, this exact
SHA-256 and size. Core downloads the package from the author's release and
refuses anything whose digest is not the one listed. Every package was built
by one workflow, [`plugin-release.yml`](.github/workflows/plugin-release.yml),
and GitHub's build attestation proves which commit it was built from.

## Get the SDK

Everything a plugin needs is one package, [`aiko-sdk` on PyPI](https://pypi.org/project/aiko-sdk/):
the plugin API (`aiko.sdk`, and `aiko.device` for a part that runs on the PC
with the Aiko app). You do not need Aiko itself to write and test a plugin.

```
pip install aiko-sdk                     # or: uv add aiko-sdk
pip install "aiko-sdk>=1.24,<2"          # pin the API your plugin.toml declares (aiko_api)
```

- A new version is published to PyPI by itself whenever Aiko's plugin API
  changes ([`sdk-release.yml`](.github/workflows/sdk-release.yml)), so
  `pip install -U aiko-sdk` always gives the newest API.
- Without PyPI, straight from this repository:
  `pip install "aiko-sdk @ git+https://github.com/LastDragonb0rn/aiko-plugins#subdirectory=sdk"`.
- Start from the guide [docs/WRITING.md](docs/WRITING.md) and the starter
  [`template/`](template); every call is in the reference
  [sdk/PLUGINS.md](sdk/PLUGINS.md); [`official/`](official) has worked examples.

## Write one with a coding agent

Claude Code, Codex and other agents can learn to write Aiko plugins from six small skills in
[`agent-skills/`](agent-skills). In Claude Code:

```
/plugin install aiko-plugin-writer --marketplace LastDragonb0rn/aiko-plugins
```

Then say "make me a plugin for Aiko that ...". Codex and the rest: [docs/CODING_AGENTS.md](docs/CODING_AGENTS.md).

## The official plugins

Made by us, sources open. Each README shows how the plugin works, with a diagram: what it
takes from Aiko's Core and what it gives, what leaves the computer, which permissions it asks for
and why, what it keeps and what stays after removal. The same file is inside the package.

**Board and table games**

- [Chess](official/chess/README.md): chess by voice or on a 3D board; she thinks her moves over herself
- [Checkers](official/checkers/README.md): Eastern European draughts, the same way
- [Cards: poker and durak](official/cards/README.md): poker and durak at one table with friends
- [Nardy (long backgammon)](official/backgammon/README.md): long nardy with friends
- [Battleship](official/battleship/README.md): two fleets, two sides
- [Dominoes](official/dominoes/README.md): two to four players, hidden hands
- [Reversi](official/reversi/README.md): you against her, or side against side

**Voice games and fun**

- [Quiz](official/quiz/README.md): a quiz on any topic, she keeps score
- [Cities](official/cities/README.md): each city on the last letter of the one before
- [Guess who I am](official/guess-who/README.md): yes-or-no questions until someone names the character
- [Dice and coin](official/dice/README.md): dice, a coin, a fair pick
- [Cat](official/cat/README.md): a little cat that lives with her

**Watching and playing games**

- [Watches you play](official/watch-game/README.md): she sees your game through OBS and gives hints
- [Knows Apex Legends](official/apex-pack/README.md): what matters in Apex Legends, a text and no code
- [Game body](official/game-body/README.md): she plays a game herself (experimental)

**Songs, books, characters**

- [Singing](official/singing/README.md): she sings and learns songs from your files
- [Books](official/books/README.md): she reads your books aloud
- [Dark lord](official/dark-lord/README.md): Mortimer, a would-be dark lord to talk to, and the example for a character of your own
- [Character cards](official/character-cards/README.md): SillyTavern cards as new characters

**Tools**

- [Wikipedia](official/wikipedia/README.md): she looks things up
- [Runpod: a rented graphics card](official/runpod/README.md): her hearing and voice on a card you rent, when your computer is slow
- [Tailscale: Aiko away from home](official/tailscale/README.md): reach the home computer from anywhere
- [Vault](official/vault/README.md): your passwords and codes; Aiko gives them to you and never knows them

## Trials

Experiments in the open, never released to the store:

- [Vault trial](trials/vault-trial/README.md): can a password vault live in a plugin, so that the closed part of Aiko carries only sealed messages

## What is here

```
plugins/<id>/plugin.json             what the plugin is (names in en/uk/ru, licence, source repo, store shelf, the wishes it answers)
plugins/<id>/versions/<version>.json one release: tag, commit, url, sha256, size, permissions
revocations.json                     versions Core must stop offering and turn off
official/<id>/                       sources of Aiko's own plugins, each with README.md (how it works) and CASES.md (its regression cases)
examples/<id>/                       small whole plugins to copy from, never released to the store
trials/<id>/                         experiments in the open, never released to the store
sdk/                                 the plugin API as a pip package (aiko-sdk on PyPI), generated from Aiko's source
template/                            a starter plugin to copy
docs/WRITING.md                      the guide: write a plugin, test it, put it in the store
docs/CODING_AGENTS.md                the skills for coding agents: what they are, how each agent takes them
agent-skills/                        those skills, one plugin for Claude Code and Codex
.claude-plugin/marketplace.json      the marketplace both install it from
docs/GAME_PACKS.md                   teach Aiko one game with a text and no code
policy/                              reserved ids, licences, size limit, official publishers
keys/index-keys.json                 public keys that sign the index
aiko_registry/                       the tools: pack, validate, ingest, verify, index
.github/workflows/                   release (shared), official release, check, publish, sdk release
```

## The index Core reads

```
https://lastdragonb0rn.github.io/aiko-plugins/v1/index.json
```

It is generated by `aiko-registry index` from the listings and nothing else,
signed by the publish workflow, and served on GitHub Pages. The same file is
kept on the `signed` branch (`v1/index.json`), so it can also be read from git:

```json
{
  "signatures": [{"keyid": "aiko-index-2026a", "sig": "<base64>"}],
  "signed": {
    "schema": "aiko.registry.index/1",
    "serial": 42,
    "plugins": [
      {"id": "dice", "name": {"en": "…", "uk": "…", "ru": "…"}, "description": {…},
       "author": "Aiko", "license": "MIT", "source": "LastDragonb0rn/aiko-plugins",
       "homepage": "…", "tier": "official", "category": "fun",
       "wishes": {"en": ["roll a die", "…"], "uk": [], "ru": []},
       "releases": [{"version": "1.1.0", "aiko_api": ">=1.0,<2.0", "kind": "code",
                     "experimental": false, "device": false, "permissions": {},
                     "review": "reviewed", "published_at": "…", "commit": "…",
                     "url": "https://github.com/…/dice-1.1.0.aiko", "sha256": "…", "size": 1234}]}
    ],
    "revoked": [{"id": "…", "version": "…", "reason": "…"}]
  }
}
```

The same list is also published in parts, for a store of thousands
(`aiko-registry parts`):

```
https://lastdragonb0rn.github.io/aiko-plugins/v2/root.json
https://lastdragonb0rn.github.io/aiko-plugins/v2/parts/<sha256>.json
```

`root.json` is small and signed: the `serial`, what is `revoked`, and the
SHA-256 and size of each part. A part holds up to 512 KB of the same plugin
entries; its name is its hash, so the root's signature covers it, and a reader
downloads only the parts it does not have. Older Cores keep reading `v1`.

- The signature is Ed25519 over `"aiko.registry.index/1\0" + SHA-256(canonical JSON of signed)`
  (sorted keys, no spaces, UTF-8). Core has the public keys compiled in, so the
  index is believed because of the key, not because of the host.
- `serial` is the commit count of the listings. It only grows, and Core refuses
  an index older than one it has already seen.
- `releases` is newest first, one per `aiko_api` range: a Core never picks an
  older release of the same range, so those stay in `plugins/` only. Core installs the newest release whose `aiko_api`
  its SDK satisfies.
- A revoked version is left out of `releases`, and Core turns it off where it is
  installed.

## Listing a plugin

New to plugins? Start with [Write a plugin](docs/WRITING.md) and the
starter [`template/`](template); `pip install aiko-sdk` is all you need to
write and test one.

1. **Put the plugin in a public GitHub repository**: `plugin.toml` at the root
   (or in a folder), the layout from Aiko's `docs/PLUGINS.md`. A licence from
   [`policy/licenses.json`](policy/licenses.json). Python packages go in
   `[dependencies] python`, each pinned `name==version` (the whole set): Core
   installs them as digest-checked wheels from PyPI. Heavy files (models, voices, game clients)
   are downloaded by the plugin at run time, with a pinned hash, never shipped
   in the package (the limit is 64 MiB).
2. **Release it with the shared workflow.** Add `.github/workflows/release.yml`:

   ```yaml
   name: release
   on:
     push:
       tags: ["v*"]
   permissions:
     contents: write
     id-token: write
     attestations: write
   jobs:
     release:
       uses: LastDragonb0rn/aiko-plugins/.github/workflows/plugin-release.yml@main
       # with:
       #   path: my-plugin      # when plugin.toml is not at the root
   ```

   Bump `version` in `plugin.toml`, push the tag `v<version>`. The workflow
   packs the plugin, attests it and attaches `<id>-<version>.aiko` to the
   release. A plugin with an app page keeps the page's source in `page/` with a
   `package.json` whose `build` script writes the built file into `server/`; the
   workflow runs it first. Actions minutes are free in public repositories.
3. **Open a pull request here.** Run

   ```bash
   uvx --from git+https://github.com/LastDragonb0rn/aiko-plugins aiko-registry ingest OWNER/REPO v1.0.0
   ```

   in a clone of this repository (it needs `gh`, signed in). It checks the
   attestation and writes `plugins/<id>/versions/<version>.json`, and for a new
   plugin a `plugin.json` to finish: names and descriptions in English,
   Ukrainian and Russian, the licence, and the store shelf it sits on
   (`category`: `games`, `fun`, `useful`, `pc` or `other`, the default).
   Optionally add `wishes`, the short phrases the plugin answers, per language
   (`{"en": ["keep my passwords"], …}`): Aiko reads them to find the plugin
   when a person asks for something no installed plugin can do (roadmap E40).
   `aiko-registry validate` says what is
   still missing. A new version of a listed plugin is the same command and a
   one-file pull request.

CI checks the listing, downloads the package, compares its digest and size,
re-verifies the attestation, compares the package's `plugin.toml` with the
listing, and scans its code (`aiko_registry/scan.py`): starting programs,
running generated code, native code, internet addresses the manifest does not
declare. The findings go into the listing and the store shows them; an
obfuscated package is refused. Then a maintainer reads the code at the listed commit (see
[POLICY.md](POLICY.md)) and merges; the index is re-signed and published on
merge.

## Ratings

Every listed plugin has one discussion in this repository's **Announcements**
category (only maintainers and the publish workflow open them; anyone can react
and comment). The store's "Rate" button opens it in the browser.

- **A vote** is a 👍 or 👎 reaction on the discussion's first post. One per
  GitHub account, changeable at any time. **A review** is a comment.
- Not counted: the owner of the plugin's source repository on their own
  plugin, bots, accounts younger than 30 days, and an account that gave both.
- Aiko's developers (`maintainers` in `policy/publishers.json`) always count,
  on their own plugins too. A 👍 from one of them marks the plugin
  `"endorsed": true`, shown in the store as "Approved by Aiko's developer".
- Every 6 hours `publish.yml` runs `aiko-registry ratings`, which opens any
  missing discussion and writes the counts beside the index:

```
https://lastdragonb0rn.github.io/aiko-plugins/v1/ratings.json
```

```json
{"signatures": [...], "signed": {"schema": "aiko.registry.ratings/1",
 "generated_at": "2026-12-12T20:17:00Z",
 "plugins": {"chess": {"up": 12, "down": 1, "endorsed": true, "comments": 3, "downloads": 240,
                       "url": "https://github.com/LastDragonb0rn/aiko-plugins/discussions/7"}}}}
```

It is signed by the index keys under its own context
(`"aiko.registry.ratings/1\0"` instead of the index's), and never touches the
index or its serial. `downloads` is the release download counter summed over
the listed packages: it also counts updates and anyone can inflate it, so the
store shows it only as an approximate number. Core sends nothing anywhere to
rate; it only reads this file, and shows no rating when it is missing.

## Official plugins

Aiko's own plugins live in `official/<id>/` and are released by
[`official-release.yml`](.github/workflows/official-release.yml) through the same
shared workflow, with tags `<id>-v<version>`. Bump `version` in a plugin's
`plugin.toml` and merge: the workflow releases every official plugin whose
version is not listed yet, writes the listings and publishes the index.

### Versions

Official plugins move by small steps (owner's rule, 2026-12-24):

- **Patch** (`2.1.4` → `2.1.5`) for every change: fixes, wording, tuning,
  small additions. This is the default.
- **Minor** (`2.1.4` → `2.2.0`) only for a new feature people will notice,
  and rarely.
- **Major** is never raised without the owner's own yes.
- One step per release: no skipped numbers, and versions are plain `X.Y.Z`.
  There are no pre-release or "stage" versions: Core's store offers the
  highest listed release to everyone, so `2.1.5rc1` would reach every user,
  not only the test Core. A change is tried on the test Core as an ordinary
  patch release, and a fix after that check is the next patch.
- A released number is never reused or rolled back (Core would not see it as
  an update).

[`tests/test_versions.py`](tests/test_versions.py) fails on a version that is
not one small step above the highest listed one.

Their tests import Aiko's plugin SDK, so they run from a Core checkout:

```bash
cd <aiko>/server && PYTHONPATH=. uv run pytest <aiko-plugins>/official
```

## The tools

```bash
uv run pytest                        # the tools' own tests
uv run aiko-registry check PATH      # the store's checks on a plugin's own folder
uv run aiko-registry validate        # every listing, revocation and policy rule
uv run aiko-registry pack official/dice -o dice.aiko
uv run aiko-registry verify          # download and check every listed version
uv run aiko-registry index --serial 0   # the unsigned index, to look at
GITHUB_TOKEN=... uv run aiko-registry ratings   # the unsigned vote counts, to look at
```

## Writing a plugin

Plugins import only `aiko.sdk` (and `aiko.device` for a part on the app's PC):
`pip install aiko-sdk` (see [Get the SDK](#get-the-sdk)).

`sdk/` is generated from Aiko's own source; do not edit it here. `official/`
holds worked examples.

**The character's gender.** The owner may switch to a male character, and
Russian and Ukrainian mark gender in the past tense, on short adjectives and
in pronouns. Write any line about the character with `{female|male}`
choices, female first: `"ты {сама|сам} нажа{ла|л}"`, `"{она|он} загадывает"`,
`"{She|He} rolls dice"`. Core (SDK 1.15) resolves them for the active
character in what a plugin publishes or tells the owner, in a game's title
and pitch, and in the plugin's name and description in the store;
`aiko.sdk.gendered(text)` does it for anything else. `tests/test_plugin_gender.py`
checks the official plugins and every listing with a Russian and Ukrainian
dictionary (pymorphy3) and fails on a bare gendered word or feminine pronoun.

**Speaking to the user.** The app says «ви» / «вы» to the user, so a
listing's Ukrainian and Russian name and description, and the words on a
plugin's own page, do too: «Поки ви відійшли», «Кладіть файли у:». What the
user says to her stays in «quotes» («почитай мені…»), and a prompt to the
character may say «ты» to it. `tests/test_formal_address.py` fails on «ти» /
«ты», its forms and singular imperatives in listings and official pages.
