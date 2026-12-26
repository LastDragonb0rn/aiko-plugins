"""Tools for the Aiko plugin registry.

The registry hosts no plugin bytes. A listing names a GitHub release of the
plugin's own repository and pins its package by SHA-256 and size; the index
Core reads is generated from the listings and signed.
"""

INDEX_SCHEMA = "aiko.registry.index/1"
ROOT_SCHEMA = "aiko.registry.root/2"
PART_SCHEMA = "aiko.registry.part/2"
RATINGS_SCHEMA = "aiko.registry.ratings/1"
PLUGIN_SCHEMA = "aiko.registry.plugin/1"
VERSION_SCHEMA = "aiko.registry.version/1"

# The workflow that builds and attests every listed package. A package built
# by anything else is refused (`ingest.py`, `check.py`).
RELEASE_WORKFLOW = "LastDragonb0rn/aiko-plugins/.github/workflows/plugin-release.yml"
REGISTRY_REPO = "LastDragonb0rn/aiko-plugins"

LANGUAGES = ("en", "uk", "ru")

# The store's shelves, by what a plugin is for (`plugin.json` "category").
# A listing without one sits under "other".
CATEGORIES = ("games", "fun", "useful", "pc", "other")
PACKAGE_SUFFIX = ".aiko"
