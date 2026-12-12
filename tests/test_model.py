"""The committed snapshot must load into a model that passes every referential check.

Pinned values were read from Steam build 26921030 and hold unchanged for 27031189 (4.21.1) and 27106409 (4.21.3). A game update
legitimately changes them: after re-extracting, review the new numbers and update them together with the
snapshot.
"""
from __future__ import annotations

import re
from pathlib import Path

from bnrr.model import RANK_STATS, STAT_ICONS, Model, load_snapshot, snapshot_order

EXPECTED_COUNTS = {
    "units": 932, "unit_groups": 494, "abilities": 588, "status_effects": 41, "encounters": 4817, "encounter_groups": 317,
    # buildings: what the build menus list; 4.21.4 added the holiday charity building (composition 254)
    "spawn_tables": 295, "missions": 1310, "levels": 70, "buildings": 226, "jobs": 422, "boss_strikes": 3,
}
# The bundle's file name carries its content hash, so it changes with every data update (4.21.0 → 4.21.1 did).
CONFIGS_BUNDLE = re.compile(r"BattleNations_Data/StreamingAssets/aa/StandaloneWindows64/configs_assets_all_[0-9a-f]{32}\.bundle")
METADATA_FILE = "BattleNations_Data/il2cpp_data/Metadata/global-metadata.dat"


def test_snapshot_passes_validation(model):
    report = model.validate()
    assert report["errors"] == []
    assert report["ok"] is True
    assert report["counts"] == EXPECTED_COUNTS


def test_snapshot_provenance(model):
    meta = model.meta
    assert meta["build_id"] == f"{meta['game_version']}-steam-{meta['steam_build_id']}"
    configs_bundles = [key for key in meta["source_sha256"] if CONFIGS_BUNDLE.fullmatch(key)]
    assert len(configs_bundles) == 1, configs_bundles
    assert METADATA_FILE in meta["source_sha256"]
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


def test_icon_coverage(model):
    """Every icon a page can show resolves to a file in the snapshot; the gaps are the game's own."""
    exported = model.snapshot.icons
    assert len(exported) == model.meta["counts"]["icons"] == 1515
    assert model.meta["icons"] == {"format": "webp", "size": 96}
    for name in ("barracks_icon", "shelter_icon", "field_quinoa_icon", "event_reward_steel", "npc_infected_event_boss_mission"):
        assert name in exported, name  # buildings, jobs and boss strike rewards export their icons too
    assert {u.id for u in model.units.values() if not u.icon} == {153, 212, 376, 505}  # config names none
    assert all(u.icon in exported for u in model.units.values() if u.icon)
    assert all(a.icon in exported for a in model.abilities.values())
    assert all(model.status_icon(s.id) in exported for s in model.status_effects.values())
    assert model.encounter_icon(4807) == "encounter_ridgy_didge_icon"  # named by the game, not shipped
    assert all(model.encounter_icon(a) in exported for a in model.encounters if a != 4807)
    # Damage icons: the game's same-named sprites; Projectile's "damage_projectile" is not shipped.
    by_member = {member: model.damage_type_icon(did) for member, did in model.damage_types.items() if did}
    assert by_member == {
        "Piercing": "damage_bullet", "Cold": "damage_cold", "Crushing": "damage_melee",
        "Explosive": "damage_explosion", "Fire": "damage_fire", "Torpedo": "damage_torpedo",
        "DepthCharge": "damage_depth_charge", "Melee": "damage_melee", "Shell": "damage_shell",
        "Projectile": None}
    assert set(by_member.values()) - {None} <= exported
    assert all(model.stat_icon(field) in exported for field in STAT_ICONS)
    assert {f for f in RANK_STATS if not model.stat_icon(f)} == {"defense", "pv"}  # the game ships no sprite for these
    # The lookup helpers return bare sprite names; only Model.icon() turns one into a site path.
    assert (model.units[299].icon, model.icon("s_arctic_trooper_icon")) == (
        "s_arctic_trooper_icon", "icons/s_arctic_trooper_icon.webp")
    assert model.icon("encounter_ridgy_didge_icon") is None
    assert model.icon(None) is None and model.icon("icons/s_arctic_trooper_icon.webp") is None  # paths are not names


def test_validation_warns_about_missing_icons(model):
    assert "1 encounter icon sprite(s) missing from the exported icon set: [4807]" in model.validate()["warnings"]
    broken = Model(load_snapshot(model.snapshot.path))
    broken.units[299].icon = "renamed_by_a_game_update"
    broken.snapshot.icons.discard("damage_fire")
    report = broken.validate()
    assert report["ok"] is True  # an icon is decoration: its absence is not a broken reference
    assert "1 unit icon sprite(s) missing from the exported icon set: [299]" in report["warnings"]
    assert "site-assigned icon sprites missing from the exported icon set: ['damage_fire']" in report["warnings"]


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


def test_unit_groups_order_versions_and_report_encounter_levels(model):
    """Units sharing a display name are one group: the trainable version first, then the fixed-stat
    enemy versions from weakest to strongest. Enemy versions are tiered by encounter level."""
    assert sum(1 for g in model.unit_groups.values() if len(g) > 1) == 183  # names with several versions
    assert sum(len(g) for g in model.unit_groups.values()) == len(model.units)
    assert [u.id for u in model.unit_groups["air_ancient_fragment_name"]] == [6, 1, 2, 3, 4, 5]
    assert model.unit_level_range(1) == (10, 25) and model.unit_level_range(5) == (55, 65)
    assert model.unit_level_range(6) is None  # the player version is never fielded by an encounter
    # every group shares its class almost always; when it does not, the page shows each version's own
    assert sum(1 for g in model.unit_groups.values() if len({u.class_id for u in g}) > 1) == 4
    for units in model.unit_groups.values():
        ranks = [model.side_rank(u.side) for u in units]
        assert ranks == sorted(ranks)


def test_buildings_jobs_and_boss_strikes_link_up(model):
    """Buildings come from the build menus; training buildings name units, the rest name jobs."""
    barracks = model.buildings[119]
    assert (model.text(barracks.menu["name"], "en"), model.text(barracks.menu["name"], "zh-hans")) == ("Barracks", "练兵营")
    assert barracks.categories == [3] and barracks.size == (4, 4) and len(barracks.upgrade_levels) == 15
    assert 506 in barracks.unit_ids and model.units[506].trainer_ids == [119]  # the Trooper is trained here
    assert sum(1 for u in model.units.values() if u.trainer_ids) == 188
    assert sum(1 for b in model.buildings.values() if b.job_ids) == 42
    job = model.jobs[3]
    assert (job.name_key, job.cost, job.build_time, job.building_level) == ("job_bakery_05_name", {"gold": 1}, 5, None)
    assert [28 for b in (model.buildings[28],) if 3 in b.job_ids] == [28]
    assert sorted(model.boss_strikes) == [1, 2, 3]
    tiers = model.boss_strikes[3].tiers
    assert len(tiers) == 11 and tiers[0]["required_completion_points"] == 4675
    assert tiers[2]["rewards"] == {"units": {"574": 3}}
    assert model.validate()["ok"] is True
