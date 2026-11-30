"""Release hygiene: the version the project declares is the one the changelog describes, and the
READMEs describe the project the way its owner wants.

OptIcon's CI gates on the same version check; a release whose version, changelog entry and tag
disagree is the kind of drift nobody notices until a user reports it.
"""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

from bnrr.cli import DEFAULT_BUILDS, latest_build
from bnrr.model import load_snapshot

ROOT = Path(__file__).resolve().parent.parent

# The owner's rule (2026-11-30): a reference database says what it is and which game build its data
# was unpacked from. It does not proclaim that it does not modify / inject into / automate the game.
FORBIDDEN_PHRASES = ("不修改", "不注入", "不自动化", "改变游戏进程", "接入游戏进程",
                     "does not modify", "inject", "automate the game", "attach to the game process")
PUBLIC_COPY = ("README.md", "README_EN.md", "bnrr/site/labels.py")


def test_pyproject_version_is_the_newest_changelog_entry():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    headings = re.findall(r"^## \[(.+?)\]", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
    assert headings[0] == "Unreleased", headings  # the draft section always stays on top
    assert re.fullmatch(r"\d+\.\d+\.\d+", version), version
    assert headings[1] == version, (version, headings)


def test_readmes_name_the_snapshot_version():
    meta = load_snapshot(latest_build(DEFAULT_BUILDS)).meta
    for name in ("README.md", "README_EN.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert f"**{meta['game_version']}**" in text[:3000], (name, meta["game_version"])
        assert str(meta["steam_build_id"]) in text[:3000], (name, meta["steam_build_id"])


def test_public_copy_does_not_disclaim_modding():
    for name in PUBLIC_COPY:
        text = (ROOT / name).read_text(encoding="utf-8").lower()
        hits = [phrase for phrase in FORBIDDEN_PHRASES if phrase.lower() in text]
        assert hits == [], (name, hits)
