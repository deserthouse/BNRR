"""Shared fixtures: the committed snapshot and a site built from it once per test session."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from bnrr.cli import DEFAULT_BUILDS, latest_build
from bnrr.model import Model, load_snapshot


@pytest.fixture(scope="session")
def snapshot_dir() -> Path:
    return latest_build(DEFAULT_BUILDS)


@pytest.fixture(scope="session")
def model(snapshot_dir) -> Model:
    return Model(load_snapshot(snapshot_dir))


@pytest.fixture(scope="session")
def site(tmp_path_factory, snapshot_dir) -> Path:
    from bnrr.site import build_site

    out = tmp_path_factory.mktemp("site")
    summary = build_site(snapshot_dir, out)
    (out / "_summary.json").write_text(json.dumps(summary), encoding="utf-8")
    return out


def chromium_installed() -> bool:
    """Whether Playwright and its headless Chromium are on disk, read from the driver's own browser list. Starting
    the engine to find out would collide with the loop the pytest plugin keeps running."""
    try:
        import playwright
    except ImportError:
        return False
    browsers = Path(playwright.__file__).parent / "driver" / "package" / "browsers.json"
    revision = next(b["revision"] for b in json.loads(browsers.read_text(encoding="utf-8"))["browsers"] if b["name"] == "chromium-headless-shell")
    default = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ms-playwright" if os.name == "nt" else Path.home() / ".cache" / "ms-playwright"
    return (Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or default) / f"chromium_headless_shell-{revision}").is_dir()


@pytest.fixture(scope="session")
def need_chromium():
    """A test that drives a real browser asks for this: it is skipped on a machine without the engine, and fails
    on CI, where the runner is told to install it."""
    if os.environ.get("CI"):
        return
    if not chromium_installed():
        pytest.skip("Chromium for Playwright is not installed: python -m playwright install chromium (see requirements-ci.txt)")
