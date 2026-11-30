"""Release hygiene: the version the project declares is the one the changelog describes.

OptIcon's CI gates on the same thing; a release whose version, changelog entry and tag disagree is
the kind of drift nobody notices until a user reports it.
"""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_pyproject_version_is_the_newest_changelog_entry():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    headings = re.findall(r"^## \[(.+?)\]", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
    assert headings[0] == "Unreleased", headings  # the draft section always stays on top
    assert re.fullmatch(r"\d+\.\d+\.\d+", version), version
    assert headings[1] == version, (version, headings)
