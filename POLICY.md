# Listing policy

What gets into the Aiko plugin store, and what happens when something that got
in should not have. Each rule says whether a tool checks it or a person does.

## 0. What a listing is not

**A code plugin is a program running inside Aiko, with everything Aiko can
reach: the microphone, the screen, her memory, voice prints, your files.** A
plugin with a part on the PC can press keys and start programs there. The
registry proves that the bytes you install are the bytes built from a given
commit by the shared workflow, and that nobody swapped them on the way. A
version marked *reviewed* means a maintainer read that version's code. Nothing
more: a listing is not an endorsement.

## 1. What is listed

| Rule | Checked by |
|---|---|
| Valid `plugin.toml`; the listing says what the manifest says (id, version, aiko_api, kind, experimental, device part, permissions). | `verify` |
| Source is a public GitHub repository; the package is a release asset of **that** repository, named `<id>-<version>.aiko`. | `validate`, `verify` |
| The package was built by `plugin-release.yml` of this registry, attested by GitHub, from the commit the listing names. | `verify` (`gh attestation verify --signer-workflow`) |
| Digest and size match. At most 64 MiB. | `validate`, `verify` |
| Licence on `policy/licenses.json`. | `validate` |
| Id is valid, not reserved (`policy/reserved-ids.json`), not confusable with a listed one. | `validate`; confusable: maintainer |
| Name and description in English, Ukrainian and Russian. | `validate` |
| `[dependencies] python` only as exact pins (`name==version`, the whole set); Core installs them as digest-checked wheels from PyPI and the listing carries the finding `python-packages`. | `verify` |
| The code scan's findings are recorded in the listing; no obfuscated code (long encoded blobs decoded at run time). | `verify` (`aiko_registry/scan.py`) |
| Every internet address in the code is declared in `[permissions] network`. | scan finding `undeclared-network`, maintainer |
| It does what its description says, and asks only for permissions it uses. | maintainer |
| It sends nothing anywhere it does not say, and keeps the person's data on their machine. | maintainer |

## 2. Review

Every new version is a pull request. The maintainer reads the diff between the
previously listed commit and the new one, with extra care for: `subprocess`,
`eval`/`exec`, network addresses, writing outside the plugin's `data_dir`,
anything in `device/` (runs on the person's PC), and downloads at run time
(each must be pinned by hash). A version merged after that reading is marked
`"review": "reviewed"`; the store shows the rest as not reviewed.

Official plugins (`official/`) are reviewed by whoever merges into `official/`.

## 3. What the store shows

- **Verified** (green): an official plugin, or a version a maintainer reviewed.
- **Not reviewed** (yellow): nobody from Aiko has read this version yet; it asks
  before it installs.
- **Risky** (red): not reviewed, and it runs a part on the person's PC or the
  scan found something (`runs-programs`, `dynamic-code`, `native-code`,
  `undeclared-network`). It warns before it installs.
- Chips for what it can do: controls this PC (`device`), sees the screen,
  spends money (`gpu`), uses the internet, and each scan finding.
- An update that asks for more than the installed version had asks again.

## 4. Versions are immutable

A listed version is never re-released with other bytes; a fix is a new version.
`ingest` refuses a changed asset for a listed version, and the release workflow
refuses to replace an asset.

## 5. Taking something back

- **Revoke** a version: add `{"id", "version", "reason"}` to `revocations.json`.
  The next index leaves it out, and Cores turn it off where it is installed and
  show the reason. Use it for malware, data leaks, or a version that breaks Aiko.
- **Delist** a plugin: remove its folder. Installed copies stay; use revocation
  as well when they must stop.
- A repository that changes owner, or a release whose bytes change, is
  revoked until the new owner is known.
