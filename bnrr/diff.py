"""Compare two build snapshots and list every difference.

Comparison works on the normalized model so that unrelated reordering inside the game's files never
shows up as a change. Each change records the localization key of the entity so the site can name it
in either language. What the site shows without a normalized comparison of its own (the zone, layout and
tag tables of ``battle_config``, and the building, job, mission, boss strike and status family tables) is
compared as raw JSON, so that a change in it cannot go unreported.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

from .model import Model, config_of, load_snapshot

UNIT_RANK_FIELDS = (
    "hp", "armor_hp", "accuracy", "dodge", "bravery", "critical", "defense", "power", "pv", "ability_slots",
    "armor_def_style", "damage_mods", "armor_damage_mods", "level_cutoff", "level_up_cost", "level_up_time",
    "level_up_rewards", "rewards", "prereqs_for_level", "min_drop_level",
)
# Sections of battle_config shown as they are on the settings page (classes and settings are compared above them).
BATTLE_CONFIG_SECTIONS = ("zones", "layouts", "tag_hierarchy")
# Config tables the site shows without a normalized comparison of their own; compared as raw JSON by file name.
RAW_TABLES = ("status_effect_families_config", "structure_menu", "compositions", "job_info", "boss_strike_config",
              "missions")


def flatten(value: Any, prefix: str = "") -> Dict[str, Any]:
    """Flatten nested dicts/lists into {path: scalar}; list positions are part of the path."""
    if isinstance(value, dict):
        out: Dict[str, Any] = {}
        for key in sorted(value, key=str):
            out.update(flatten(value[key], f"{prefix}.{key}" if prefix else str(key)))
        return out
    if isinstance(value, list):
        out = {}
        for i, item in enumerate(value):
            out.update(flatten(item, f"{prefix}[{i}]"))
        return out
    return {prefix: value}


def _changes(kind: str, ident: int, name_key: str, label: str, old: Any, new: Any, out: List[dict]) -> None:
    """Record every flattened path whose value differs; ``label`` becomes the path prefix."""
    before, after = flatten(old, label), flatten(new, label)
    for path in sorted(set(before) | set(after)):
        if before.get(path) != after.get(path):
            out.append({"kind": kind, "id": ident, "name_key": name_key, "label": label, "field": path,
                        "old": before.get(path), "new": after.get(path)})


def diff_models(older: Model, newer: Model) -> List[dict]:
    changes: List[dict] = []
    for kind, old_table, new_table, name_of in (
        ("unit", older.units, newer.units, lambda u: u.name_key),
        ("ability", older.abilities, newer.abilities, lambda a: a.name_key),
        ("status_effect", older.status_effects, newer.status_effects, lambda s: str(s.config.get("family"))),
    ):
        for ident in sorted(set(old_table) | set(new_table)):
            if ident not in old_table:
                changes.append({"kind": kind, "id": ident, "name_key": name_of(new_table[ident]), "label": "added",
                                "field": "", "old": None, "new": True})
                continue
            if ident not in new_table:
                changes.append({"kind": kind, "id": ident, "name_key": name_of(old_table[ident]), "label": "removed",
                                "field": "", "old": True, "new": None})
                continue
            old_item, new_item = old_table[ident], new_table[ident]
            if kind == "unit":
                _diff_unit(old_item, new_item, changes)
            elif kind == "ability":
                _changes(kind, ident, new_item.name_key, "stats", old_item.stats, new_item.stats, changes)
                _changes(kind, ident, new_item.name_key, "unlocks", old_item.unlocks, new_item.unlocks, changes)
            else:
                _changes(kind, ident, name_of(new_item), "config", old_item.config, new_item.config, changes)
    # Whole-table comparisons: the first path segment is the entity id.
    _changes("class", 0, "", "", older.classes, newer.classes, changes)
    _changes("class", 0, "", "cutoffs", older.class_cutoffs, newer.class_cutoffs, changes)
    _changes("setting", 0, "", "", older.settings, newer.settings, changes)
    _changes("level", 0, "", "", older.levels, newer.levels, changes)
    _changes("spawn_table", 0, "", "", older.spawn_tables, newer.spawn_tables, changes)
    _changes("encounter", 0, "", "", older.encounters, newer.encounters, changes)
    # Sections and tables shown as they are: the label names the section or file, the path the field inside it.
    older_config, newer_config = older.snapshot.configs["battle_config"], newer.snapshot.configs["battle_config"]
    for section in BATTLE_CONFIG_SECTIONS:
        _changes("setting", 0, "", section, older_config.get(section), newer_config.get(section), changes)
    for table in RAW_TABLES:
        _changes("config", 0, "", table, older.snapshot.configs.get(table), newer.snapshot.configs.get(table), changes)
    return changes


def _diff_unit(old: Any, new: Any, out: List[dict]) -> None:
    base_old = {"class_id": old.class_id, "side": old.side, "tags": old.tags, "immunities": old.immunities,
                "requirements": old.requirements, "healing": old.healing, "blocking": old.blocking,
                "death_spawned_unit": old.death_spawned_unit, "transformation_table": old.transformation_table}
    base_new = {"class_id": new.class_id, "side": new.side, "tags": new.tags, "immunities": new.immunities,
                "requirements": new.requirements, "healing": new.healing, "blocking": new.blocking,
                "death_spawned_unit": new.death_spawned_unit, "transformation_table": new.transformation_table}
    _changes("unit", new.id, new.name_key, "base", base_old, base_new, out)
    for label, old_ranks, new_ranks in (("rank", old.ranks, new.ranks), ("pvp_rank", old.pvp_ranks, new.pvp_ranks)):
        for index in range(max(len(old_ranks), len(new_ranks))):
            o = {f: old_ranks[index].get(f) for f in UNIT_RANK_FIELDS} if index < len(old_ranks) else {}
            n = {f: new_ranks[index].get(f) for f in UNIT_RANK_FIELDS} if index < len(new_ranks) else {}
            _changes("unit", new.id, new.name_key, f"{label}{index + 1}", o, n, out)
    old_weapons = _weapon_view(old)
    new_weapons = _weapon_view(new)
    _changes("unit", new.id, new.name_key, "weapons", old_weapons, new_weapons, out)


def _weapon_view(unit: Any) -> Dict[str, Any]:
    return {
        str(w.slot): {"name": w.name_key, "stats": w.stats, "abilities": w.ability_ids,
                      "pvp_abilities": w.pvp_ability_ids, "pvp_stats": w.pvp_stats}
        for w in unit.weapons
    }


def diff_snapshots(older_dir: Path, newer_dir: Path) -> Dict[str, Any]:
    older, newer = load_snapshot(older_dir), load_snapshot(newer_dir)
    changes = diff_models(Model(older), Model(newer))
    by_kind: Dict[str, int] = {}
    for change in changes:
        by_kind[change["kind"]] = by_kind.get(change["kind"], 0) + 1
    summary = f"{len(changes)} changes from {older.build_id} to {newer.build_id}: " + ", ".join(
        f"{v} {k}" for k, v in sorted(by_kind.items()))
    return {"older": older.build_id, "newer": newer.build_id, "changes": changes,
            "by_kind": by_kind, "summary_text": summary}
