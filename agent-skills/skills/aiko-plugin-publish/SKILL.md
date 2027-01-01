---
name: aiko-plugin-publish
description: Release an Aiko plugin and list it in Aiko's plugin store, or release a new version of one. Use when someone wants to publish, release, submit or update an Aiko plugin.
---

# Put an Aiko plugin in the store

## Where the files are

Paths here are in the public repository `LastDragonb0rn/aiko-plugins`. Work
from a fresh checkout beside the plugin, never from memory (the SDK grows
every week), and read a file there before you rely on it:

```bash
git clone --depth 1 https://github.com/LastDragonb0rn/aiko-plugins   # or: git -C aiko-plugins pull
```
Step 6 of `docs/WRITING.md` is the way, "Listing a plugin" in `README.md` has
the details, and `POLICY.md` is what a maintainer checks.

Everything here is public and a released version can never be changed. Get the
person's yes before you make the repository public, push a tag or open the pull
request.

## Before the tag

- `uv run pytest` and `aiko-registry check` pass (skill `aiko-plugin-test`).
- The README has every part of the template's, and is true: what leaves the
  computer, each permission and why, its data.
- No key, token, address or name of the person is in the files or in the git
  history.
- `version` in `plugin.toml` is raised, and the tag will be exactly
  `v<version>`.
- `.github/workflows/release.yml` is the template's. The store takes only what
  that shared workflow built, never a package made by hand.

## The listing

Push the tag, wait until the release has its `.aiko` file, then in a fork of
`aiko-plugins`:

```bash
uv run aiko-registry ingest OWNER/REPO v1.0.0   # needs gh, signed in
uv run aiko-registry validate
```

For a new plugin finish `plugins/<id>/plugin.json`: name and description in
English, Ukrainian and Russian, the licence, `category`, and `wishes` (short
phrases people say when they need it, so that she can offer it herself).
`plugins/wikipedia/plugin.json` is an example. Never edit the file in
`versions/` by hand.

Ukrainian and Russian speak to the user formally («ви», «вы»), and a word about
the character has both forms: `{She|He}`, `{она|он}` ("Writing a plugin" in
`README.md`). Have a speaker look at them when you can.

Open one pull request with the template's answers. A new version later is the
same, and a pull request of one file.

## Done when

The pull request's checks are green. Until a maintainer merges it the plugin is
not in the store; say so.
