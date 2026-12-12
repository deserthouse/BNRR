"""Site tests: a build from the committed snapshot must be complete and internally consistent.

The link checker is itself tested against a page with a deliberately broken link, so a passing crawl
means the crawler really walked the links.
"""
from __future__ import annotations

import html
import json
import re
import shutil
from pathlib import Path
from typing import Dict, List, Set, Tuple

import pytest

from bnrr.model import Model, load_snapshot
from bnrr.site import DEFAULT_LANG, OTHER_LANG, OutputError, SiteBuilder, build_site
from bnrr.site.labels import Formatter
from bnrr.site.views import diff_field_label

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
        html_text = page.read_text(encoding="utf-8")
        for written in HREF.findall(html_text):
            url = html.unescape(written)  # "&amp;" in the source is "&" in the address
            if url.startswith("#"):  # an in-page table of contents or variant link
                if f'id="{url[1:]}"' not in html_text:
                    broken.add((page.relative_to(site).as_posix(), url))
                continue
            try:
                target, fragment = resolve(site, url)
            except KeyError:
                continue
            if not target.is_file():
                broken.add((page.relative_to(site).as_posix(), url))
            elif fragment and "=" not in fragment and f'id="{fragment}"' not in target.read_text(encoding="utf-8"):
                # a fragment with "=" is a page's own state in its address (the sandbox's lineups), not an anchor
                broken.add((page.relative_to(site).as_posix(), url))
    return broken


def all_pages(site: Path) -> List[Path]:
    return sorted(site.rglob("*.html"))


def test_every_page_links_to_an_existing_file_or_anchor(site):
    pages = all_pages(site)
    assert len(pages) == 7824  # + the lineup sandbox in both languages; 4.21.4 added a building's page
    assert broken_links(site, pages) == set()


def test_link_checker_detects_a_broken_link(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "index.html").write_text('<a href="/b/">ok</a> <a href="/nope/">bad</a> '
                                               '<a href="/a/#missing">bad anchor</a>', encoding="utf-8")
    (tmp_path / "b" / "index.html").parent.mkdir()
    (tmp_path / "b" / "index.html").write_text("<p>x</p>", encoding="utf-8")
    bad = tmp_path / "c" / "index.html"
    bad.parent.mkdir()
    bad.write_text('<h1 id="top">t</h1><a href="#top">ok</a> <a href="#absent">bad in-page anchor</a>', encoding="utf-8")
    assert broken_links(tmp_path, [tmp_path / "a" / "index.html", bad]) == {
        ("a/index.html", "/nope/"), ("a/index.html", "/a/#missing"), ("c/index.html", "#absent")}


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
                    "missions/", "levels/", "settings/", "buildings/", "boss-strike/", "promotions/", "changelog/",
                    "about/", "search/"):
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
            assert entry["t"] and entry["a"] and (entry["u"].endswith("/") or entry["k"] == "ability")
            by_kind.setdefault(entry["k"], set()).add(entry["i"])
            target, _ = resolve(site, entry["u"].split("#")[0])  # abilities point at an anchor on a unit page
            assert target.is_file(), entry
            if entry.get("ic"):
                assert (site / entry["ic"]).is_file(), entry
        # units are indexed by display name: one entry per name that lists every version's id
        unit_entries = [e for e in entries if e["k"] == "unit"]
        assert len(unit_entries) == len(model.unit_groups)
        assert sorted(i for e in unit_entries for i in e["ids"]) == sorted(model.units)
        assert all(e["n"] == len(e["ids"]) for e in unit_entries)
        assert by_kind["ability"] == set(model.abilities)
        assert by_kind["spawn_table"] == set(model.spawn_tables)
        with_icon = {e["i"] for e in unit_entries if e.get("ic")}
        assert with_icon == {g[0].id for g in model.unit_groups.values() if g[0].icon}
    zh = json.loads((site / "search-index.json").read_text(encoding="utf-8"))["entries"]
    trooper = next(e for e in zh if e["k"] == "unit" and e["i"] == 299)
    assert (trooper["t"], trooper["a"], trooper["ic"]) == ("北极战士", "Arctic Trooper", "icons/s_arctic_trooper_icon.webp")


def test_icons_are_shipped_and_placed_on_pages(site, model):
    shipped = {p.relative_to(site).as_posix() for p in (site / "icons").glob("*.webp")}
    assert shipped == {f"icons/{name}.webp" for name in model.snapshot.icons} and len(shipped) == 1515
    zh = (site / "units" / "299" / "index.html").read_text(encoding="utf-8")
    assert '<img class="icon icon-l" src="/icons/s_arctic_trooper_icon.webp" width="96" height="96"' in zh
    for src in ("/icons/unit_stat_hp_icon.webp", "/icons/damage_bullet.webp", "/icons/resource_gold.webp"):
        assert f'src="{src}"' in zh, src
    en = (site / OTHER_LANG / "units" / "299" / "index.html").read_text(encoding="utf-8")
    assert 'src="/icons/s_arctic_trooper_icon.webp"' in en  # icons live at the site root under both languages
    ability = (site / "units" / str(model.ability_home(4)) / "index.html").read_text(encoding="utf-8")  # where ability 4 is shown
    for src in ("/icons/unit_ability_flame_burst_icon.webp", "/icons/damage_fire.webp", "/icons/bn_icon_fire.webp"):
        assert f'src="{src}"' in ability, src
    status = (site / "status-effects" / "6" / "index.html").read_text(encoding="utf-8")
    assert 'src="/icons/bn_icon_breach.webp"' in status
    encounter = (site / "encounters" / "boss6-event-rebels-air-enc" / "index.html").read_text(encoding="utf-8")
    assert '<img class="icon icon-l" src="/icons/rebel_avatar.webp"' in encounter
    matrix = (site / "damage-types" / "index.html").read_text(encoding="utf-8")
    for name in ("damage_cold", "damage_torpedo", "damage_depth_charge", "damage_shell"):
        assert f'src="/icons/{name}.webp"' in matrix, name
    # nine of the ten types carry an icon; Projectile's sprite is not shipped with the game
    assert len(re.findall(r'<td><span class="name-cell"><img class="icon icon-m" src="/icons/damage_', matrix)) == 9
    assert "damage_projectile" not in matrix and "抛射对应的图标没有被游戏附带" in matrix


