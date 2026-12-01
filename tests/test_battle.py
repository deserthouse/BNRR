"""The interactive battlefield and the lineup sandbox: what the build hands to the script, read off the client data."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from bnrr.site.battle import DEFAULT_LAYOUT, encounter_payload, field_data, grid_rows, sandbox_data, unlock_rank, unit_payload

ROOT = Path(__file__).resolve().parent.parent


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


def test_field_data_holds_the_grid_the_versions_and_their_abilities(model):
    f = _formatter(model)
    data = field_data(model, f, model.units[506])
    assert data["unit"] == 506 and [u["id"] for u in data["units"]] == [506, 525]
    assert set(data["abilities"]) == {"216", "218"} and data["grid"] == grid_rows(model)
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
    from bnrr.site.labels import Formatter
    return Formatter(model, "zh-hans")


def test_built_site_ships_the_widget_the_sandbox_page_and_its_data(site, model):
    zh = (site / "units" / "506" / "index.html").read_text(encoding="utf-8")
    lab = zh.split('<div class="battle-lab"', 1)[1]
    assert 'class="battle-controls"' in lab and 'class="battle-rank"' in lab and 'class="battle-variant"' in lab
    assert lab.count('class="battle-show"') == 2 and 'class="battle-hint" hidden' in lab
    payload = json.loads(re.search(r'<script type="application/json" class="battle-data">(.*?)</script>', lab, re.S).group(1).replace("<\\/", "</"))
    assert payload["unit"] == 506 and set(payload["abilities"]) == {"216", "218"} and payload["units"][0]["name"] == "步兵"
    assert '<script src="/battle.js" defer></script>' in zh and (site / "battle.js").is_file()
    # the server-drawn picture of the first ability stays for visitors without scripts: thirteen cells a side
    assert zh.count('class="cell enemy void"') + zh.count('class="cell own void"') == 4 and 'class="cell own unit"' in zh
    assert 'class="ability-card"' in zh and zh.count('<div class="field">') == 1  # one field for the page, none inside the cards
    english = (site / "en" / "units" / "506" / "index.html").read_text(encoding="utf-8")
    assert "Trooper" in english  # the variant list is in the page's language; the script's own words arrive with the script
    # the orphan ability page keeps a static picture of its own
    orphan = (site / "abilities" / "14" / "index.html").read_text(encoding="utf-8")
    assert 'class="ability-card"' in orphan and "<dt>" in orphan
    # the sandbox page and its data files, in both languages
    for lang, folder, name in (("zh-hans", "", "步兵"), ("en", site_en(), "Trooper")):
        page = (site / folder / "battle" / "index.html").read_text(encoding="utf-8")
        assert 'class="sandbox"' in page and 'data-lang="%s"' % lang in page and "battle.js" in page
        units = json.loads((site / "data" / lang / "battle-units.json").read_text(encoding="utf-8"))
        encounters = json.loads((site / "data" / lang / "battle-encounters.json").read_text(encoding="utf-8"))["encounters"]
        abilities = json.loads((site / "data" / lang / "battle-abilities.json").read_text(encoding="utf-8"))
        assert next(u for u in units["units"] if u["id"] == 506)["name"] == name and len(encounters) == 4699 and len(abilities) == 588
    assert "阵容沙盘" in (site / "battle" / "index.html").read_text(encoding="utf-8")
    assert "Lineup sandbox" in (site / "en" / "battle" / "index.html").read_text(encoding="utf-8")


def site_en():
    from bnrr.site import OTHER_LANG
    return OTHER_LANG


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed here")
def test_the_script_parses():
    subprocess.run(["node", "--check", str(ROOT / "bnrr" / "site" / "static" / "battle.js")], check=True)
