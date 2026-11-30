"""Shared fixtures: the committed snapshot and a site built from it once per test session."""
from __future__ import annotations

import json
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
