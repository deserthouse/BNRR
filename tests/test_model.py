"""The committed snapshot must load into a model that passes every referential check.

Pinned values were read from Steam build 26921030. A game update legitimately changes them: after
re-extracting, review the new numbers and update them together with the snapshot.
"""
from __future__ import annotations

from pathlib import Path

from bnrr.model import Model, load_snapshot, snapshot_order

EXPECTED_COUNTS = {
    "units": 932, "abilities": 588, "status_effects": 41, "encounters": 4817, "encounter_groups": 317,
    "spawn_tables": 295, "missions": 1310, "levels": 70,
}
CONFIGS_BUNDLE = "BattleNations_Data/StreamingAssets/aa/StandaloneWindows64/configs_assets_all_62511d8383389ca43ef3410ea5c1ebc0.bundle"
METADATA_FILE = "BattleNations_Data/il2cpp_data/Metadata/global-metadata.dat"


def test_snapshot_passes_validation(model):
    report = model.validate()
    assert report["errors"] == []
    assert report["ok"] is True
    assert report["counts"] == EXPECTED_COUNTS


def test_snapshot_provenance(model):
    meta = model.meta
    assert meta["build_id"] == f"{meta['game_version']}-steam-{meta['steam_build_id']}"
    assert {CONFIGS_BUNDLE, METADATA_FILE} <= set(meta["source_sha256"])
    assert all(len(digest) == 64 for digest in meta["source_sha256"].values())
    assert meta["counts"]["configs"] == len(model.snapshot.configs) == 31
    assert set(model.strings) == {"en", "zh-hans"}


def test_validation_reports_a_broken_reference(model):
    broken = Model(load_snapshot(model.snapshot.path))
    broken.abilities[4].stats["damage_type"] = 999
    broken.units[299].immunities.append(9999)
    errors = broken.validate()["errors"]
    assert not broken.validate()["ok"]
    assert "ability 4: unknown damage_type 999" in errors
    assert "unit 299: immunity to unknown status 9999" in errors


def test_reverse_links_match_known_values(model):
    trooper = model.units[299]  # Arctic Trooper
    assert (trooper.max_rank, len(trooper.weapons), trooper.immunities, len(trooper.army_ids)) == (6, 1, [3, 9], 32)
    assert all(aid in model.encounters for aid in trooper.army_ids)
    gas = model.abilities[4]  # Stinging Gas
    assert (gas.stats["status_effects"], gas.user_unit_ids[:4]) == ({"9": 30.0}, [8, 9, 10, 11])
    assert all(uid in model.units for uid in gas.user_unit_ids)
    cold = model.status_effects[9]
    assert (4, 30.0) in cold.applier_ids
    for status in model.status_effects.values():
        expected = sorted(u.id for u in model.units.values() if status.id in u.immunities)
        assert status.immune_unit_ids == expected
        assert all(aid in model.abilities for aid, _ in status.applier_ids)


def test_missions_and_spawn_tables_link_to_encounters(model):
    assert sum(1 for aid in model.encounters if model.mission_references(aid)) == 2160
    assert sum(1 for aid in model.encounters if model.army_tables(aid)) == 1154
    for army_id in model.encounters:
        for mission_id, text_key, count in model.mission_references(army_id):
            assert mission_id in model.missions and count >= 1
        for table_id, percent in model.army_tables(army_id):
            assert table_id in model.spawn_tables and percent > 0
    # The game itself references objective texts that no string table defines (dangling keys).
    dangling = {text_key for aid in model.encounters for _, text_key, _ in model.mission_references(aid)
                if text_key and text_key not in model.strings["en"]}
    assert "bp_season_defeat_jedrek_encounter_obj_0" in dangling


def test_validation_warns_about_dangling_text_keys(model):
    warnings = model.validate()["warnings"]
    assert any("mission titles have no text in the game" in w for w in warnings)
    assert any("objective texts have no text in the game" in w for w in warnings)


def test_spawn_percent_is_not_a_probability(model):
    table = model.spawn_tables[1]
    assert table["spawn_interval_minutes"] == {"min": 10.0, "max": 10.5}
    assert table["levels"] == {"min": 10, "max": 19}
    assert sum(e["spawn_percent"] for e in table["encounters"]) == 60  # six entries at 10: not 100


def test_text_fallback_semantics(model):
    assert (model.text("s_trooper_name", "zh-hans"), model.text("s_trooper_name", "en")) == ("步兵", "Trooper")
    assert model.text("no_such_key_anywhere", "zh-hans", fallback="") == ""
    assert model.text("no_such_key_anywhere", "zh-hans") == "no_such_key_anywhere"
    assert model.text(None, "en", fallback="x") == "x"


def test_snapshot_order_sorts_by_version_then_build():
    names = ["4.21.0-steam-26921030", "4.9.0-steam-1", "4.21.0-steam-26920000"]
    ordered = [p.name for p in sorted((Path(n) for n in names), key=snapshot_order)]
    assert ordered == ["4.9.0-steam-1", "4.21.0-steam-26920000", "4.21.0-steam-26921030"]
