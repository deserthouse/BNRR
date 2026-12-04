"""The version diff must report exactly the changes between two models and nothing else."""
from __future__ import annotations

import copy
from pathlib import Path

from bnrr.diff import RAW_TABLES, diff_models, diff_snapshots, flatten
from bnrr.model import Model, load_snapshot


def changed(model_a: Model, model_b: Model):
    return {(c["kind"], c["id"], c["field"]) for c in diff_models(model_a, model_b)}


def test_identical_models_produce_no_changes(model):
    assert diff_models(model, copy.deepcopy(model)) == []


def test_rank_stat_change_is_reported_with_rank_and_field(model):
    older = copy.deepcopy(model)
    unit = older.units[299]
    unit.ranks[2]["hp"] = unit.ranks[2]["hp"] - 15
    unit.ranks[0]["level_up_cost"]["gold"] = 1
    older.abilities[4].stats["attack"] = 99
    older.status_effects[24].config["duration"] = 9
    older.levels[5]["population_limit"] = 1
    older.spawn_tables[1]["encounters"][0]["spawn_percent"] = 11
    assert changed(older, model) == {
        ("unit", 299, "rank3.hp"), ("unit", 299, "rank1.level_up_cost.gold"),
        ("ability", 4, "stats.attack"), ("status_effect", 24, "config.duration"),
        ("level", 0, "5.population_limit"), ("spawn_table", 0, "1.encounters[0].spawn_percent"),
    }
    record = next(c for c in diff_models(older, model) if c["field"] == "rank3.hp")
    assert (record["old"], record["new"]) == (model.units[299].ranks[2]["hp"] - 15, model.units[299].ranks[2]["hp"])
    assert record["name_key"] == model.units[299].name_key


def test_added_and_removed_entities(model):
    older = copy.deepcopy(model)
    removed_ability = older.abilities.pop(4)
    removed_unit = older.units.pop(299)
    assert ("ability", 4, "") in changed(older, model) and ("unit", 299, "") in changed(older, model)
    newer = copy.deepcopy(model)
    newer.abilities[999999] = removed_ability
    newer.units[999999] = removed_unit
    diff = changed(model, newer)
    assert ("ability", 999999, "") in diff and ("unit", 999999, "") in diff


def test_weapon_and_unlock_changes(model):
    older = copy.deepcopy(model)
    older.units[299].weapons[0].stats["ammo"] = 99
    older.abilities[8].unlocks[299] = {"cost": {"gold": 5}}
    assert {("unit", 299, "weapons.1.stats.ammo")} <= changed(older, model)
    assert any(f.startswith("unlocks.") for k, i, f in changed(older, model) if (k, i) == ("ability", 8))


def test_flatten_orders_and_indexes_lists_deterministically():
    assert flatten({"b": 1, "a": [10, {"c": 2}]}) == {"a[0]": 10, "a[1].c": 2, "b": 1}
    assert flatten(3) == {"": 3}


def committed_snapshot(build_id: str) -> Path:
    found = [p for p in (Path(__file__).resolve().parent.parent / "data" / "builds").iterdir() if p.name == build_id]
    assert len(found) == 1, build_id
    return found[0]


def test_sections_and_tables_shown_as_they_are_are_compared(model):
    """The first real update (4.21.0 → 4.21.1) moved the attacker's unit slots in zone 2 from 7 to 10 and the
    diff did not see it. The zone, layout and tag tables of battle_config and the building, job, mission,
    boss strike, build menu and status family tables are compared as raw JSON, by section or file name."""
    older = copy.deepcopy(model)
    raw = older.snapshot.configs
    raw["battle_config"]["zones"]["2"]["unit_slots"]["attacker"]["basic"] -= 1
    raw["battle_config"]["layouts"]["1"]["base_grids"]["attacker"][0][0] += 1
    raw["battle_config"]["tag_hierarchy"]["6"].append(1)
    raw["status_effect_families_config"]["1"]["color_hex"] = "000000"
    raw["structure_menu"]["menus"][0]["category_icon"] = "x"
    raw["compositions"]["1"].append({"_t": "test_config"})
    raw["job_info"]["1"]["cost"]["gold"] = 1
    raw["boss_strike_config"]["1"]["tier_info"][0]["required_completion_points"] = 1
    raw["missions"]["1"][0]["description"] = "x"
    got = changed(older, model)
    assert {("setting", 0, "zones.2.unit_slots.attacker.basic"), ("setting", 0, "layouts.1.base_grids.attacker[0][0]"),
            ("setting", 0, "tag_hierarchy.6[1]")} <= got
    assert {("config", 0, "status_effect_families_config.1.color_hex"),
            ("config", 0, "structure_menu.menus[0].category_icon"), ("config", 0, "compositions.1[1]._t"),
            ("config", 0, "job_info.1.cost.gold"),
            ("config", 0, "boss_strike_config.1.tier_info[0].required_completion_points"),
            ("config", 0, "missions.1[0].description")} <= got
    assert {c[2].split(".")[0] for c in got if c[0] == "config"} == set(RAW_TABLES)
    assert not [c for c in got if c[0] in ("unit", "ability", "class")]  # the raw copies were changed, not the entities


def test_the_first_real_update_is_reported_field_by_field():
    """4.21.0 → 4.21.1 is a balance hotfix: one ability, seven units and the attacker's slots in zone 2."""
    result = diff_snapshots(committed_snapshot("4.21.0-steam-26921030"), committed_snapshot("4.21.1-steam-27031189"))
    assert result["by_kind"] == {"ability": 9, "unit": 98, "setting": 1}
    rows = {(c["kind"], c["id"], c["field"]): (c["old"], c["new"]) for c in result["changes"]}
    assert rows[("ability", 469, "stats.max_range")] == (3, 2)  # Massive Strike reaches one row less
    assert rows[("ability", 469, "stats.target_area.data[0].damage_percent")] == (50, 100)
    assert rows[("unit", 500, "rank1.defense")] == (45, 55) and rows[("unit", 500, "rank6.dodge")] == (45, 55)
    assert rows[("unit", 500, "weapons.2.stats.base_damage_min")] == (85, 104)
    assert rows[("unit", 866, "rank1.armor_damage_mods.cold")] == (1.0, 0.8)
    assert rows[("unit", 148, "base.healing.heal_cost.chem_vials")] == (15, 6)
    assert rows[("setting", 0, "zones.2.unit_slots.attacker.basic")] == (7, 10)
    assert {c["id"] for c in result["changes"] if c["kind"] == "unit"} == {148, 500, 522, 832, 866, 869, 913}
    assert "108 changes" in result["summary_text"]


def test_the_second_real_update_repeats_the_previous_snapshot_byte_for_byte():
    """4.21.1 → 4.21.3 fixed bugs only: every config, text, icon and enum file of the two snapshots is
    byte-identical and only meta.json (version, build id, fingerprints) differs. Pinned so that the empty
    comparison on the changelog page is a checked fact, not an assumption."""
    older, newer = committed_snapshot("4.21.1-steam-27031189"), committed_snapshot("4.21.3-steam-27106409")

    def listing(root: Path):
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}

    before, after = listing(older), listing(newer)
    assert before.keys() == after.keys() and len(before) == 1550
    assert [name for name in sorted(before) if before[name] != after[name]] == ["meta.json"]
    assert diff_snapshots(older, newer)["changes"] == []


def test_diff_snapshots_cli_shape(snapshot_dir):
    result = diff_snapshots(snapshot_dir, snapshot_dir)
    assert result["changes"] == [] and result["by_kind"] == {}
    assert snapshot_dir.name in result["summary_text"]
