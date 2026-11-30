"""Site tests: a build from the committed snapshot must be complete and internally consistent.

The link checker is itself tested against a page with a deliberately broken link, so a passing crawl
means the crawler really walked the links.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Set, Tuple

import pytest

from bnrr.model import Model
from bnrr.site import DEFAULT_LANG, OTHER_LANG, OutputError, SiteBuilder, build_site

HREF = re.compile(r'(?:href|src)="([^"]+)"')
ID = re.compile(r'\bid="([^"]+)"')


def resolve(site: Path, url: str) -> Tuple[Path, str]:
    """Map a root-relative URL to (file on disk, fragment). External and javascript URLs are skipped."""
    if url.startswith(("http://", "https://", "javascript:", "mailto:", "data:")):
        raise KeyError(url)
    path, _, fragment = url.partition("#")
    path = path.split("?", 1)[0]
    target = site / path.lstrip("/")
    if target.is_dir():
        target = target / "index.html"
    return target, fragment


def broken_links(site: Path, pages: List[Path]) -> Set[Tuple[str, str]]:
    broken = set()
    for page in pages:
        html = page.read_text(encoding="utf-8")
        for url in HREF.findall(html):
            try:
                target, fragment = resolve(site, url)
            except KeyError:
                continue
            if not target.is_file():
                broken.add((page.relative_to(site).as_posix(), url))
            elif fragment and f'id="{fragment}"' not in target.read_text(encoding="utf-8"):
                broken.add((page.relative_to(site).as_posix(), url))
    return broken


def all_pages(site: Path) -> List[Path]:
    return sorted(site.rglob("*.html"))


def test_every_page_links_to_an_existing_file_or_anchor(site):
    pages = all_pages(site)
    assert len(pages) == 6992
    assert broken_links(site, pages) == set()


def test_link_checker_detects_a_broken_link(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "index.html").write_text('<a href="/b/">ok</a> <a href="/nope/">bad</a> '
                                               '<a href="/a/#missing">bad anchor</a>', encoding="utf-8")
    (tmp_path / "b" / "index.html").parent.mkdir()
    (tmp_path / "b" / "index.html").write_text("<p>x</p>", encoding="utf-8")
    assert broken_links(tmp_path, [tmp_path / "a" / "index.html"]) == {
        ("a/index.html", "/nope/"), ("a/index.html", "/a/#missing")}


def test_every_page_has_a_well_formed_skeleton(site):
    """Guards against a broken base template: doctype, a single root element, a sane title."""
    zh_pages = [p for p in all_pages(site) if p.relative_to(site).parts[0] != OTHER_LANG]
    for lang, pages in (("zh-Hans", zh_pages), ("en", all_pages(site / OTHER_LANG))):
        for page in pages:
            html = page.read_text(encoding="utf-8")
            assert html.startswith("<!doctype html>"), page
            assert html.count("<html ") == 1 and html.rstrip().endswith("</html>"), page
            assert f'<html lang="{lang}">' in html, page
            title = re.search(r"<title>(.*?)</title>", html).group(1)
            assert title.count("Battle Nations") == 1, (page, title)  # never "site · site"


def test_structure_and_languages(site, model):
    for section in ("", "units/", "abilities/", "status-effects/", "damage-types/", "encounters/", "spawn-tables/",
                    "missions/", "levels/", "settings/", "changelog/", "about/", "search/"):
        assert (site / section / "index.html").is_file(), section
        assert (site / OTHER_LANG / section / "index.html").is_file(), section
    for unit_id in model.units:
        assert (site / "units" / str(unit_id) / "index.html").is_file()
        assert (site / OTHER_LANG / "units" / str(unit_id) / "index.html").is_file()
    for static in ("style.css", "app.js", "search-index.json", "en/search-index.json", ".build-manifest.json"):
        assert (site / static).is_file(), static


def test_page_contents(model, site):
    zh = (site / "units" / "299" / "index.html").read_text(encoding="utf-8")
    assert '<html lang="zh-Hans">' in zh and "北极战士" in zh
    assert "命中率" in zh and "穿甲" in zh and "金币 × 300" in zh  # the game's own Chinese strings
    en = (site / "en" / "units" / "299" / "index.html").read_text(encoding="utf-8")
    assert '<html lang="en">' in en and "Arctic Trooper" in en and "Offense" in en
    assert f'href="/{OTHER_LANG}/units/299/"' in zh and 'href="/units/299/"' in en  # language switch
    assert 'href="/style.css"' in zh and 'href="/style.css"' in en  # static assets live at the site root
    # Raw config numbers reach the page unchanged.
    rank = model.units[299].ranks[5]
    for value in (rank["hp"], rank["accuracy"], rank["dodge"], rank["defense"]):
        assert f"<td>{value}</td>" in zh
    frozen = (site / "status-effects" / "24" / "index.html").read_text(encoding="utf-8")
    assert "1.5" in frozen and "不能行动" in frozen and "不能移动" in frozen
    table = (site / "spawn-tables" / "1" / "index.html").read_text(encoding="utf-8")
    assert "10–10.5" in table and "不把它换算成概率" in table
    matrix = (site / "damage-types" / "index.html").read_text(encoding="utf-8")
    assert "0.25" in matrix and "1.25" in matrix and "1.1" in matrix and "0.85" in matrix


def test_no_python_objects_leak_into_pages(site):
    leaks = re.compile(r">(\[|\{'|None|nan|True|False)<")
    offenders = []
    for page in all_pages(site):
        text = page.read_text(encoding="utf-8")
        body = text[text.index("<main"):]
        for match in leaks.finditer(body):
            offenders.append((page.relative_to(site).as_posix(), match.group(0)))
    assert offenders == []


def test_search_index_covers_every_entity_and_resolves(site, model):
    for lang, folder in ((DEFAULT_LANG, ""), (OTHER_LANG, "en")):
        entries = json.loads((site / folder / "search-index.json").read_text(encoding="utf-8"))["entries"]
        by_kind: Dict[str, set] = {}
        for entry in entries:
            assert entry["t"] and entry["a"] and entry["u"].endswith("/")
            by_kind.setdefault(entry["k"], set()).add(entry["i"])
            target, _ = resolve(site, entry["u"])
            assert target.is_file(), entry
        assert by_kind["unit"] == set(model.units)
        assert by_kind["ability"] == set(model.abilities)
        assert by_kind["spawn_table"] == set(model.spawn_tables)
    zh = json.loads((site / "search-index.json").read_text(encoding="utf-8"))["entries"]
    trooper = next(e for e in zh if e["k"] == "unit" and e["i"] == 299)
    assert (trooper["t"], trooper["a"]) == ("北极战士", "Arctic Trooper")


def test_rebuild_removes_stale_pages_and_keeps_foreign_files(tmp_path, snapshot_dir):
    out = tmp_path / "dist"
    build_site(snapshot_dir, out)
    manifest = json.loads((out / ".build-manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "complete" and "units/299/index.html" in manifest["files"]
    # A page the previous build produced but the next one will not: listed in its manifest.
    stale = out / "stale" / "index.html"
    stale.parent.mkdir()
    stale.write_text("old", encoding="utf-8")
    manifest["files"].append("stale/index.html")
    (out / ".build-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    foreign = out / "CNAME"  # placed by hand, never listed: not this tool's to remove
    foreign.write_text("example.com", encoding="utf-8")
    summary = build_site(snapshot_dir, out)
    assert (summary["removed_stale"], stale.exists(), foreign.exists()) == (1, False, True)


def test_rebuild_recovers_from_a_crashed_build(tmp_path, snapshot_dir):
    out = tmp_path / "dist"
    build_site(snapshot_dir, out)
    (out / "units" / "1" / "index.html").unlink()
    leftover = out / "leftover.html"
    leftover.write_text("half-written", encoding="utf-8")
    (out / ".build-manifest.json").write_text(json.dumps({"status": "in-progress", "files": []}), encoding="utf-8")
    summary = build_site(snapshot_dir, out)
    assert not leftover.exists() and (out / "units" / "1" / "index.html").is_file()
    assert json.loads((out / ".build-manifest.json").read_text(encoding="utf-8"))["status"] == "complete"


def test_url_prefix_normalization(model, tmp_path):
    """A project-pages sub-path like /bnrr must be accepted with or without slashes."""
    for raw, expected in (("/bnrr", "/bnrr"), ("bnrr", "/bnrr"), ("/bnrr/", "/bnrr"), ("", ""), ("/", "")):
        assert SiteBuilder(model, tmp_path / raw.strip("/") / "out", raw, []).prefix == expected


def test_output_directory_that_is_not_ours_is_refused(tmp_path):
    (tmp_path / "precious.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(OutputError, match="not empty and was not written by this tool"):
        SiteBuilder(None, tmp_path, "", [])
    assert (tmp_path / "precious.txt").read_text(encoding="utf-8") == "keep"


def test_changelog_page_explains_the_single_snapshot(site):
    page = (site / "changelog" / "index.html").read_text(encoding="utf-8")
    assert "目前只有一个快照" in page
