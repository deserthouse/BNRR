"""The query side of 0.6.0, on the pages the server makes: prerequisites that name (and link) the missions,
encounters, buildings and units they talk about; the order of the waves an encounter fields, the same on its page
as in the sandbox, and a link from each wave to the sandbox; a building page whose headings are words, not config
names; a version-diff page whose field names can be read, with the config paths kept beside them.

The external review of 2026-12-04 found all of these wanting: barracks #119 said "3 missions" and named none,
its table of contents read "building_upgrade_config", and a unit's damage change was labelled
"weapons.2.stats.base_damage_max".
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import List, Tuple

import pytest

from bnrr.model import Model
from bnrr.site.labels import Formatter
from bnrr.site.views import army_waves, diff_field_label, mission_objectives, sandbox_link

HREF = re.compile(r'href="([^"]+)"')


def building_with(model: Model, kind: str):
    """(building, the first prerequisite of the given type on its menu)."""
    for building in model.buildings.values():
        for prereq in building.menu.get("prereqs") or []:
            if prereq.get("_t") == kind:
                return building, prereq
    pytest.skip(f"no building requires {kind}")


def test_requirements_name_their_missions_and_tell_any_from_all(model):
    f = Formatter(model, "zh-hans")
    _, any_of = building_with(model, "complete_any_mission_prereq_config")
    titles = "、".join(f.mission_title(int(mid)) for mid in any_of["mission_ids"])
    assert f.prereq(any_of) == "完成以下任一任务：" + titles
    _, all_of = building_with(model, "complete_all_missions_prereq_config")
    assert f.prereq(all_of) == "完成以下全部任务：" + "、".join(f.mission_title(int(mid)) for mid in all_of["mission_ids"])
    english = Formatter(model, "en")
    assert english.prereq(any_of) == "Complete any of these missions: " + ", ".join(
        english.mission_title(int(mid)) for mid in any_of["mission_ids"])


def test_a_long_list_of_names_ends_in_how_many_are_left(model):
    f = Formatter(model, "zh-hans")
    config = {"_t": "complete_all_missions_prereq_config", "mission_ids": list(range(1, 16))}
    text = f.prereq(config)
    listed = text.count("、") + 1 - 1  # the headline ends with a colon; the names are separated by one each
    assert text.endswith("等 3 个") and f.mission_title(13) not in text and f.mission_title(12) in text


def test_a_type_the_site_does_not_read_stays_as_written(model):
    f = Formatter(model, "zh-hans")
    config = {"_t": "enter_state_prereq_config", "state": 1}  # what the states are numbered is not in the configs
    assert f.prereq(config) == "enter_state_prereq_config state=1"
    assert str(f.prereq_html(config)) == '<span class="req raw">enter_state_prereq_config state=1</span>'
    # a type the site reads, with the entity it needs left out, is not guessed at
    assert f.prereq({"_t": "has_composition_prereq_config", "count": 2}) == "has_composition_prereq_config count=2"
    assert f.prereq({"_t": "create_structure_prereq_config", "count": 2}) == "create_structure_prereq_config count=2"


def test_an_objective_names_the_building_job_or_unit_it_talks_about(model):
    """Mission objectives: the type's verb and the field names say what is to be done with what, so the names
    replace the ids. A number named only `count` is not said to count times or things, so it stays beside the name
    as the config writes it."""
    f = Formatter(model, "zh-hans")
    camp, pillbox, barracks = f.building(7), f.building(77), f.building(119)
    own = {"_t": "has_composition_prereq_config", "composition_id": 7, "count": 2}
    assert f.prereq(own) == f"需拥有 2 个：{camp}" and f.prereq({**own, "count": 1}) == f"需拥有：{camp}"
    any_of = {"_t": "have_any_of_these_structures_prereq_config", "composition_ids": [77, 90], "count": 2}
    assert f.prereq(any_of) == f"需拥有其中任意 2 个：{pillbox}、{f.building(90)}"
    assert f.prereq({**any_of, "count": 1}) == f"需拥有其一：{pillbox}、{f.building(90)}"
    # a composition the site has no building page for stays as its number; the rest of the list is still named
    assert f.prereq({"_t": "building_level_prereq_config", "composition_ids": [255, 119], "level": 10}) == f"以下建筑达到 10 级：#255、{barracks}"
    # 254 was that number until 4.21.4 listed the holiday charity building in the build menu: it is named since
    assert f.prereq({"_t": "building_level_prereq_config", "composition_ids": [254, 119], "level": 10}) == f"以下建筑达到 10 级：{f.building(254)}、{barracks}"
    job = {"_t": "collect_job_prereq_config", "count": 3, "job_id": 174}
    assert f.prereq(job) == f"收取以下生产的产出：{f.job(174)}（count=3）"
    assert f.prereq({**job, "count": 1}) == f"收取以下生产的产出：{f.job(174)}"
    # the same verbs with no job or building named: whatever is produced, collected or built
    assert f.prereq({"_t": "collect_job_prereq_config", "count": 15}) == "收取生产的产出（count=15）"
    assert f.prereq({"_t": "collect_taxes_prereq_config", "count": 4}) == "收取税（count=4）"
    assert f.prereq({"_t": "building_assisted_prereq_config", "count": 5}) == "协助建造（count=5）"
    assert f.prereq({"_t": "collect_taxes_prereq_config", "composition_id": 119, "count": 3}) == f"收取以下建筑的税：{barracks}（count=3）"
    # a "project" is a unit in training: the building pages list the same ids under "the units it trains"
    assert f.prereq({"_t": "collect_project_prereq_config", "count": 3, "project_id": 506}) == "收取以下训练项目的产出：步兵（count=3）"
    assert f.prereq({"_t": "attack_npc_building_prereq_config", "composition_id": 8, "count": 1, "npc_id": 20}) == f"攻击 NPC #20 的以下建筑：{f.building(8)}"
    assert f.prereq({"_t": "create_structure_prereq_config", "composition_id": 119, "count": 2}) == f"建造以下建筑：{barracks}（count=2）"
    assert f.prereq({"_t": "units_killed_prereq_config", "count": 3, "unit_id": 386}) == f"击败以下单位 3 个：{f.unit(386)}"
    assert f.prereq({"_t": "turn_in_prereq_config", "resources": {"bars": 3}}) == "上交以下资源：" + "、".join(f.rewards({"bars": 3}))
    assert f.prereq({"_t": "enter_opponent_land_prereq_config", "opponent_id": 41}) == "进入对手 #41 的领地"
    assert f.prereq({"_t": "active_tag_prereq_config", "tags": ["promo_invasion_everyone_gvg"]}) == "以下标签处于激活状态：promo_invasion_everyone_gvg"
    assert f.prereq({"_t": "have_land_expansions_prereq_config", "count": 2}) == "拥有 2 块土地扩张"
    assert f.prereq({"_t": "min_population_capacity_prereq_config", "capacity": 78}) == "人口上限达到 78"
    english = Formatter(model, "en")
    assert english.prereq(job) == f"Collect the output of: {english.job(174)} (count=3)"
    assert english.prereq(own) == f"Needs 2 of: {english.building(7)}"


def test_mission_pages_link_what_their_objectives_name_and_say_how_they_word_them(site, model):
    f = Formatter(model, "zh-hans")
    page = (site / "missions" / "100" / "index.html").read_text(encoding="utf-8")
    assert '<a href="/encounters/encounter-rb/#e3860">' in page and "击败以下遭遇 2 次：" in page
    assert "条件的文字是本站按配置里的类型名和字段名转写的" in page
    english = (site / "en" / "missions" / "100" / "index.html").read_text(encoding="utf-8")
    assert '<a href="/en/encounters/encounter-rb/#e3860">' in english and "rest the pointer on one" in english
    # the conditions that occur on most mission pages are words now: not one of them is left as raw text
    trained = next(mid for mid, mission in model.missions.items()
                   if any(o["raw"] and o["raw"].get("_t") == "collect_project_prereq_config" for o in mission_objectives(model, mission, f)))
    target = mission_objectives(model, model.missions[trained], f)
    unit_id = next(o["raw"]["project_id"] for o in target if o["raw"] and o["raw"].get("_t") == "collect_project_prereq_config")
    page = (site / "missions" / str(trained) / "index.html").read_text(encoding="utf-8")
    # the link leads to the page the unit is on: its own, or the overview of the versions that share its name
    link = re.search(r'收取以下训练项目的产出：<a href="(/units/[^"]+/)">' + re.escape(f.unit(unit_id)) + "</a>", page)
    assert link, (trained, unit_id, f.unit(unit_id))
    left = set()
    for path in (site / "missions").glob("*/index.html"):
        left.update(html.unescape(raw).split(" ")[0] for raw in re.findall(r'<span class="req raw">([^<]+)</span>', path.read_text(encoding="utf-8")))
    assert not left & {"enter_opponent_land_prereq_config", "collect_job_prereq_config", "collect_project_prereq_config", "turn_in_prereq_config",
                       "attack_npc_building_prereq_config", "building_level_prereq_config", "has_composition_prereq_config"}


def test_encounters_and_units_in_a_requirement_are_named(model):
    f = Formatter(model, "zh-hans")
    config = {"_t": "defeat_encounter_set_prereq_config", "count": 3, "encounter_ids": [2, 3]}
    names = "、".join(f"{f.t(model.encounters[i]['name'])} #{i}" for i in (2, 3))
    assert f.prereq(config) == f"击败以下遭遇 3 次：{names}"
    unit_level = {"_t": "unit_level_prereq_config", "level": 4, "unit_type": 506}
    assert f.prereq(unit_level) == f"以下单位达到 R4：{f.unit(506)}"


def test_the_barracks_page_links_the_three_missions_it_needs(site, model):
    """Review item 06: the Barracks (#119) said "complete any mission: 3 missions" and named none of them."""
    for folder, headline in (("", "完成以下任一任务"), ("en", "Complete any of these missions")):
        page = (site / folder / "buildings" / "119" / "index.html").read_text(encoding="utf-8")
        chip = re.search(r'<span class="chip req" title="complete_any_mission_prereq_config mission_ids=\[201, 440, 454\]">(.*?)</span>', page)
        assert chip and headline in chip.group(1)
        for mid in (201, 440, 454):
            assert f'<a href="{"/en" if folder else ""}/missions/{mid}/">' in chip.group(1)
        # the configs the description was read from stay on the page, folded away
        assert "<details class=\"note raw-conditions\">" in page
        assert "<code>complete_any_mission_prereq_config mission_ids=[201, 440, 454]</code>" in page


def test_building_headings_are_words_and_keep_the_config_names_as_tooltips(site, model):
    """Review: the table of contents of a building page read "升级（building_upgrade_config）", "训练的单位
    （project_list_config）", and two column heads were the bare keys "rewards" and "building_level"."""
    page = (site / "buildings" / "119" / "index.html").read_text(encoding="utf-8")
    toc = re.search(r'<nav class="toc".*?</nav>', page, re.S).group(0)
    assert "building_upgrade_config" not in toc and "project_list_config" not in toc
    assert '<a href="#upgrades">升级</a>' in toc and '<a href="#units">训练的单位</a>' in toc
    assert "<h2>升级</h2>" in page
    # the config names are where a reader can still find them: in the tooltips of the headings they named
    assert '<th scope="col" title="input">训练花费</th>' in page
    assert '<dt title="construction_config.build_time">建造时间</dt>' in page and "建造时间（build_time）" not in page
    with_jobs = next(b for b in model.buildings.values() if b.job_ids and b.id in model.jobs or b.job_ids)
    jobs = (site / "buildings" / str(with_jobs.id) / "index.html").read_text(encoding="utf-8")
    assert "<th>rewards</th>" not in jobs and "<th>building_level</th>" not in jobs
    assert "<th scope=\"col\">产出</th>" in jobs and "<th scope=\"col\">所需建筑等级</th>" in jobs


def test_the_waves_without_a_number_come_first_as_in_the_sandbox(model):
    """The order cannot be read from the data, so the page and the sandbox agree on one: the group without a wave
    number first. 1,679 encounters list units without a wave number next to numbered waves; 1,669 of them have
    placed units both in that group and in wave 1 (1,602 of those let the two share cells), so the order is
    visible on the field for most of them."""
    mixed, on_the_field, sharing = 0, 0, 0
    for army in model.encounters.values():
        waves = army_waves(model, army, Formatter(model, "zh-hans"))
        numbers = [w["wave"] for w in waves]
        assert numbers == sorted(numbers, key=lambda n: (n is not None, n or 0)), army["name"]
        if None not in numbers or len(numbers) == 1:
            continue
        mixed += 1
        assert numbers[0] is None
        placed = army.get("units") or []
        first = {u.get("grid_id") for u in placed if u.get("grid_id") is not None and not u.get("wave_number")}
        wave_one = {u.get("grid_id") for u in placed if u.get("grid_id") is not None and u.get("wave_number") == 1}
        on_the_field += bool(first and wave_one)
        sharing += bool(first & wave_one)
    assert (mixed, on_the_field, sharing) == (1679, 1669, 1602)


def test_an_encounter_page_offers_each_wave_in_the_sandbox(site, model):
    page = (site / "encounters" / "bs-challenge-enc" / "index.html").read_text(encoding="utf-8")
    first = re.search(r'<span class="chip wave-label">(.*?)</span>', page).group(1)
    assert first == "未标注波次"
    assert "没标波次编号的单位排在最前，这只是本站的排版约定" in page
    links = [html.unescape(u) for u in HREF.findall(page) if u.startswith("/battle/")]
    assert links and all(re.fullmatch(r"/battle/#l=[12]&e=\d+&w=\d+", link) for link in links)
    english = (site / "en" / "encounters" / "bs-challenge-enc" / "index.html").read_text(encoding="utf-8")
    assert "Open in sandbox" in english and "/en/battle/#l=" in html.unescape(english)


def test_every_sandbox_link_names_a_wave_the_sandbox_can_load(site, model):
    """A link is only offered where it works: the sandbox's own data says which encounters it can place and which
    waves they have (0 for the units listed without a wave number)."""
    data = json.loads((site / "data" / "zh-hans" / "battle-encounters.json").read_text(encoding="utf-8"))["encounters"]
    known = {e["id"]: e for e in data}
    linked = set()
    for folder in ("", "en"):
        for path in sorted((site / folder / "encounters").glob("*/index.html")):
            for url in HREF.findall(path.read_text(encoding="utf-8")):
                match = re.fullmatch(r"/battle/#l=(\d)&e=(\d+)&w=(\d+)", html.unescape(url))
                if not match:
                    continue
                layout, army_id, wave = int(match.group(1)), int(match.group(2)), int(match.group(3))
                army = model.encounters[army_id]
                assert army_id in known, army_id  # the sandbox can place it
                assert layout == (army.get("layout_id") or 2)
                placed_waves = {u[2] for u in known[army_id]["units"]}
                # the wave has a placed enemy unit, or the army has none and the sandbox shows its player units
                assert wave in placed_waves or (known[army_id]["players"] and not placed_waves), (army_id, wave)
                linked.add((army_id, wave))
    assert set(known) <= {army_id for army_id, _ in linked}  # nothing placeable is left without a link
    assert len(linked) > 4000


def test_no_sandbox_link_where_the_game_gives_no_cell(model):
    bare = {"units": [{"unit_id": 506, "wave_number": 1}], "player_units": [], "layout_id": None}
    assert sandbox_link(1, bare) is None
    placed = {"units": [{"unit_id": 506, "grid_id": 7, "wave_number": None}], "player_units": []}
    assert sandbox_link(238, placed) == "/battle/#l=2&e=238&w=0"
    assert sandbox_link(238, placed, 3) is None  # wave 3 has no unit with a cell: the sandbox could show nothing
    # the real case: #4140 numbers a wave whose only unit stands without a cell
    army = model.encounters[4140]
    assert {(u.get("wave_number"), u.get("grid_id") is not None) for u in army["units"]} == {(None, True), (1, False)}
    assert sandbox_link(4140, army, 1) is None and sandbox_link(4140, army) == "/battle/#l=2&e=4140&w=0"
    players_only = {"units": [{"unit_id": 506, "wave_number": 2}], "player_units": [{"unit_id": 525, "grid_id": 2}], "layout_id": None}
    assert sandbox_link(9, players_only, 2) == "/battle/#l=2&e=9&w=2"


def test_diff_fields_are_named_and_the_path_stays_beside_them(model):
    f = Formatter(model, "zh-hans")
    unit = model.units[500]
    assert diff_field_label("unit", "rank3.accuracy", f) == "R3 · 命中率"
    assert diff_field_label("unit", "rank2.armor_damage_mods.fire", f) == "R2 · 受到的伤害 · 装甲 · 火焰"
    assert diff_field_label("unit", "rank1.level_up_cost.steel", f) == "R1 · 晋升费用 · 钢"
    assert diff_field_label("unit", "base.healing.heal_cost.gears", f) == "治疗费用 · 齿轮"
    assert diff_field_label("unit", "weapons.2.stats.base_damage_max", f, unit) == "副武器 · 最大伤害"
    assert diff_field_label("unit", "weapons.9.stats.base_damage_max", f, unit) == "武器 9 · 最大伤害"  # no such slot
    assert diff_field_label("ability", "stats.target_area.data[3].damage_percent", f) == "目标范围 · 第 4 格 · 伤害比例"
    assert diff_field_label("ability", "stats.max_range", f) == "射程"
    assert diff_field_label("level", "next_level_xp", f) == "升至下一级所需经验"  # the page drops the level's own number
    # a segment the site has no name for is left as it is, so the label never hides the path
    assert diff_field_label("unit", "rank1.something_new", f) == "R1 · something_new"


def test_the_diff_page_swaps_names_for_paths_only_on_request(site):
    page = (site / "changelog" / "index.html").read_text(encoding="utf-8")
    assert '<span class="readable" title="rank1.level_cutoff">R1 · 晋升所需 SP</span><code class="raw-key">rank1.level_cutoff</code>' in page
    assert '<button type="button" class="raw-toggle" data-raw-label="显示配置里的字段名" data-readable-label="显示可读名称" hidden>' in page
    english = (site / "en" / "changelog" / "index.html").read_text(encoding="utf-8")
    assert ">Secondary · Max damage</span><code class=\"raw-key\">weapons.2.stats.base_damage_max</code>" in english


def test_every_page_carries_the_compact_header_and_the_search_kinds(site):
    for folder, kinds in (("", '{"unit": "兵种"'), ("en", '{"unit": "unit"')):
        page = (site / folder / "units" / "506" / "index.html").read_text(encoding="utf-8")
        assert '<button class="menu-toggle" type="button" aria-expanded="false" aria-controls="site-nav">' in page
        assert '<nav class="nav" id="site-nav"' in page and '<nav class="subnav" id="site-tabs"' in page
        assert "<div class=\"search\" data-base=" in page and kinds in page
        assert "matchMedia('(max-width: 640px)')" in page  # the mark is set before the first paint
        # without JavaScript the marks are absent and the header is the full one: nothing in the page hides the nav
        assert "html.compact.js .nav" in (Path(__file__).resolve().parent.parent / "bnrr" / "site" / "static" / "style.css").read_text(encoding="utf-8")
