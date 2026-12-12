# Security

## Reporting

A plugin that does harm, or a problem in the registry's tools or workflows:
open a [security advisory](https://github.com/LastDragonb0rn/aiko-plugins/security/advisories/new)
(private), not an issue. A harmful version is revoked first and discussed after.

## Keys

- The index is signed with Ed25519. Public keys: `keys/index-keys.json`, and the
  same list compiled into Core (`companion/pluginhost/registry.py`).
- The private key is the `AIKO_REGISTRY_SIGNING_KEY` secret of the
  `github-pages` environment, used only by `publish.yml`. It is in no file and on
  no machine.
- **Rotating**: make a key pair (`aiko-registry keygen`), add the public key to
  `keys/index-keys.json` and to Core, ship that Core, then switch `active` and the
  secret. A lost or leaked key is rotated the same way; Cores that have not
  updated keep the last index they trusted.

## What Core checks

1. The index signature, by a compiled-in key.
2. The serial: never older than an index it has already accepted.
3. The package: SHA-256 and size from the index, https only, at most 64 MiB.
4. Revocations: a revoked version is turned off where installed.

What Core does not check: whether the plugin's code is good. See POLICY.md §0.
