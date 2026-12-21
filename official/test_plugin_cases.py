"""Every official plugin has its own regression cases (roadmap 6.5.8).

`official/<plugin>/CASES.md` lists what a tester checks before a release and
in every full regression; a plugin without it, or a case id used twice,
fails here.
"""

import re
from pathlib import Path

HERE = Path(__file__).parent
ROW = re.compile(r"^\| ([A-Z]{2}\d+) \|", re.MULTILINE)


def plugins() -> list[Path]:
    return sorted(p for p in HERE.iterdir() if (p / "plugin.toml").exists())


def test_every_official_plugin_has_cases():
    missing = [p.name for p in plugins() if not (p / "CASES.md").exists()]
    assert not missing, f"no CASES.md in: {', '.join(missing)}"


def test_case_ids_are_unique_and_every_file_has_some():
    seen: dict[str, str] = {}
    for plugin in plugins():
        ids = ROW.findall((plugin / "CASES.md").read_text(encoding="utf-8"))
        assert ids, f"{plugin.name}/CASES.md has no cases"
        for case in ids:
            assert case not in seen, f"{case} in {plugin.name} and {seen[case]}"
            seen[case] = plugin.name
