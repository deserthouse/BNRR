"""The interactive battlefield and the lineup sandbox: what the build hands to the script, read off the client data,
and the one geometry behind both pictures — the server-drawn one and the page's."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from bnrr.site.battle import DEFAULT_LAYOUT, area, coverage, coverage_cases, encounter_payload, field_data, grid_rows, sandbox_data, unlock_rank, unit_payload
from bnrr.site.labels import Formatter
from bnrr.site.views import battlefield

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "bnrr" / "site" / "static" / "battle.js"
RUNNER = ROOT / "tests" / "js" / "coverage.js"


def test_each_side_has_thirteen_cells_and_row_zero_is_the_front(model):
    """battle_config.layouts marks the back row's corners unusable (value 2); no encounter ever places a unit there."""
    assert grid_rows(model, 2) == [[1, 1, 1, 1, 1], [1, 1, 1, 1, 1], [0, 1, 1, 1, 0]]
    assert grid_rows(model, 1) == [[0, 1, 1, 1, 0], [0, 1, 1, 1, 0], [0, 1, 1, 1, 0]]  # the raid layout
    assert DEFAULT_LAYOUT == 2
    for army in model.encounters.values():
        for entry in (army.get("units") or []) + (army.get("player_units") or []):
            grid_id = entry.get("grid_id")
            if grid_id is not None:
                assert grid_rows(model, army.get("layout_id") or 2)[grid_id // 5][grid_id % 5] == 1, (army, grid_id)


def test_unit_payload_carries_ranks_weapons_and_unlock_ranks(model):
    f = _formatter(model)
    trooper = unit_payload(model.units[506], model, f)
    assert trooper["playerSide"] is True and trooper["group"] == [506, 525] and len(trooper["ranks"]) == 6
    assert trooper["ranks"][0]["hp"] == 55 and trooper["ranks"][5]["power"] == 25
    assert trooper["weapons"][0]["stats"]["base_damage_min"] == 26 and trooper["abilities"] == [216, 218]
    assert trooper["unlocks"] == {"216": 1, "218": 4}  # Double Shot comes at rank 4
    assert unlock_rank(model.abilities[218], 506) == 4 and unlock_rank(model.abilities[216], 506) == 1
    rebel = unit_payload(model.units[525], model, f)  # the enemy version of the same name
    assert rebel["playerSide"] is False and rebel["group"] == [506, 525]
    assert trooper["level"] == [1, 45] and rebel["icon"] is not None


def test_field_data_holds_the_grid_the_versions_their_abilities_and_the_words_of_the_key(model):
    f = _formatter(model)
    data = field_data(model, f, model.units[506])
    assert data["unit"] == 506 and [u["id"] for u in data["units"]] == [506, 525]
    assert set(data["abilities"]) == {"216", "218"} and data["grid"] == grid_rows(model)
    assert data["key"]["range"] == "能打到" and data["key"]["clipped"] == "另有 {n} 格落在敌方场地之外"  # the script paints no words of its own
    shell = field_data(model, f, model.units[752])["abilities"]["77"]  # artillery: one target cell plus a splash
    assert shell["tiles"] == [[0, 0, 100, None, 1]] and shell["splash"][0][2] in (100, 25) and shell["min"] == 2
    checker = field_data(model, f, model.units[848])["abilities"]["380"]
    assert len(checker["tiles"]) == 21 and checker["type"] == 2 and shell["type"] == 2
    # a unit without any ability of its own gets no field
    bare = [u for u in model.units.values() if not u.weapons or not any(w.ability_ids + w.pvp_ability_ids for w in u.weapons)]
    for unit in bare[:5]:
        assert field_data(model, f, unit) is None, unit.id


def test_encounter_payload_keeps_cells_and_wave_groups(model):
    f = _formatter(model)
    army = encounter_payload(238, model, f)  # Dr. Vogel's army: a standing force and three waves of reinforcements
    assert army["layout"] == 2 and army["level"] == 15 and army["slots"] == 13
    waves = {}
    for grid_id, unit_id, wave in army["units"]:
        waves.setdefault(wave, []).append(grid_id)
    assert sorted(waves) == [0, 1, 2, 3] and [len(waves[w]) for w in (0, 1, 2, 3)] == [11, 9, 9, 7]
    for wave, cells in waves.items():  # inside one group no cell is used twice
        assert len(cells) == len(set(cells)), wave
    small = encounter_payload(6, model, f)
    assert small["players"] == [[2, 781]] and small["units"][0] == [0, 506, 0] and small["player_attacker"] is True
    assert small["name"]  # localized


def test_sandbox_data_covers_every_unit_ability_and_encounter_with_cells(model):
    f = _formatter(model)
    data = sandbox_data(model, f)
    assert set(data) == {"units", "abilities", "encounters"}
    assert data["units"]["grids"]["2"] == grid_rows(model) and len(data["units"]["units"]) == len(model.units)
    assert set(data["abilities"]) == {str(a.id) for a in model.abilities.values()}
    with_cells = [a for a in model.encounters.values()
                  if any(u.get("grid_id") is not None for u in (a.get("units") or []) + (a.get("player_units") or []))]
    assert len(data["encounters"]["encounters"]) == len(with_cells) == 4699


def _formatter(model):
    return Formatter(model, "zh-hans")


# -- what an attack covers: the one geometry behind the server-drawn picture and the page's script ------------
def _cells(hit_map):
    return {(int(R), int(col)): (tile["pct"], tile["weight"], tile["target"]) for key, tile in hit_map.items() for R, col in [key.split(":")]}


def test_a_fixed_area_lies_in_front_of_the_attacker_and_moves_with_it(model):
    """Chem Trooper's Chem Sweep (#130): the three cells of the row in front, each at 100%. In 0.5.0 the page's
    script drew none of them (and misplaced the cells of 71 more abilities): its rows ran the wrong way."""
    grid = grid_rows(model)
    sweep = area(model.abilities[130].stats)
    front = coverage(sweep, "own", 0, 2, None, grid)
    assert front["reach"] == [2] and front["landing"] is None and front["fixed"] and not front["inset"]
    assert front["hits"] == {(2, 1): {"pct": 100, "weight": None, "target": False}, (2, 2): {"pct": 100, "weight": None, "target": False},
                             (2, 3): {"pct": 100, "weight": None, "target": False}}
    assert front["numbers"] == "uniform" and front["clipped"] == 0
    edge = coverage(sweep, "own", 0, 0, None, grid)  # from the left edge: the left-hand cell is off the field
    assert sorted(edge["hits"]) == [(2, 0), (2, 1)] and edge["clipped"] == 1
    back = coverage(sweep, "own", 1, 2, None, grid)  # from the middle row the three cells lie on our own front row
    assert back["hits"] == {} and back["clipped"] == 3 and back["reach"] == []
    enemy = coverage(sweep, "enemy", 0, 2, None, grid)  # an attacking enemy sweeps our front row
    assert sorted(enemy["hits"]) == [(3, 1), (3, 2), (3, 3)] and enemy["reach"] == [3]


def test_a_target_centred_attack_lands_on_the_nearest_reachable_row_or_where_it_is_aimed(model):
    grid = grid_rows(model)
    rifle = area(model.abilities[216].stats)  # the Trooper's rifle, range 1-2, one target cell
    assert coverage(rifle, "own", 0, 2, None, grid)["landing"] == [1, 2]  # the enemy's middle row
    middle = coverage(rifle, "own", 1, 2, None, grid)  # from our middle row only the enemy's front row is in range
    assert middle["reach"] == [2] and middle["landing"] == [2, 2]
    aimed = coverage(rifle, "own", 0, 2, [2, 0], grid)
    assert aimed["landing"] == [2, 0] and aimed["hits"][(2, 0)]["target"]
    assert coverage(rifle, "own", 1, 2, [1, 4], grid)["landing"] == [2, 2]  # aimed at a row out of range: the default
    gun = area(model.abilities[1].stats)  # a machine gun reaches every row
    assert coverage(gun, "own", 0, 2, [0, 0], grid)["landing"] == [1, 2]  # a corner that does not exist is not a landing cell
    far = area(model.abilities[261].stats)  # minimum range 4: nothing in reach from the front row
    assert coverage(far, "own", 0, 2, None, grid)["near"] == [0, 1, 2]


def test_the_splash_spreads_away_from_the_attacker_and_the_cells_off_the_field_are_counted(model):
    grid = grid_rows(model)
    gun = area(model.abilities[1].stats)  # a machine gun: one target cell, the splash in a cross around it
    hit = coverage(gun, "own", 0, 2, None, grid)
    assert hit["landing"] == [1, 2] and hit["numbers"] == "pct" and hit["clipped"] == 0 and not hit["inset"]
    assert {(R, col): tile["pct"] for (R, col), tile in hit["hits"].items()} == {(1, 2): 100, (0, 2): 25, (2, 2): 25, (1, 1): 25, (1, 3): 25}
    front = coverage(gun, "own", 0, 2, [2, 2], grid)  # aimed at the enemy's front row: one splash cell falls on our own front row
    assert sorted(front["hits"]) == [(1, 2), (2, 1), (2, 2), (2, 3)] and front["clipped"] == 1
    artillery = area(model.abilities[77].stats)  # minimum range 2: the front row can be splashed, never aimed at
    assert coverage(artillery, "own", 0, 2, [2, 2], grid)["landing"] == [1, 2]
    raid = coverage(area(model.abilities[5].stats), "own", 0, 2, None, grid)  # Air Raid: a spread of cells, the splash goes beside the field
    assert raid["inset"] and len(raid["hits"]) == 7 and raid["clipped"] == 14  # 4 off the board, 3 on our own front row, 7 past the field's edge
    yo_yo = coverage(area(model.abilities[2].stats), "own", 0, 2, None, grid)  # random drops carry weights, not shares
    assert yo_yo["numbers"] == "weight" and yo_yo["hits"][(1, 2)]["weight"] == 82 and yo_yo["inset"]  # three cells, each with a splash


def test_a_back_facing_attack_has_no_rows(model):
    grid = grid_rows(model)
    stab = area(next(a for a in model.abilities.values() if a.stats.get("attack_direction") == 2).stats)
    out = coverage(stab, "own", 0, 2, None, grid)
    assert out["back"] and out["hits"] == {} and out["reach"] == [] and out["landing"] is None


def test_an_attacking_enemy_sees_the_attack_turned_around(model):
    """An enemy's area is turned around with its facing: what it covers from a cell is what we would cover from the
    opposite cell, mirrored. Checked for every ability and every cell, landings included."""
    for layout, grid in (("2", grid_rows(model)), ("1", grid_rows(model, 1))):
        width = len(grid[0]) - 1
        for ability in model.abilities.values():
            geometry = area(ability.stats)
            for side, row, col, landing in coverage_cases(geometry, grid):
                foe_landing = [5 - landing[0], width - landing[1]] if landing else None
                mine = coverage(geometry, "own" if side == "own" else "enemy", row, col, landing, grid)
                turned = coverage(geometry, "enemy" if side == "own" else "own", row, width - col, foe_landing, grid)
                mirror = lambda R, c: (5 - R, width - c)
                assert turned["reach"] == sorted(5 - R for R in mine["reach"]) and turned["near"] == sorted(5 - R for R in mine["near"])
                assert {mirror(*cell): tile for cell, tile in turned["hits"].items()} == {cell: tile for cell, tile in mine["hits"].items()}
                assert (turned["landing"] and list(mirror(*turned["landing"]))) == mine["landing"] and turned["clipped"] == mine["clipped"]


def test_the_server_drawn_picture_is_the_coverage_from_the_front_row(model):
    """views.battlefield lays out battle.coverage for the unit's default cell; the flag each enemy cell carries
    in the picture is the one the geometry gives it."""
    f = _formatter(model)
    grid = grid_rows(model)
    with_rows = 0
    for ability in model.abilities.values():
        picture = battlefield(ability.stats, model, f)
        if picture is None or picture["rows"] is None:
            continue
        with_rows += 1
        cov = coverage(area(ability.stats), "own", 0, 2, None, grid)
        for R, row in enumerate(picture["rows"]):
            for col, cell in enumerate(row["cells"]):
                if cell is None or R >= 3:
                    continue
                hit = cov["hits"].get((R, col))
                assert cell["hit"] == (hit is not None) and cell["target"] == bool(hit and hit["target"]), (ability.id, R, col)
                assert cell["range"] == (R in cov["reach"] and hit is None) and cell["near"] == (R in cov["near"] and hit is None)
    assert with_rows == 570


def _engine(model, request):
    """What the script's attack() covers, in a real browser engine where Playwright is installed, else under node;
    skipped where neither is at hand (CI runs the engine on one leg and node on the other)."""
    abilities = sandbox_data(model, _formatter(model))["abilities"]
    grids = {"2": grid_rows(model), "1": grid_rows(model, 1)}
    source = SCRIPT.read_text(encoding="utf-8")
    got = {}
    try:
        import pytest_playwright  # noqa: F401  (the plugin is installed: its page keeps the engine's loop)
    except ImportError:
        pytest_playwright = None
    if pytest_playwright:
        request.getfixturevalue("need_chromium")
        page = request.getfixturevalue("page")
        page.goto("about:blank")
        page.add_script_tag(path=str(RUNNER))
        page.evaluate("(src) => { new Function(src); }", source)  # the script parses in a real engine
        ids = sorted(abilities)
        for gid, grid in grids.items():
            got[gid] = {}
            for i in range(0, len(ids), 150):  # a chunk at a time: one answer of everything is too large to carry
                chunk = {aid: abilities[aid] for aid in ids[i:i + 150]}
                text = page.evaluate(
                    "([src, abilities, grid]) => { const m = {exports: {}}; new Function('module', 'exports', src)(m, m.exports);"
                    " return JSON.stringify(bnrrCoverage(m.exports, abilities, grid)); }", [source, chunk, grid])
                got[gid].update(json.loads(text))
        return "chromium", got
    if shutil.which("node"):
        for gid, grid in grids.items():
            run = subprocess.run(["node", str(RUNNER)], input=json.dumps({"abilities": abilities, "grid": grid}),
                                 capture_output=True, text=True, encoding="utf-8", check=True)
            got[gid] = json.loads(run.stdout)
        return "node", got
    pytest.skip("neither Playwright nor node is installed here")


def test_the_script_and_the_server_agree_on_what_every_attack_covers(model, request):
    """attack() in battle.js restates battle.coverage. Compared over every ability, from every cell of both sides,
    with every opposing cell as the landing cell, on both layouts: 275,872 looks. The 0.5.0 script drew 141
    abilities differently from the server-drawn picture and no test looked."""
    engine, got = _engine(model, request)
    abilities = sandbox_data(model, _formatter(model))["abilities"]
    looked, mismatches = 0, []
    for gid, grid in (("2", grid_rows(model)), ("1", grid_rows(model, 1))):
        for aid, geometry in abilities.items():
            for side, row, col, landing in coverage_cases(geometry, grid):
                key = f"{aid}|{side}|{row}|{col}|" + ("-" if landing is None else f"{landing[0]}.{landing[1]}")
                cov = coverage(geometry, side, row, col, landing, grid)
                want = {"reach": sorted(cov["reach"]), "near": sorted(cov["near"]),
                        "hits": {f"{R}:{c}": [tile["pct"], tile["weight"], tile["target"]] for (R, c), tile in cov["hits"].items()},
                        "landing": cov["landing"], "inset": cov["inset"], "clipped": cov["clipped"], "numbers": cov["numbers"],
                        "fixed": cov["fixed"], "back": cov["back"]}
                looked += 1
                if got[gid].get(key) != want:
                    mismatches.append((gid, key, want, got[gid].get(key)))
    assert looked == sum(len(part) for part in got.values()) == 275872, (engine, looked)
    assert mismatches[:3] == [] and len(mismatches) == 0, (engine, len(mismatches))


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed here")
def test_the_script_parses():
    subprocess.run(["node", "--check", str(SCRIPT)], check=True)


def test_built_site_ships_the_widget_the_sandbox_page_and_its_data(site, model):
    zh = (site / "units" / "506" / "index.html").read_text(encoding="utf-8")
    lab = zh.split('<div class="battle-lab"', 1)[1]
    assert 'class="battle-controls"' in lab and 'class="battle-rank"' in lab and 'class="battle-variant"' in lab
    assert lab.count('class="battle-show"') == 2 and 'class="battle-hint" aria-live="polite" hidden' in lab
    # the script paints its own key into the second line and hides the server-drawn one
    assert lab.index('class="field-key"') < lab.index('class="field-key js-key"') < lab.index('class="battle-hint"')
    assert 'class="battle-variant-note" hidden' in lab and 'class="note battle-facing-note" hidden' in lab and "左右对称的技能不受影响" in lab
    payload = json.loads(re.search(r'<script type="application/json" class="battle-data">(.*?)</script>', lab, re.S).group(1).replace("<\\/", "</"))
    assert payload["unit"] == 506 and set(payload["abilities"]) == {"216", "218"} and payload["units"][0]["name"] == "步兵"
    assert set(payload["key"]) >= {"range", "near", "hit", "target", "weight", "clipped", "numbers_dmg", "numbers_dmg_pct"} and "{" not in payload["key"]["range"]
    assert '<script src="/battle.js" defer></script>' in zh and (site / "battle.js").is_file()
    # the server-drawn picture of the first ability stays for visitors without scripts: thirteen cells a side
    assert zh.count('class="cell enemy void"') + zh.count('class="cell own void"') == 4 and 'class="cell own unit"' in zh
    assert 'class="ability-card"' in zh and zh.count('<div class="field">') == 1  # one field for the page, none inside the cards
    english = (site / "en" / "units" / "506" / "index.html").read_text(encoding="utf-8")
    assert "Trooper" in english and "Unit in the picture" in english  # the variant list is in the page's language
    # the orphan ability page keeps a static picture of its own
    orphan = (site / "abilities" / "14" / "index.html").read_text(encoding="utf-8")
    assert 'class="ability-card"' in orphan and "<dt>" in orphan
    # the sandbox page and its data files, in both languages
    for lang, folder, name in (("zh-hans", "", "步兵"), ("en", site_en(), "Trooper")):
        page = (site / folder / "battle" / "index.html").read_text(encoding="utf-8")
        assert 'class="sandbox"' in page and 'data-lang="%s"' % lang in page and "battle.js" in page
        assert 'class="field-key js-key"' in page and 'class="sb-share-out" hidden' in page and 'class="sb-retry"' in page
        key = json.loads(re.search(r'<script type="application/json" class="sandbox-labels">(.*?)</script>', page, re.S).group(1))
        if lang == "zh-hans":
            assert key["target"] == "落点" and "数字是基础伤害" in key["numbers_dmg"]
        else:
            assert key["target"] == "landing cell" and "base damage" in key["numbers_dmg"]
        units = json.loads((site / "data" / lang / "battle-units.json").read_text(encoding="utf-8"))
        encounters = json.loads((site / "data" / lang / "battle-encounters.json").read_text(encoding="utf-8"))["encounters"]
        abilities = json.loads((site / "data" / lang / "battle-abilities.json").read_text(encoding="utf-8"))
        assert next(u for u in units["units"] if u["id"] == 506)["name"] == name and len(encounters) == 4699 and len(abilities) == 588
    assert "阵容沙盘" in (site / "battle" / "index.html").read_text(encoding="utf-8")
    assert "Lineup sandbox" in (site / "en" / "battle" / "index.html").read_text(encoding="utf-8")


def site_en():
    from bnrr.site import OTHER_LANG
    return OTHER_LANG
