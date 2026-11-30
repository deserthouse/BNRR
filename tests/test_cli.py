"""The ``update`` command chains the after-a-game-update steps and stops at the first failure."""
from __future__ import annotations

import pytest

from bnrr import cli


def _fake(monkeypatch, results, calls):
    monkeypatch.setattr(cli.gamefiles, "resolve_game_dir", lambda explicit: "game")
    monkeypatch.setattr(cli, "extract", lambda game_dir, root: calls.append("extract") or root / "x")

    def step(name):
        def run(args):
            calls.append(name)
            return results.get(name, 0)
        return run
    monkeypatch.setattr(cli, "_cmd_check", step("check"))
    monkeypatch.setattr(cli, "_cmd_build", step("build"))
    monkeypatch.setattr(cli, "_run_pytest", lambda: calls.append("test") or results.get("test", 0))


def _args(**extra):
    return cli.main(["update", *sum((["--" + k.replace("_", "-")] if v is True else ["--" + k.replace("_", "-"), str(v)]
                                     for k, v in extra.items()), [])])


def test_update_runs_every_step_in_order(monkeypatch, tmp_path):
    calls = []
    _fake(monkeypatch, {}, calls)
    assert _args(out=tmp_path / "dist") == 0
    assert calls == ["extract", "check", "build", "test"]


def test_update_stops_at_the_first_failing_step(monkeypatch, tmp_path):
    calls = []
    _fake(monkeypatch, {"check": 1}, calls)
    assert _args(out=tmp_path / "dist") == 1
    assert calls == ["extract", "check"]  # nothing is built or tested on top of a bad snapshot


def test_update_can_skip_the_tests(monkeypatch, tmp_path):
    calls = []
    _fake(monkeypatch, {}, calls)
    assert _args(out=tmp_path / "dist", no_tests=True) == 0
    assert calls == ["extract", "check", "build"]


def test_update_reports_a_failing_test_run(monkeypatch, tmp_path):
    calls = []
    _fake(monkeypatch, {"test": 1}, calls)
    assert _args(out=tmp_path / "dist") == 1
    assert calls == ["extract", "check", "build", "test"]
