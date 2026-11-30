"""The version diff must report exactly the changes between two models and nothing else."""
from __future__ import annotations

import copy

from bnrr.diff import diff_models, diff_snapshots, flatten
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


def test_diff_snapshots_cli_shape(snapshot_dir):
    result = diff_snapshots(snapshot_dir, snapshot_dir)
    assert result["changes"] == [] and result["by_kind"] == {}
    assert snapshot_dir.name in result["summary_text"]
