"""What the interactive battlefield (unit pages) and the lineup sandbox need from the model, as plain JSON.

Coordinates follow the game's own: a cell is (side, row, col) with row 0 the front row, and a side's cells are
the usable ones of ``battle_config.layouts[*].base_grids`` — five in the front and middle rows and the three
middle ones in the back row (corners marked 2 are never used; the raid layout has three per row). Absolute
rows 0..5 run from the enemy's back row to ours. Ability tiles keep the config's (x, y): x counts columns from
the origin cell, y counts rows away from the attacker.

``coverage`` is the one statement of what an attack covers from a cell. The server-drawn picture
(``views.battlefield``) is made from it, and ``attack()`` in ``static/battle.js`` restates it for the page; a
test compares the two over every ability and every cell.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..model import Ability, Model, Unit
from .labels import Formatter

DEFAULT_LAYOUT = 2  # the layout of every attack and occupation battle; 1 is the raid layout
RANK_STATS = ("hp", "armor_hp", "accuracy", "dodge", "defense", "critical", "power", "bravery")
WEAPON_STATS = ("ammo", "reload_time", "base_damage_min", "base_damage_max", "base_atk", "base_crit_percent", "range_bonus")
# The words of the legend under a field, all from the site's labels: the page's script keeps no copy of them.
KEY_LABELS = ("range", "near", "hit", "target", "weight", "clipped", "unreachable", "numbers_dmg", "numbers_dmg_pct", "numbers_pct")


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


def area(stats: Dict[str, Any]) -> Dict[str, Any]:
    """The geometry of one attack as its configs give it — the same numbers the page's script receives.

    ``type`` 1 is a fixed area, lying where it lies relative to the attacker; 2 is one that lands on a target
    cell. ``dir`` 2 is a back-facing attack, which has no rows to anchor to. Tiles are [x, y, damage percent,
    weight, order]; the splash around a hit is [x, y, damage percent].
    """
    target = stats.get("target_area") or {}

    def pos(tile: Dict[str, Any]) -> List[int]:
        return [int(tile["pos"].get("x") or 0), int(tile["pos"].get("y") or 0)]

    return {
        "min": stats.get("min_range"), "max": stats.get("max_range"), "dir": stats.get("attack_direction"),
        "type": target.get("target_type"), "random": bool(target.get("random")),
        "tiles": [pos(t) + [t.get("damage_percent"), t.get("weight"), t.get("order")] for t in target.get("data") or [] if "pos" in t],
        "splash": [pos(t) + [t.get("damage_percent")] for t in stats.get("damage_area") or [] if "pos" in t],
    }


def ability_payload(ability: Ability, m: Model, f: Formatter) -> Dict[str, Any]:
    stats = ability.stats
    return {
        **area(stats), "id": ability.id, "name": f.ability(ability.id), "icon": m.icon(ability.icon),
        "lof": m.line_of_fire_key(stats.get("line_of_fire")),
        "shots": stats.get("shots_per_attack"), "attacks": stats.get("attacks_per_use"),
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
        "grid": grid_rows(m), "unit": unit.id, "key": key_labels(f),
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


# -- what an attack covers -----------------------------------------------------------------------
def side_of(R: int) -> str:
    return "enemy" if R < 3 else "own"


def other(side: str) -> str:
    return "enemy" if side == "own" else "own"


def row_index(R: int) -> int:
    """A side's own row number of an absolute row: 0 is its front row."""
    return 2 - R if R < 3 else R - 3


def abs_row(side: str, row: int) -> int:
    return 3 + row if side == "own" else 2 - row


def key_labels(f: Formatter) -> Dict[str, str]:
    return {key: f.l(f"key_{key}") for key in KEY_LABELS}


