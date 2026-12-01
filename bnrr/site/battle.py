"""What the interactive battlefield (unit pages) and the lineup sandbox need from the model, as plain JSON.

Coordinates follow the game's own: a cell is (side, row, col) with row 0 the front row, and a side's cells are
the usable ones of ``battle_config.layouts[*].base_grids`` — five in the front and middle rows and the three
middle ones in the back row (corners marked 2 are never used; the raid layout has three per row). Ability
tiles keep the config's (x, y): x counts columns from the origin cell, y counts rows with the negative side
towards the enemy.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from ..model import Ability, Model, Unit
from .labels import Formatter

DEFAULT_LAYOUT = 2  # the layout of every attack and occupation battle; 1 is the raid layout
RANK_STATS = ("hp", "armor_hp", "accuracy", "dodge", "defense", "critical", "power", "bravery")
WEAPON_STATS = ("ammo", "reload_time", "base_damage_min", "base_damage_max", "base_atk", "base_crit_percent", "range_bonus")


def grid_rows(m: Model, layout_id: int = DEFAULT_LAYOUT) -> List[List[int]]:
    """Usable cells of one side: three rows of five flags (1 = a cell), row 0 being the front row."""
    layouts = m.layouts.get(str(layout_id)) or m.layouts["2"]
    return [[1 if value == 1 else 0 for value in row] for row in layouts["base_grids"]["attacker"]]


def unlock_rank(ability: Ability, unit_id: int) -> int:
    """The rank at which a unit gains an ability (1 when it has it from the start)."""
    for prereq in (ability.unlocks.get(unit_id) or {}).get("prereqs") or []:
        if prereq.get("_t") == "unit_level_prereq_config" and prereq.get("unit_type") == unit_id:
            return int(prereq.get("level") or 1)
    return 1


def unit_abilities(unit: Unit) -> List[int]:
    return sorted({aid for w in unit.weapons for aid in w.ability_ids + w.pvp_ability_ids})


def ability_payload(ability: Ability, m: Model, f: Formatter) -> Dict[str, Any]:
    stats = ability.stats
    area = stats.get("target_area") or {}
    tiles = [[t["pos"].get("x", 0), t["pos"].get("y", 0), t.get("damage_percent"), t.get("weight"), t.get("order")]
             for t in area.get("data") or [] if "pos" in t]
    splash = [[t["pos"].get("x", 0), t["pos"].get("y", 0), t.get("damage_percent")] for t in stats.get("damage_area") or [] if "pos" in t]
    return {
        "id": ability.id, "name": f.ability(ability.id), "icon": m.icon(ability.icon),
        "min": stats.get("min_range"), "max": stats.get("max_range"), "dir": stats.get("attack_direction"),
        "lof": m.line_of_fire_key(stats.get("line_of_fire")), "type": area.get("target_type"), "random": bool(area.get("random")),
        "tiles": tiles, "splash": splash, "shots": stats.get("shots_per_attack"), "attacks": stats.get("attacks_per_use"),
        "cooldown": stats.get("ability_cooldown"), "charge": stats.get("charge_time"), "ammo": stats.get("ammo_required"),
        "damage_type": stats.get("damage_type"), "targets": list(stats.get("targets") or []),
    }


def unit_payload(unit: Unit, m: Model, f: Formatter) -> Dict[str, Any]:
    weapons = [{
        "name": f.t(w.name_key) if w.name_key else f.weapon_type(w.type_id),
        "stats": {key: w.stats.get(key) for key in WEAPON_STATS},
        "abilities": list(w.ability_ids), "pvp": list(w.pvp_ability_ids),
    } for w in unit.weapons]
    levels = m.unit_level_range(unit.id)
    ability_ids = [aid for aid in unit_abilities(unit) if aid in m.abilities]
    return {
        "id": unit.id, "name": f.unit(unit.id), "icon": m.icon(unit.icon), "side": unit.side, "blocking": unit.blocking,
        "playerSide": unit.side in (m.sides.get("Player"), m.sides.get("Hero")),  # heroes fight on the player's side
        "group": [v.id for v in m.unit_groups[unit.name_key]], "level": list(levels) if levels else None,
        "ranks": [{key: rank.get(key, 0) for key in RANK_STATS} for rank in unit.ranks],
        "weapons": weapons, "abilities": ability_ids,
        "unlocks": {str(aid): unlock_rank(m.abilities[aid], unit.id) for aid in ability_ids},
    }


def field_data(m: Model, f: Formatter, unit: Unit) -> Optional[Dict[str, Any]]:
    """Everything the battlefield on a unit page needs: the grid, this unit and its same-name versions, their
    abilities. None for a unit whose versions have no ability at all (nothing to draw)."""
    group = m.unit_groups[unit.name_key]
    ability_ids = sorted({aid for v in group for aid in unit_abilities(v) if aid in m.abilities})
    if not unit_abilities(unit) or not ability_ids:  # a unit with no ability of its own has nothing to show
        return None
    return {
        "grid": grid_rows(m), "unit": unit.id,
        "units": [unit_payload(v, m, f) for v in group],
        "abilities": {str(aid): ability_payload(m.abilities[aid], m, f) for aid in ability_ids},
    }


def encounter_payload(army_id: int, m: Model, f: Formatter) -> Optional[Dict[str, Any]]:
    army = m.encounters[army_id]
    # wave 0 marks units the game lists without a wave number (the site shows them as an unnamed group)
    units = [[u.get("grid_id"), int(u["unit_id"]), u.get("wave_number") or 0] for u in army.get("units") or [] if u.get("grid_id") is not None]
    players = [[u.get("grid_id"), int(u["unit_id"])] for u in army.get("player_units") or [] if u.get("grid_id") is not None]
    if not units and not players:
        return None
    return {
        "id": army_id, "name": f.t(army.get("name")), "level": army.get("level"), "layout": army.get("layout_id") or DEFAULT_LAYOUT,
        "slots": army.get("attacker_slots"), "player_attacker": army.get("is_player_attacker"), "units": units, "players": players,
    }


def sandbox_data(m: Model, f: Formatter) -> Dict[str, Dict[str, Any]]:
    """Everything the lineup sandbox needs, as the three files it loads lazily."""
    encounters = [payload for army_id in sorted(m.encounters) if (payload := encounter_payload(army_id, m, f))]
    return {
        "units": {"grids": {key: grid_rows(m, int(key)) for key in m.layouts}, "units": [unit_payload(u, m, f) for u in m.units.values()]},
        "abilities": {str(a.id): ability_payload(a, m, f) for a in m.abilities.values()},
        "encounters": {"encounters": encounters},
    }


def to_json(data: Any) -> str:
    """Compact JSON, sorted keys, no spaces: these files are loaded by the sandbox page only."""
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
