"""Command line entry point: ``python -m bnrr <command>``."""
from __future__ import annotations

import argparse
import functools
import http.server
import sys
from pathlib import Path
from typing import List, Optional

from . import gamefiles
from .extract import dump_json, extract
from .model import snapshot_order

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BUILDS = REPO_ROOT / "data" / "builds"
DEFAULT_OUT = REPO_ROOT / "dist"


def latest_build(builds_root: Path) -> Path:
    """The newest snapshot directory, ordered by game version then Steam build id."""
    builds = sorted((p for p in builds_root.iterdir() if (p / "meta.json").is_file()), key=snapshot_order)
    if not builds:
        raise SystemExit(f"no build snapshots under {builds_root}; run: python -m bnrr extract")
    return builds[-1]


def _snapshot(path_text: str) -> Path:
    path = Path(path_text)
    if not (path / "meta.json").is_file():
        raise SystemExit(f"{path} is not a build snapshot (meta.json missing)")
    return path


def _cmd_extract(args) -> int:
    game_dir = gamefiles.resolve_game_dir(args.game_dir)
    out = extract(game_dir, args.out)
    print(f"extracted {game_dir} -> {out}")
    return 0


def _cmd_build(args) -> int:
    from .site import build_site

    build = args.build or latest_build(DEFAULT_BUILDS)
    summary = build_site(build, args.out, url_prefix=args.url_prefix)
    print(f"built {summary['pages']} pages from {build.name} -> {args.out}")
    return 0


def _cmd_diff(args) -> int:
    from .diff import diff_snapshots

    result = diff_snapshots(args.older, args.newer)
    if args.out:
        dump_json(args.out, result)
    print(result["summary_text"])
    return 0


def _cmd_check(args) -> int:
    from .model import Model, load_snapshot

    build = latest_build(DEFAULT_BUILDS)
    snapshot = load_snapshot(build)
    report = Model(snapshot).validate()
    print(f"snapshot {build.name}: {report['summary']}")
    for warning in report["warnings"]:
        print(f"  warning: {warning}")
    try:
        files = gamefiles.GameFiles(gamefiles.resolve_game_dir(None))
    except gamefiles.GameNotFoundError as exc:
        print(f"installed game not checked ({exc})")
        return 0 if report["ok"] else 1
    current = files.fingerprints()
    changed = sorted(name for name, digest in snapshot.meta["source_sha256"].items() if current.get(name) != digest)
    if changed:
        print("installed game differs from the snapshot; run: python -m bnrr extract. changed: " + ", ".join(changed))
        return 1
    print("installed game matches the snapshot")
    return 0 if report["ok"] else 1


def _cmd_update(args) -> int:
    """The whole after-a-game-update routine in one go: extract, check, build, test; stops at the first failure."""
    steps = [("extract", lambda: _update_extract(args)), ("check", lambda: _cmd_check(args)), ("build", lambda: _cmd_build(args))]
    if not args.no_tests:
        steps.append(("test", lambda: _run_pytest()))
    for name, step in steps:
        code = step()
        if code:
            print(f"update stopped: {name} failed (exit {code})")
            return code
    return 0


def _update_extract(args) -> int:
    out = extract(gamefiles.resolve_game_dir(args.game_dir), DEFAULT_BUILDS)
    print(f"extracted -> {out}")
    return 0


def _run_pytest() -> int:
    import pytest

    return int(pytest.main([str(REPO_ROOT / "tests"), "-q", "-p", "no:cacheprovider"]))


def _cmd_serve(args) -> int:
    if not (args.dir / "index.html").is_file():
        raise SystemExit(f"{args.dir} has no index.html; run: python -m bnrr build")
    handler = functools.partial(_NoCacheHandler, directory=str(args.dir))
    try:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    except OSError as exc:
        raise SystemExit(f"cannot listen on port {args.port} ({exc.strerror}); try another --port") from exc
    print(f"serving {args.dir} at http://127.0.0.1:{server.server_address[1]}/ (Ctrl+C to stop)", flush=True)
    server.serve_forever()
    return 0


class _NoCacheHandler(http.server.SimpleHTTPRequestHandler):
    """Static file handler that never caches, so rebuilt pages show up on refresh."""

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):  # keep the console quiet during review sessions
        pass


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="bnrr", description="Battle Nations reference database tools")
    commands = parser.add_subparsers(dest="command", required=True)

    p = commands.add_parser("extract", help="snapshot the installed game into data/builds/<build id>")
    p.add_argument("--game-dir", help="game install directory (default: auto-detect via Steam)")
    p.add_argument("--out", type=Path, default=DEFAULT_BUILDS, help="snapshots root")
    p.set_defaults(run=_cmd_extract)

    p = commands.add_parser("build", help="generate the static site from a snapshot")
    p.add_argument("--build", type=_snapshot, help="snapshot directory (default: latest)")
    p.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output directory")
    p.add_argument("--url-prefix", default="", help="path between the site root and this site, e.g. /bnrr")
    p.set_defaults(run=_cmd_build)

    p = commands.add_parser("diff", help="list numeric differences between two snapshots")
    p.add_argument("older", type=_snapshot)
    p.add_argument("newer", type=_snapshot)
    p.add_argument("--out", type=Path, help="also write the result as JSON")
    p.set_defaults(run=_cmd_diff)

    p = commands.add_parser("check", help="validate the latest snapshot and compare it with the installed game")
    p.set_defaults(run=_cmd_check)

    p = commands.add_parser("update", help="after a game update: extract, check, build and test in one go")
    p.add_argument("--game-dir", help="game install directory (default: auto-detect via Steam)")
    p.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output directory")
    p.add_argument("--url-prefix", default="", help="path between the site root and this site, e.g. /bnrr")
    p.add_argument("--no-tests", action="store_true", help="skip the test suite")
    p.set_defaults(build=None, run=_cmd_update)

    p = commands.add_parser("serve", help="serve a built site locally for review")
    p.add_argument("--dir", type=Path, default=DEFAULT_OUT)
    p.add_argument("--port", type=int, default=8787)
    p.set_defaults(run=_cmd_serve)

    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except gamefiles.GameNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