def coverage(area: Dict[str, Any], side: str, row: int, col: int, landing: Optional[Sequence[int]], grid: Sequence[Sequence[int]]) -> Dict[str, Any]:
    """What an attack covers from one cell.

    ``reach`` and ``near`` are the opponent's absolute rows in range and inside the minimum range. ``hits`` maps
    each damaged cell (absolute row, column) to its share of the damage, its weight for a random drop and
    whether it is the landing cell; ``clipped`` counts the attack's cells that fall outside the opponent's
    usable cells. A fixed area lies where it lies relative to the attacker and cannot be aimed; a target-centred
    one lands on ``landing`` (the opponent's row and column) when that row is in reach, else on the reachable row
    nearest the opponent's middle row, middle column. One target cell with a splash spreads the splash around
    that cell; a spread of several cells with a splash keeps the splash as a picture beside the field (``inset``),
    because how the splashes of several cells add up is not in the configs.

    An attacking enemy is turned around with its facing: y runs towards us and x is mirrored. The configs do not
    say which way an attacker's right is on the board (28 areas are not symmetric in x), and the page says so.
    """
    fixed, back = area["type"] == 1, area["dir"] == 2
    out: Dict[str, Any] = {"reach": [], "near": [], "hits": {}, "landing": None, "inset": False, "clipped": 0, "numbers": None,
                           "fixed": fixed, "back": back}
    if back or area["min"] is None or area["max"] is None:
        return out
    foe = other(side)
    for r in range(3):
        distance = row + r + 1
        if area["min"] <= distance <= area["max"]:
            out["reach"].append(abs_row(foe, r))
        elif distance < area["min"]:
            out["near"].append(abs_row(foe, r))
    out["reach"], out["near"] = sorted(out["reach"]), sorted(out["near"])  # from the opponent's back row to its front
    if not out["reach"] and not fixed:
        return out
    origin_R, origin_col = abs_row(side, row), col
    if not fixed:
        rows = out["reach"]
        nearest = min(rows, key=lambda R: (abs(row_index(R) - 1), 0 if row_index(R) == 0 else 1))
        aimed = landing if landing and landing[0] in rows and 0 <= landing[1] < 5 and grid[row_index(landing[0])][landing[1]] == 1 else None
        origin_R = aimed[0] if aimed else nearest
        origin_col = aimed[1] if aimed else 2
        out["landing"] = [origin_R, origin_col]
    turn = 1 if side == "own" else -1  # rows grow away from an attacker on our side, and the other way for an enemy

    def put(y: int, x: int, pct: Optional[int], weight: Optional[int], target: bool) -> None:
        R, c = origin_R + turn * y, origin_col + turn * x
        if not (0 <= R <= 5 and side_of(R) == foe and 0 <= c < 5 and grid[row_index(R)][c] == 1):
            out["clipped"] += 1
            return
        if (R, c) not in out["hits"] or target:
            out["hits"][(R, c)] = {"pct": 100 if pct is None else pct, "weight": weight, "target": target}

    tiles, splash = area["tiles"], area["splash"]
    if not fixed and len(tiles) <= 1:  # one target cell (or none): the hit lands there and its splash spreads around it
        put(0, 0, 100, None, True)
        for x, y, pct, weight, *_ in tiles:
            if (x, y) != (0, 0):
                put(y, x, pct, weight, False)
        for x, y, pct, *_ in splash:
            if (x, y) != (0, 0):
                put(y, x, pct, None, False)
    else:  # a spread of cells, or a fixed area: drawn where it lies
        for x, y, pct, weight, *_ in tiles:
            put(y, x, pct, weight, not fixed and x == 0 and y == 0)
        out["inset"] = len(splash) > 1
    hits = list(out["hits"].values())
    if any(h["weight"] is not None for h in hits):
        out["numbers"] = "weight"
    elif any(h["pct"] != 100 for h in hits):
        out["numbers"] = "pct"
    elif hits:
        out["numbers"] = "uniform"
    return out


def coverage_cases(area: Dict[str, Any], grid: Sequence[Sequence[int]]) -> List[Tuple[str, int, int, Optional[List[int]]]]:
    """Every placement an attack can be looked at from: each side's thirteen cells, and for an attack that can be
    aimed every usable cell of the opponent's field as its landing cell as well."""
    cases = []
    for side in ("own", "enemy"):
        foe = other(side)
        cells = [(row, col) for row in range(3) for col in range(5) if grid[row][col] == 1]
        for row, col in cells:
            cases.append((side, row, col, None))
            if area["type"] != 1 and area["dir"] != 2:
                for foe_row, foe_col in cells:
                    cases.append((side, row, col, [abs_row(foe, foe_row), foe_col]))
    return cases