CHIP = re.compile(r'<a class="chip[^"]*with-icon" href="/(units|status-effects)/(\d+)/"[^>]*>(.*?)</a>')


def chips_without_icon(pages: List[Path], site: Path, icon_of) -> Tuple[int, List[Tuple[str, str, int]]]:
    """(chips seen, chips whose entity has an icon sprite but that show none)."""
    seen, missing = 0, []
    for page in pages:
        for kind, ident, inner in CHIP.findall(page.read_text(encoding="utf-8")):
            seen += 1
            icon = icon_of[kind](ident)
            if icon and f'src="/icons/{icon}.webp"' not in inner:
                missing.append((page.relative_to(site).as_posix(), kind, int(ident)))
    return seen, missing


def test_every_chip_renders_the_icon_of_its_entity(site, model):
    """A view that loses an icon on the way to the template (say, by passing a site path where a
    sprite name is expected) must fail here instead of shipping plain chips."""
    icon_of = {"units": lambda ident: model.units[int(ident)].icon,
               "status-effects": lambda ident: model.status_icon(int(ident))}
    zh_pages = [p for p in all_pages(site) if p.relative_to(site).parts[0] != OTHER_LANG]
    seen, missing = chips_without_icon(zh_pages, site, icon_of)
    assert seen > 1000  # the scan really looked at chips
    assert missing == []


def test_chip_scan_detects_a_chip_that_lost_its_icon(tmp_path):
    page = tmp_path / "encounters" / "x" / "index.html"
    page.parent.mkdir(parents=True)
    page.write_text('<a class="chip with-icon" href="/units/9/">UH-1B</a>'
                    '<a class="chip reward with-icon" href="/units/10/"><img class="icon icon-xs" src="/icons/b.webp">X</a>'
                    '<a class="chip with-icon" href="/units/153/">the config names no icon</a>', encoding="utf-8")
    icon_of = {"units": lambda ident: {"9": "a", "10": "b", "153": None}[ident]}
    assert chips_without_icon([page], tmp_path, icon_of) == (3, [("encounters/x/index.html", "units", 9)])


def test_rebuild_removes_stale_pages_and_keeps_foreign_files(tmp_path, snapshot_dir):
    out = tmp_path / "dist"
    build_site(snapshot_dir, out)
    manifest = json.loads((out / ".build-manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "complete" and "units/299/index.html" in manifest["files"]
    assert "icons/s_arctic_trooper_icon.webp" in manifest["files"]  # icons are tracked like pages
    # A page and an icon the previous build produced but the next one will not: listed in its manifest.
    stale = out / "stale" / "index.html"
    stale.parent.mkdir()
    stale.write_text("old", encoding="utf-8")
    stale_icon = out / "icons" / "stale.webp"
    stale_icon.write_bytes(b"old")
    manifest["files"] += ["stale/index.html", "icons/stale.webp"]
    (out / ".build-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    foreign = out / "CNAME"  # placed by hand, never listed: not this tool's to remove
    foreign.write_text("example.com", encoding="utf-8")
    summary = build_site(snapshot_dir, out)
    assert (summary["removed_stale"], stale.exists(), stale_icon.exists(), foreign.exists()) == (2, False, False, True)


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


def pair_block(page: str, older: str, newer: str) -> str:
    """The section of the version-diff page that compares two builds."""
    found = re.search(r"<section>\s*<h2><code>" + re.escape(older) + r"</code> → <code>" + re.escape(newer) + r"</code>.*?</section>",
                      page, re.S)
    assert found, (older, newer)
    return found.group(0)


def test_changelog_page_lists_the_first_real_update(site, model):
    """4.21.0 → 4.21.1: the page names both builds, counts the changes by kind and shows the rows a player
    would look for — the nerfed ability, a buffed unit and the attacker's slots in zone 2. It is the oldest pair,
    so it comes last; a newer pair may have rows of raw tables, this one has none."""
    page = (site / "changelog" / "index.html").read_text(encoding="utf-8")
    assert "目前只有一个快照" not in page
    pair = pair_block(page, "4.21.0-steam-26921030", "4.21.1-steam-27031189")
    assert ('<h2><code>4.21.0-steam-26921030</code> → <code>4.21.1-steam-27031189</code> '
            '<span class="muted">108</span></h2>') in pair
    f = Formatter(model, "zh-hans")

    def row(link: str, name: str, field: str, kind: str, old: str, new: str, label: str = "") -> str:
        # the field cell names what the site can read and carries the config's own path beside it
        shown = label or diff_field_label(kind, field, f)
        return (f'<a href="{link}">{name}</a></th>\\s*<td class="field"><span class="readable" title="{field}">'
                f'{shown}</span><code class="raw-key">{field}</code></td>\\s*<td>{old}</td>\\s*<td>{new}</td>')

    assert re.search(row("/abilities/469/", f.ability(469), "stats.max_range", "ability", "3", "2"), pair)
    assert re.search(row("/units/500/", f.unit(500), "rank1.defense", "unit", "45", "55"), pair)
    assert re.search('<a href="/settings/#zones">攻击 #2</a></th>\\s*<td>zones\\.2\\.unit_slots\\.attacker\\.basic</td>\\s*<td>7</td>\\s*<td>10</td>', pair)
    # a weapon stat is named after its slot, with the path kept beside the name (review of 2026-12-04: the 128 -> 156
    # of the Royal Spiderwasp Warrior read "weapons.2.stats.base_damage_max")
    spider = model.units[500]  # the Royal Spiderwasp Warrior of the first update; its slot-2 weapon is the secondary
    label = diff_field_label("unit", "weapons.2.stats.base_damage_max", f, spider)
    assert "最大伤害" in label and label != "weapons.2.stats.base_damage_max"
    assert re.search(row(f"/units/{spider.id}/", f.unit(spider.id), "weapons.2.stats.base_damage_max", "unit", "128", "156", label), pair)
    assert "<h3>兵种 <span class=\"muted\">98</span></h3>" in pair and "<h3>技能 <span class=\"muted\">9</span></h3>" in pair
    assert "<h3>全局参数 <span class=\"muted\">1</span></h3>" in pair and "其他配置表" not in pair  # no raw table changed
    assert 'id="zones"' in (site / "settings" / "index.html").read_text(encoding="utf-8")  # the zone row's target


def test_changelog_page_lists_the_holiday_update(site, model):
    """4.21.3 → 4.21.4, the newest pair and the first on the page: the holiday update of 2026-12-12 — the rank-ups
    of Ruddock the Red-Nosed Raptor made quicker and one material cheaper, the charity building (composition 254)
    made cheaper and listed in the build menu, the holiday mission chains put on a clock. The unit's eight rows
    carry the field names the site reads; the other 151 are rows of raw tables and keep their config paths."""
    page = (site / "changelog" / "index.html").read_text(encoding="utf-8")
    pair = pair_block(page, "4.21.3-steam-27106409", "4.21.4-steam-27308797")
    assert page.index(pair) == page.index("<section>")  # the newest pair comes first
    assert ('<h2><code>4.21.3-steam-27106409</code> → <code>4.21.4-steam-27308797</code> '
            '<span class="muted">159</span></h2>') in pair
    assert "<h3>兵种 <span class=\"muted\">8</span></h3>" in pair and "<h3>其他配置表 <span class=\"muted\">151</span></h3>" in pair
    assert pair.count("<tr>") == 161  # the eight and the 151, and a head row for each table
    f = Formatter(model, "zh-hans")
    assert f.unit(449) == "红鼻子速龙鲁德克"

    def row(field: str, old: str, new: str, shown: str) -> str:
        return (f'<a href="/units/449/">红鼻子速龙鲁德克</a></th>\\s*<td class="field"><span class="readable" title="{field}">'
                f'{shown}</span><code class="raw-key">{field}</code></td>\\s*<td>{old}</td>\\s*<td>{new}</td>')

    assert re.search(row("rank4.level_up_time", "172800", "86400", "R4 · 晋升时间"), pair)
    assert re.search(row("rank7.level_cutoff", "230400", "100000", "R7 · 晋升所需 SP"), pair)
    assert re.search(row("rank8.level_up_cost.necklaces", "10", "7", "R8 · 晋升费用 · 项链"), pair)

    def raw(table: str, field: str, old: str, new: str) -> str:
        return f'<th scope="row"><code>{table}</code></th>\\s*<td>{re.escape(field)}</td>\\s*<td>{old}</td>\\s*<td>{new}</td>'

    assert re.search(raw("structure_menu", "structure_menu.menus[1].options[43]", "—", "61"), pair)  # the building joins the menu
    assert re.search(raw("compositions", "compositions.254[9].cost.gold", "25000", "5000"), pair)
    assert re.search(raw("compositions", "compositions.254[3].levels[0].upgrade_cost.gold", "55000", "11000"), pair)
    assert re.search(raw("missions", "missions.162[3].resources.nanopods", "—", "20"), pair)
    assert re.search(raw("missions", "missions.248[2].start_rules[0].min_level", "100", "—"), pair)
    english = pair_block((site / "en" / "changelog" / "index.html").read_text(encoding="utf-8"), "4.21.3-steam-27106409", "4.21.4-steam-27308797")
    assert '<span class="muted">159</span>' in english and 'href="/en/units/449/">Ruddock the Red Nosed Raptor</a>' in english


def test_changelog_page_names_an_update_that_changed_no_data(site):
    """4.21.1 → 4.21.3 says in so many words that nothing changed; it comes after the newest pair (4.21.3 →
    4.21.4) and before the 108 changes of the first one, which stay on the page."""
    zh = (site / "changelog" / "index.html").read_text(encoding="utf-8")
    empty = re.search(r'<h2><code>4\.21\.1-steam-27031189</code> → <code>4\.21\.3-steam-27106409</code> '
                      r'<span class="muted">0</span></h2>\s*<p>两个版本之间没有检测到数值变化。</p>', zh)
    newest = re.search(r"<h2><code>4\.21\.3-steam-27106409</code> → <code>4\.21\.4-steam-27308797</code> ", zh)
    first = re.search(r"<h2><code>4\.21\.0-steam-26921030</code>", zh)
    assert empty and first and newest and newest.start() < empty.start() < first.start()
    assert "<h2><code>4.21.0-steam-26921030</code> → <code>4.21.1-steam-27031189</code> " in zh
    assert zh.count("<li><code>") == 4  # the four snapshots are listed at the top
    english = (site / "en" / "changelog" / "index.html").read_text(encoding="utf-8")
    assert "No numeric changes between these builds." in english and english.count("<li><code>") == 4


def test_changelog_page_lists_changes_in_the_tables_it_shows_as_they_are(tmp_path, snapshot_dir, model):
    """A change in a table the site shows without a normalized comparison of its own (here a job's cost) is
    listed under the file's name, in both languages. Only the comparison page is rendered, not the whole site."""
    older_dir = tmp_path / "0.0.1-steam-1"
    shutil.copytree(snapshot_dir, older_dir)
    jobs = json.loads((older_dir / "configs" / "job_info.json").read_text(encoding="utf-8"))
    jobs["1"]["cost"]["gold"] = 1
    (older_dir / "configs" / "job_info.json").write_text(json.dumps(jobs), encoding="utf-8")
    meta = json.loads((older_dir / "meta.json").read_text(encoding="utf-8"))
    meta["build_id"] = older_dir.name
    (older_dir / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
    out = tmp_path / "site"
    builder = SiteBuilder(model, out, "", [Model(load_snapshot(older_dir)), model])
    builder.writer.begin()
    diffs = builder.changelog()
    for lang in (DEFAULT_LANG, OTHER_LANG):
        f = builder.formatters[lang]
        builder.page(lang, "/changelog/", "changelog.html", f.l("nav_changelog"), "/changelog/", diffs=diffs,
                     builds=[b.meta for b in builder.builds][::-1])
    for lang, heading in ((DEFAULT_LANG, "其他配置表"), (OTHER_LANG, "Other config tables")):
        page = (out if lang == DEFAULT_LANG else out / lang) / "changelog" / "index.html"
        assert f"<h3>{heading} <span class=\"muted\">1</span></h3>" in page.read_text(encoding="utf-8"), lang
        pattern = r"<code>job_info</code></th>\s*<td>job_info\.1\.cost\.gold</td>\s*<td>1</td>\s*<td>100</td>"
        assert re.search(pattern, page.read_text(encoding="utf-8")), lang


def test_unit_versions_are_grouped_but_every_id_keeps_its_page(site, model):
    """Names with several versions get one comparison page; each version keeps its own URL."""
    multi = {name_key: group for name_key, group in model.unit_groups.items() if len(group) > 1}
    assert len(multi) == 183
    overviews = [p for p in (site / "units").iterdir() if p.is_dir() and not p.name.isdigit()]
    assert len(overviews) == len(multi)
    by_ids = {tuple(u.id for u in group): group for group in multi.values()}
    covered = set()
    for page in overviews:
        html = (page / "index.html").read_text(encoding="utf-8")
        ids = tuple(int(x) for x in re.findall(r'<tr id="v(\d+)">', html))
        assert ids in by_ids, page
        covered.update(ids)
        for uid in ids:  # every version is one click away
            assert f'href="/units/{uid}/"' in html, (page, uid)
    assert covered == {u.id for group in multi.values() for u in group}
    # a version page links its siblings, the comparison and a table of contents
    page = (site / "units" / "6" / "index.html").read_text(encoding="utf-8")
    for needle in ('href="/units/1/"', "对比全部版本", 'class="toc"', 'id="ranks"', 'id="weapons"', 'aria-current="true"'):
        assert needle in page, needle
    # the units index lists one row per name and the filter text still contains every id
    index = (site / "units" / "index.html").read_text(encoding="utf-8")
    assert index.count("<tr data-text=") == len(model.unit_groups)
    assert "#6 #1 #2 #3 #4 #5" in index


def _luminance(color: str) -> float:
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(a: str, b: str) -> float:
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


TEXT_PAIRS = [("fg", "bg"), ("fg", "panel"), ("muted", "bg"), ("muted", "panel"), ("muted", "chip-bg"),
              ("accent", "bg"), ("accent", "panel"), ("accent", "chip-bg"), ("resist-fg", "resist-bg"),
              ("weak-fg", "weak-bg"), ("chip-fg", "chip-bg"), ("accent-fg", "accent"),
              ("hit-fg", "hit-bg"), ("mark-fg", "mark-bg")]  # tile picture: amber tiles, red chosen tile


def test_every_text_and_background_pair_meets_wcag_aa_and_nothing_is_tiny():
    """Readability gate: 4.5:1 for every text pair in every theme (WCAG 2.2 1.4.3), both dark definitions
    identical, and no type below 13 px."""
    css = (Path(__file__).resolve().parent.parent / "bnrr" / "site" / "static" / "style.css").read_text(encoding="utf-8")
    blocks = re.findall(r":root[^{]*\{(.*?)\}", css, re.S)
    assert len(blocks) == 3  # light, system dark, chosen dark
    palettes = [dict(re.findall(r"--([a-z-]+):\s*(#[0-9a-fA-F]{6})", block)) for block in blocks]
    assert palettes[1] == palettes[2]
    for palette in palettes:
        for fg, bg in TEXT_PAIRS:
            assert _contrast(palette[fg], palette[bg]) >= 4.5, (fg, bg, _contrast(palette[fg], palette[bg]))
    assert min(float(size) for size in re.findall(r"font-size:\s*([\d.]+)rem", css)) >= 0.8125


def test_every_page_offers_the_theme_switch(site):
    for page in (site / "index.html", site / OTHER_LANG / "units" / "6" / "index.html"):
        html = page.read_text(encoding="utf-8")
        assert 'id="theme-toggle"' in html and "localStorage.getItem('bnrr-theme')" in html, page
    script = (site / "app.js").read_text(encoding="utf-8")
    assert "THEME_ORDER = ['auto', 'light', 'dark']" in script


def _nav(html: str, cls: str) -> List[Tuple[str, str, bool]]:
    """(href, text, current) of every link in the navigation bar of the given class."""
    bar = re.search(rf'<nav class="{cls}".*?</nav>', html, re.S)
    return [(href, text, 'aria-current="page"' in attrs) for href, attrs, text in
            re.findall(r'<a href="([^"]+)"([^>]*)>([^<]+)</a>', bar.group(0))] if bar else []


def test_navigation_lists_groups_and_each_group_carries_its_pages_as_tabs(site):
    """Concise at the top, rich inside (2026-12-01): the navigation lists five groups plus home and the version
    diff; the pages of a group are tabs on every page of that group; no page moved."""
    home = (site / "index.html").read_text(encoding="utf-8")
    assert [(href, text) for href, text, _ in _nav(home, "nav")] == [
        ("/", "首页"), ("/units/", "兵种"), ("/buildings/", "建筑"), ("/encounters/", "遭遇战"),
        ("/missions/", "任务与等级"), ("/status-effects/", "战斗数据"), ("/changelog/", "版本对比")]
    units_pages = [("/units/", "单位"), ("/abilities/", "技能总表"), ("/promotions/", "晋升总表"), ("/battle/", "阵容沙盘")]
    for page in ("units/index.html", "units/9/index.html", "abilities/index.html", "promotions/index.html", "battle/index.html"):
        html = (site / page).read_text(encoding="utf-8")
        assert [(href, text) for href, text, _ in _nav(html, "subnav")] == units_pages, page
        assert [text for _, text, current in _nav(html, "nav") if current] == ["兵种"], page
    assert [href for href, _, current in _nav((site / "promotions" / "index.html").read_text(encoding="utf-8"), "subnav") if current] == ["/promotions/"]
    for page in ("encounters/index.html", "spawn-tables/index.html", "boss-strike/3/index.html"):
        assert [text for _, text, _ in _nav((site / page).read_text(encoding="utf-8"), "subnav")] == ["遭遇", "刷新表", "Boss Strike"], page
    assert [text for _, text, _ in _nav((site / "levels" / "index.html").read_text(encoding="utf-8"), "subnav")] == ["任务", "玩家等级"]
    assert [text for _, text, _ in _nav((site / "settings" / "index.html").read_text(encoding="utf-8"), "subnav")] == ["状态效果", "伤害类型", "全局参数"]
    for page in ("index.html", "buildings/index.html", "buildings/119/index.html", "changelog/index.html", "about/index.html"):
        assert _nav((site / page).read_text(encoding="utf-8"), "subnav") == [], page  # one page, or no group: no tab bar
    english = (site / OTHER_LANG / "units" / "9" / "index.html").read_text(encoding="utf-8")
    assert [text for _, text, _ in _nav(english, "subnav")] == ["Units", "Abilities", "Promotions", "Lineup sandbox"]
    assert [text for _, text, _ in _nav(english, "nav")] == ["Home", "Units", "Buildings", "Encounters", "Missions &amp; levels", "Combat data", "Version diff"]
    # the home page names each group once and says in one sentence what it holds
    assert home.count('class="card"') == 6 and "494 个名称、932 个版本" in home and "295 张刷新表" in home
    assert "技能总表" not in home and "晋升总表" not in home  # those are tabs of the units page, not a second sentence


def test_boss_strike_building_and_wave_pages(site, model):
    for lang, folder in ((DEFAULT_LANG, ""), (OTHER_LANG, "en")):
        assert (site / folder / "boss-strike" / "index.html").is_file()
        assert (site / folder / "buildings" / "index.html").is_file()
        for ident in model.boss_strikes:
            assert (site / folder / "boss-strike" / str(ident) / "index.html").is_file()
        for ident in model.buildings:
            assert (site / folder / "buildings" / str(ident) / "index.html").is_file()
    strike = (site / "boss-strike" / "3" / "index.html").read_text(encoding="utf-8")
    assert "感染者部队" in strike and "4675" in strike and "12114304" in strike
    assert 'id="t11"' in strike and 'src="/icons/event_reward_steel.webp"' in strike and 'href="/units/574/"' in strike
    barracks = (site / "buildings" / "119" / "index.html").read_text(encoding="utf-8")
    assert "练兵营" in barracks and 'href="/units/506/"' in barracks and 'title="input">训练花费</th>' in barracks \
        and 'id="upgrades"' in barracks
    trooper = (site / "units" / "506" / "index.html").read_text(encoding="utf-8")
    assert "训练于" in trooper and 'href="/buildings/119/"' in trooper
    # a multi-wave encounter shows each wave separately and never prints a bare None
    page = (site / "encounters" / "bs-challenge-enc" / "index.html").read_text(encoding="utf-8")
    for n in (1, 2, 3, 4):
        assert f"第 {n} 波" in page
    assert "第 None 波" not in page and "未标注波次" in page
    assert "None<" not in page


def test_promotion_overview_and_unit_filters(site, model):
    """The promotions page lists every rank-up across units; the units index filters by status and immunity."""
    page = (site / "promotions" / "index.html").read_text(encoding="utf-8")
    rows = re.findall(r'<tr(?: class="cont")? data-text=', page)  # a rank-up that continues a unit's block carries cont (for phones)
    expected = sum(1 for u in model.units.values() for r in u.ranks
                   if any(r.get(k) for k in ("level_cutoff", "level_up_cost", "level_up_time", "level_up_rewards", "prereqs_for_level", "min_drop_level")))
    assert len(rows) == expected > 1000
    trooper_block = page[page.index('href="/units/299/#promotion"'):]
    assert "R1 → R2" in trooper_block[:400] and "5460" in trooper_block[:600]
    assert "<td class=\"num\">None</td>" not in page
    index = (site / "units" / "index.html").read_text(encoding="utf-8")
    # the rows carry the status families their units can apply and are immune to (whether the selects work is
    # test_every_filter_option_matches_a_row_and_says_what_it_filters' concern, and the browser tests choose them)
    assert index.count('data-status="') == len(model.unit_groups)
    assert len(re.findall(r'data-status="[0-9]', index)) == 165 and len(re.findall(r'data-immunity="[0-9]', index)) == 307
    # the status filters go by the game's status families, so "fire" is one option however many fire statuses there are
    _, selects = filter_bars(index)[0]
    by_key = {key: options for key, _, options in selects}
    assert [text for _, text in by_key["status"][1:]] == ["击晕", "毒药", "冻僵", "火焰", "爆炸", "冲击", "强力实验弹", "粉碎"]
    assert [text for _, text in by_key["immunity"][1:]] == ["毒药", "火焰", "冲击", "冰寒"]


LISTS = ("units/", "abilities/", "encounters/", "buildings/", "status-effects/", "promotions/")
OPTION = re.compile(r'<option value="([^"]*)">([^<]*)</option>')


def filter_bars(page: str):
    """For each filter bar of a page: the rows' data-* attributes and its selects as (key, label, [(value, text)])."""
    bars = []
    for target, bar in re.findall(r'<div class="filters" data-target="([^"]+)">(.*?)<span class="count"', page, re.S):
        table = re.search(r'<table id="%s"[^>]*>(.*?)</table>' % re.escape(target), page, re.S)
        rows = [dict(re.findall(r'(data-[\w-]+)="([^"]*)"', row)) for row in re.findall(r"<tr ([^>]*)>", table.group(1))]
        selects = [(key, html.unescape(label), OPTION.findall(body)) for key, label, body in
                   re.findall(r'<select data-key="([^"]+)" aria-label="([^"]+)">(.*?)</select>', bar, re.S)]
        bars.append((rows, selects))
    return bars


def test_every_filter_option_matches_a_row_and_says_what_it_filters(site):
    """A select whose value is not the token its rows carry, or that offers a value no row has, filters nothing while
    looking alive. The side, damage type and promotion filters of every release up to 0.6.0 were like that: the
    tests looked for the selects and never chose anything."""
    unnamed, dead = [], []
    for root in (site, site / OTHER_LANG):
        for path in LISTS:
            html = (root / path / "index.html").read_text(encoding="utf-8")
            bars = filter_bars(html)
            assert len(bars) == 1 and bars[0][1], (root.name, path)
            for rows, selects in bars:
                for key, label, options in selects:
                    if label == key or label not in options[0][1]:  # "全部类别" / "Class: all", never a bare "全部"
                        unnamed.append((root.name, path, key, label, options[0][1]))
                    for value, text in options[1:]:
                        if not any(value.lower() in row.get("data-" + key, "").lower().split() for row in rows):
                            dead.append((root.name, path, key, value, text))
    assert unnamed == [] and dead == [], (unnamed[:5], dead[:5])
    # the three that used to be dead now compare like with like
    _, selects = filter_bars((site / "units" / "index.html").read_text(encoding="utf-8"))[0]
    side = next(options for key, _, options in selects if key == "side")
    assert all(value.isdigit() for value, _ in side[1:]) and ("1", "玩家") in side
    kinds = next(options for key, _, options in filter_bars((site / "abilities" / "index.html").read_text(encoding="utf-8"))[0][1] if key == "type")
    assert all(value.isdigit() for value, _ in kinds[1:]) and len(kinds) == 8  # the enum's melee, projectile and shell are nobody's
    (targets,) = [options for key, _, options in filter_bars((site / "promotions" / "index.html").read_text(encoding="utf-8"))[0][1] if key == "to"]
    assert targets[1:] == [(str(n), f"R{n}") for n in range(2, 10)]


RECORD_LISTS = ("missions/", "promotions/", "buildings/", "abilities/", "levels/", "spawn-tables/", "status-effects/", "encounters/")
TABLE = re.compile(r"<table([^>]*)>(.*?)</table>", re.S)
CELL = re.compile(r"<(th|td)(?=[\s>])([^>]*)>(.*?)</\1>", re.S)
ATTR = re.compile(r'([\w-]+)="([^"]*)"')


def plain(markup: str) -> str:
    """The text of a cell: tags and the whitespace around them gone, entities read."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", markup)).split())


def cell(tag: str, attrs: str, text: str):
    """A cell as (tag, classes, attributes, text)."""
    attributes = dict(ATTR.findall(attrs))
    return tag, set(attributes.get("class", "").split()), attributes, plain(text)


def table_classes(attrs: str) -> List[str]:
    return dict(ATTR.findall(attrs)).get("class", "").split()


def record_tables(page: str):
    """Every table of records of a page as (column names, rows); a row is (the classes of the tr, its cells), a
    cell from cell(). A table of records is a table on a wide screen and a stack of records on a phone, where each
    cell says its column's name from data-label."""
    found = []
    for attrs, body in TABLE.findall(page):
        if "records" not in table_classes(attrs):
            continue
        headers = [plain(text) for _, _, text in CELL.findall(re.search(r"<thead>(.*?)</thead>", body, re.S).group(1))]
        rows = [(set(dict(ATTR.findall(tr)).get("class", "").split()), [cell(*found_) for found_ in CELL.findall(row)])
                for tr, row in re.findall(r"<tr([^>]*)>(.*?)</tr>", re.search(r"<tbody>(.*?)</tbody>", body, re.S).group(1), re.S)]
        found.append((headers, rows))
    return found


def lost_columns(headers, rows):
    """What keeps a table of records from saying every column's value on a phone."""
    problems = []
    for _, cells in rows:
        if len(cells) != len(headers):
            problems.append(("cells", len(cells), len(headers)))
            continue
        for n, (tag, cls, attrs, text) in enumerate(cells):
            name = html.unescape(attrs.get("data-label", ""))
            if tag == "th":
                if n != 0 or attrs.get("scope") != "row":
                    problems.append(("row header not first", n))
                if "data-label" in attrs and name != headers[0]:
                    problems.append(("name", n, name, headers[0]))
                continue
            if name != headers[n]:
                problems.append(("name", n, name, headers[n]))
            if len(cls & {"fact", "lead"}) > 1:
                problems.append(("both fact and lead", n))
    leads = [n for n, (tag, cls, _, _) in enumerate(rows[0][1]) if tag == "td" and "lead" in cls] if rows else []
    if leads not in ([], [1]):  # a lead shares the title line with the row header, so it has to follow it
        problems.append(("lead", leads))
    return problems


def test_every_list_is_a_stack_of_records_on_a_phone_and_no_column_is_lost(site):
    """Review item V01: on a phone each list (and the tiers of a Boss Strike, and the two tables of a building) is a
    stack of records. Each cell says its column's name from data-label: the names are compared with the header cells
    of the same table, cell by cell, and every row has as many cells as the table has columns, so nothing that a
    wide screen shows is missing on the phone."""
    missing, problems, left_as_table = [], [], []
    pages = [(site / lang / path / "index.html", False) for path in RECORD_LISTS for lang in ("", OTHER_LANG)]
    pages += [(site / lang / f"boss-strike/{ident}/index.html", False) for lang in ("", OTHER_LANG) for ident in (1, 2, 3)]
    pages += [(site / lang / f"buildings/{p.name}/index.html", True) for lang in ("", OTHER_LANG)
              for p in sorted((site / "buildings").iterdir()) if p.is_dir()]
    for page, is_a_building in pages:
        source = page.read_text(encoding="utf-8")
        tables = record_tables(source)
        relative = page.relative_to(site).as_posix()
        if not tables and not is_a_building:  # a building without a level table and without jobs has none
            missing.append(relative)
        # every data table of these pages is one of records, except a table of plain numbers that fits a phone as it
        # is (the guild sizes of a Boss Strike)
        if any("data" in table_classes(attrs) and not {"records", "numeric"} & set(table_classes(attrs)) for attrs, _ in TABLE.findall(source)):
            left_as_table.append(relative)
        for headers, rows in tables:
            if not rows:
                missing.append(relative)
            for problem in lost_columns(headers, rows):
                problems.append((relative, headers[:3], problem))
        # the page keeps its one title over its table (the rewrite of the level list once dropped it, and no test saw)
        if source.count("<h1>") != 1:
            problems.append((relative, "titles", source.count("<h1>")))
    assert missing == [] and problems == [] and left_as_table == [], (missing[:5], problems[:8], left_as_table[:5])
    assert any(record_tables((site / "buildings" / "119" / "index.html").read_text(encoding="utf-8")))  # (the building pages are not all without tables)
    # the lists hold what they held: a rank-up that continues a unit's block carries no name and is marked cont
    _, rows = record_tables((site / "promotions" / "index.html").read_text(encoding="utf-8"))[0]
    continued = [cls for cls, _ in rows if "cont" in cls]
    assert len(rows) > 1000 and continued and all(("cont" in cls) == (not cells[0][3]) for cls, cells in rows)


def test_the_record_check_sees_a_lost_column():
    headers = ["Name", "Rewards", "Id"]
    name = ("th", set(), {"scope": "row"}, "Race")
    good = [(set(), [name, ("td", {"fact"}, {"data-label": "Rewards"}, "1"), ("td", {"fact", "id"}, {"data-label": "Id"}, "1")])]
    assert lost_columns(headers, good) == []
    unnamed = (set(), [name, ("td", set(), {}, "1"), ("td", set(), {"data-label": "Id"}, "1")])
    assert lost_columns(headers, [unnamed]) == [("name", 1, "", "Rewards")]
    assert lost_columns(headers, [(set(), [name, ("td", set(), {"data-label": "Id"}, "1")])])[0][0] == "cells"
    misplaced = (set(), [("td", {"lead"}, {"data-label": "Rewards"}, "1"), name, ("td", set(), {"data-label": "Id"}, "1")])
    assert lost_columns(headers, [misplaced]) == [("name", 0, "Rewards", "Name"), ("row header not first", 1), ("lead", [0])]


def test_a_unit_page_shows_its_class_once_and_no_stat_that_stays_the_same(site, model):
    """Under a unit's name: its class, its side, its tags; a tag that reads like the class is not shown again
    ("士兵" twice under the Trooper). The strip of figures says "first → last" only for a stat that changes, and
    names the building that trains the unit first of all."""
    repeated, flat, unlinked = [], [], []
    for root in (site, site / OTHER_LANG):
        for uid, unit in model.units.items():
            html = (root / "units" / str(uid) / "index.html").read_text(encoding="utf-8")
            start = html.index('class="entity-head"')
            head = html[start:html.index("</header>", start)]
            cls = re.search(r'<span class="chip class">([^<]*)</span>', head).group(1)
            if cls in re.findall(r'<span class="chip tag">([^<]*)</span>', head):
                repeated.append((root.name, uid, cls))
            start = html.index('<section class="stats-strip">')
            strip = html[start:html.index("</section>", start)]
            for first, last in re.findall(r'class="v">(\d+) → (\d+)<', strip):
                if first == last:
                    flat.append((root.name, uid, first))
            if unit.trainer_ids:
                place = strip[strip.index('<div class="stat-place">'):] if '<div class="stat-place">' in strip else ""
                prefix = "/en" if root != site else ""
                if not all(f'href="{prefix}/buildings/{bid}/"' in place for bid in unit.trainer_ids):
                    unlinked.append((root.name, uid, unit.trainer_ids))
    assert repeated == [] and flat == [] and unlinked == [], (repeated[:5], flat[:5], unlinked[:5])
    page = (site / "units" / "506" / "index.html").read_text(encoding="utf-8")
    start = page.index('<section class="stats-strip">')
    strip = page[start:page.index("</section>", start)]
    assert strip.index("训练于") < strip.index("阶数") and 'class="v">55 → 85<' in strip and 'class="v">0<' in strip
    start = page.index('class="entity-head"')
    assert page[start:page.index("</header>", start)].count(">士兵</span>") == 1


def test_the_home_page_gives_each_section_one_sentence_and_names_the_source_once(site):
    """Six cards, one sentence each; where the data comes from is one line that leads to the about page."""
    sources = {site: "全部内容由本机安装的游戏客户端文件提取。", site / OTHER_LANG: "Everything here is extracted from the installed game client."}
    for root, source in sources.items():
        page = (root / "index.html").read_text(encoding="utf-8")
        cards = [(href, title, html.unescape(text)) for href, title, text in
                 re.findall(r'<a class="card" href="([^"]+)">\s*<span class="card-title">([^<]*)</span>\s*<span class="card-text">([^<]*)</span>', page)]
        prefix = "/en" if root != site else ""
        assert [href for href, _, _ in cards] == [prefix + path for path in ("/units/", "/buildings/", "/encounters/", "/missions/", "/status-effects/", "/changelog/")]
        assert all(0 < len(text) <= 110 and ";" not in text and "；" not in text for _, _, text in cards), cards  # one sentence
        assert page.count('class="meta source-line"') == 1 and f'<p class="meta source-line">{source} <a href="{prefix}/about/">' in page


def test_no_chip_holds_running_text(site):
    """Chips never wrap on wide screens, so a sentence inside one widens the page on a phone."""
    offenders = []
    for page in all_pages(site):
        html = page.read_text(encoding="utf-8")
        for text in re.findall(r'<(?:span|a) class="chip[^"]*">(?:<img[^>]*>)?([^<]{100,})<', html):
            offenders.append((page.relative_to(site).as_posix(), text[:60]))
    assert offenders[:5] == [] and offenders == [], offenders[:5]
