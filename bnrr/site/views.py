"""View builders: turn model entities into plain rows and cells that the templates only lay out.

Keeping this logic out of the templates makes it testable in Python and keeps the HTML thin.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Any, Dict, List, Optional, Set, Tuple

from ..model import Ability, StatusEffect, Unit, Weapon
from .battle import DEFAULT_LAYOUT, area, coverage, grid_rows, row_index
from .labels import ABILITY_FIELDS, WEAPON_FIELDS, Formatter

RANK_STAT_FIELDS = ["hp", "armor_hp", "accuracy", "dodge", "bravery", "critical", "defense", "power", "pv", "ability_slots"]
# Ability fields that are shown even when they are zero; everything else appears only when set.
ALWAYS_SHOWN = {
    "damage_type", "attack", "armor_piercing_percent", "critical_hit_percent", "shots_per_attack", "attacks_per_use",
    "attack_direction", "min_range", "max_range", "ability_cooldown", "ammo_required",
}
MULTIPLIER_FIELDS = {
    "attack_from_unit", "attack_from_weapon", "damage_from_unit", "damage_from_weapon", "crit_from_unit",
    "crit_from_weapon", "damage_distraction", "damage_distraction_bonus",
}
AREA_RADIUS = 5  # config coordinates observed within -5..5 of the target tile
ABILITY_LABEL_KEYS = {field: key for field, key, _ in ABILITY_FIELDS}  # ability field -> label key
WEAPON_STAT_KEYS = dict(WEAPON_FIELDS)  # weapon stat field -> label key
AREA_LABEL_KEYS = {"damage_percent": "battle_show_pct", "weight": "diff_weight"}  # target-area cell field -> label key


def rank_table(ranks: List[dict], f: Formatter, label: str = "R") -> Dict[str, Any]:
    """Stats per rank, plus a kill-rewards column when any rank carries one."""
    headers = [f.l("col_ranks")] + [f.stat_label(s) for s in RANK_STAT_FIELDS] + [f.stat_label("armor_def_style")]
    header_icons = [None] + [f.m.stat_icon(s) for s in RANK_STAT_FIELDS] + [None]
    rows = [[f"{label}{i}"] + [r.get(s, 0) for s in RANK_STAT_FIELDS] + [f.def_style(r.get("armor_def_style"))]
            for i, r in enumerate(ranks, 1)]
    if any(r.get("rewards") for r in ranks):
        headers.append(f.stat_label("rewards"))
        header_icons.append(None)
        for row, r in zip(rows, ranks):
            row.append(", ".join(f.rewards(r.get("rewards") or {})))
    return {"headers": headers, "rows": rows, "header_icons": header_icons}


def mod_grid(ranks: List[dict], field: str, m, f: Formatter) -> Optional[Dict[str, Any]]:
    """Damage modifier table: one column per damage type, one row per rank unless every rank is the same."""
    per_rank = [m.damage_mod_rows(r.get(field) or {}, f.lang) for r in ranks]
    type_ids = sorted({did for rows in per_rank for did, _, _ in rows})
    if not type_ids:
        return None
    same = all(rows == per_rank[0] for rows in per_rank)
    shown = per_rank[:1] if same else per_rank
    labels = [f.l("unit_mods_same_ranks")] if same else [f"R{i}" for i in range(1, len(ranks) + 1)]
    rows = [[label] + [dict((d, v) for d, _, v in rows_value).get(did) for did in type_ids]
            for label, rows_value in zip(labels, shown)]
    return {"headers": [f.l("col_ranks")] + [f.damage_type(did) for did in type_ids], "rows": rows,
            "header_icons": [None] + [m.damage_type_icon(did) for did in type_ids]}


PROMOTION_KEYS = ("level_cutoff", "level_up_cost", "level_up_time", "level_up_rewards", "prereqs_for_level",
                  "min_drop_level")


def promotion_table(unit: Unit, f: Formatter) -> Optional[Dict[str, Any]]:
    """Per-rank rank-up requirements; None when the unit has nothing to rank up."""
    none = f.l("not_applicable")
    rows = []
    for i, r in enumerate(unit.ranks, 1):
        if not any(r.get(k) for k in PROMOTION_KEYS):
            continue
        prereqs = "; ".join(f.prereq(p) for p in r.get("prereqs_for_level") or [])
        rows.append([
            f"R{i}", r.get("level_cutoff") or none, ", ".join(f.rewards(r.get("level_up_cost") or {})) or none,
            f.seconds(r["level_up_time"]) if r.get("level_up_time") else none,
            ", ".join(f.rewards(r.get("level_up_rewards") or {})) or none, prereqs or none,
            r.get("min_drop_level") or none,
        ])
    if not rows:
        return None
    headers = [f.l("col_ranks"), f.stat_label("level_cutoff"), f.stat_label("level_up_cost"), f.stat_label("level_up_time"),
               f.stat_label("level_up_rewards"), f.stat_label("prereqs_for_level"), f.stat_label("min_drop_level")]
    return {"headers": headers, "rows": rows}


def weapon_view(weapon: Weapon, f: Formatter) -> Dict[str, Any]:
    from .labels import WEAPON_FIELDS

    stats = [(f.l(label_key), f.ability_value("pct" if key == "base_crit_percent" else "int", weapon.stats.get(key)))
             for key, label_key in WEAPON_FIELDS if key in weapon.stats]
    name = f.t(weapon.name_key) if weapon.name_key else f.weapon_type(weapon.type_id)
    return {"slot": weapon.slot, "type": f.weapon_type(weapon.type_id), "name": name, "stats": stats,
            "abilities": weapon.ability_ids, "pvp_abilities": weapon.pvp_ability_ids,
            "pvp_stats": [(f.l(label_key), weapon.pvp_stats.get(key)) for key, label_key in WEAPON_FIELDS
                          if key in weapon.pvp_stats]}


def _clamp(value: Any) -> int:
    return max(-AREA_RADIUS, min(AREA_RADIUS, int(value)))


# The battlefield: three rows of five cells on each side (battle_config.layouts[*].base_grids), drawn from
# above with the enemy at the top and the attacker in the middle of its own front row. What an attack covers
# comes from battle.coverage, which the page's script restates; absolute rows 0..5 run from the enemy's back row
# to ours. A tile shape keeps the config's (x, y): y counts rows from the attacker's own row, negative towards
# the enemy; x counts columns from the middle.
HALF_WIDTH = 2
FIELD_ROWS = (("enemy", "back"), ("enemy", "mid"), ("enemy", "front"), ("own", "front"), ("own", "mid"), ("own", "back"))


def _tiles(entries: List[dict]) -> Dict[Tuple[int, int], Dict[str, Any]]:
    """{(x, y): {"pct", "order", "weight", "target"}} of the entries that carry a position, relative to the area's origin."""
    cells: Dict[Tuple[int, int], Dict[str, Any]] = {}
    for e in entries:
        if "pos" in e:
            cells[(_clamp(e["pos"].get("x", 0)), _clamp(e["pos"].get("y", 0)))] = {
                "pct": e.get("damage_percent"), "order": e.get("order"), "weight": e.get("weight"), "target": False}
    return cells


def _numbers(cells: Dict[Tuple[int, int], Dict[str, Any]]) -> Optional[str]:
    """What the number in a cell means: "weight" for random drops, "pct" when the cells do not all take the full
    damage; None when every cell is a plain 100%, which the picture leaves unmarked."""
    if any(c["weight"] is not None for c in cells.values()):
        return "weight"
    pcts = [c["pct"] for c in cells.values()]
    return "pct" if any(p is not None and p != 100 for p in pcts) else None


def _cell(tile: Optional[Dict[str, Any]], on: bool, is_origin: bool, numbers: Optional[str]) -> Optional[Dict[str, Any]]:
    """One cell of a bare shape: None for an empty spot, "target" for the landing cell, "hit" for any other."""
    if tile is None:
        return {"kind": "plain", "value": None} if on else None
    value = str(tile["weight"]) if numbers == "weight" else f"{tile['pct']}%" if numbers == "pct" else None
    return {"kind": "target" if is_origin else "hit", "value": value}


def _picture(cells, x0, x1, y_min, y_max, on, origin, numbers) -> List[List[Optional[Dict[str, Any]]]]:
    """Rows of cells from the far side (top, the smallest y) to the attacker's side (bottom, the largest y)."""
    return [[_cell(cells.get((x, y)), on(x, y), (x, y) == origin, numbers) for x in range(x0, x1 + 1)]
            for y in range(y_min, y_max + 1)]


def _shape(cells: Dict[Tuple[int, int], Dict[str, Any]], numbers: Optional[str], origin=(0, 0)) -> Dict[str, Any]:
    """A bare tile shape with no battlefield behind it: what is not a cell of it stays empty."""
    xs, ys = [x for x, _ in cells] + [origin[0]], [y for _, y in cells] + [origin[1]]
    x0, x1, y_min, y_max = min(xs), max(xs), min(ys), max(ys)
    rows = [{"label": None, "cells": row} for row in _picture(cells, x0, x1, y_min, y_max, lambda x, y: (x, y) in cells, origin, numbers)]
    return {"framed": False, "fixed": False, "rows": rows, "x0": x0, "x1": x1}


def splash_board(stats: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The cells around the one that is hit: it in red, its neighbours in amber with their share of the damage."""
    cells = _tiles(stats.get("damage_area") or [])
    return _shape(cells, "pct") if len(cells) > 1 else None


def battlefield(stats: Dict[str, Any], m, f: Formatter) -> Optional[Dict[str, Any]]:
    """One picture of an attack, the way a player reads it off the screen.

    The unit stands in the middle of its own front row; the enemy cells it can reach from there are outlined
    and the ones inside its minimum range are marked; the cells a hit damages are amber with their share of the
    damage, the landing cell red. A fixed area lies where it lies relative to the attacker. A target-centred
    area is drawn landing on the reachable enemy row nearest the enemy's middle row; the splash of a single-cell
    area is drawn around that cell, while a multi-cell area with a splash keeps the splash as a small picture
    beside the field. A random drop shows its weights in the candidate cells. Cells outside the enemy's field
    are left out and counted. A back-facing attack has no row geometry and gets its bare shape.

    What is covered comes from ``battle.coverage``; this only lays it out for the attacker's default cell.
    """
    cells = _tiles((stats.get("target_area") or {}).get("data") or [])
    geometry = area(stats)
    cov = coverage(geometry, "own", 0, HALF_WIDTH, None, grid_rows(m))
    if cov["back"] or geometry["min"] is None:  # no rows to anchor to: the bare shape, if there is one
        if not cells:
            return None
        key = [("hit", f.l("key_hit"))] + ([("target", f.l("key_target"))] if (0, 0) in cells else [])
        return {"shape": _shape(cells, _numbers(cells)), "key": key, "rows": None, "splash": None}
    grid = grid_rows(m)  # per side: three rows of five flags, row 0 the front row (the back row has three cells)
    rows = []
    for R, (side, name) in enumerate(FIELD_ROWS):
        row_cells = []
        for col in range(5):
            if not grid[row_index(R)][col]:  # a corner the game never uses
                row_cells.append(None)
                continue
            cell = {"range": R in cov["reach"], "near": R in cov["near"], "hit": False, "target": False, "unit": False, "value": None}
            hit = cov["hits"].get((R, col))
            if hit:  # a damaged cell shows the damage, not the reach it sits in
                cell.update(hit=True, target=hit["target"], range=False, near=False,
                            value=hit["weight"] if cov["numbers"] == "weight" else f"{hit['pct']}%" if cov["numbers"] == "pct" else None)
            elif side == "own" and (R, col) == (3, HALF_WIDTH):
                cell["unit"] = True
            row_cells.append(cell)
        rows.append({"side": side, "label": f.l(f"field_{side}_row", row=f.l(f"row_{name}")), "cells": row_cells})
    drawn = [cell for row in rows for cell in row["cells"] if cell]
    key = []
    if any(cell["range"] for cell in drawn):  # a reach outline is named only when one is left to see
        key.append(("range", f.l("key_range")))
    if any(cell["near"] for cell in drawn):
        key.append(("near", f.l("key_near")))
    if cov["numbers"] == "weight":
        key.append(("weight", f.l("key_weight")))
    elif cov["numbers"] == "uniform":
        key.append(("uniform", f.l("key_uniform", pct="100%")))
    if any(hit["target"] for hit in cov["hits"].values()):
        key.append(("target", f.l("key_target")))
    if cov["clipped"]:
        key.append(("clipped", f.l("key_clipped", n=cov["clipped"])))
    if cov["landing"] is None and not cov["fixed"]:
        key.append(("unreachable", f.l("key_unreachable", min=stats.get("min_range"))))
    # numbers: what the value in a cell means — a weight, a share below 100%, or nothing (every cell takes 100%)
    return {"rows": rows, "key": key, "splash": splash_board(stats) if cov["inset"] else None,
            "numbers": None if cov["numbers"] in (None, "uniform") else cov["numbers"], "shape": None}


def tile_rows(stats: Dict[str, Any], f: Formatter) -> List[Tuple[str, str, str, str]]:
    """Every positioned tile of the target area with its raw config numbers, for the folded-away data table,
    listed the way the picture reads: far rows first, left to right."""
    dash = f.l("not_applicable")
    rows = []
    for (x, y), tile in sorted(_tiles((stats.get("target_area") or {}).get("data") or []).items(), key=lambda kv: (kv[0][1], kv[0][0])):
        rows.append((f"({x}, {y})", dash if tile["pct"] is None else str(tile["pct"]),
                     dash if tile["weight"] is None else str(tile["weight"]), dash if tile["order"] is None else str(tile["order"])))
    return rows


def area_fields(stats: Dict[str, Any]) -> List[Tuple[str, Any]]:
    """The area's own config fields, shown by their config names: what kind of area it is and how it behaves."""
    area = stats.get("target_area") or {}
    return [(key, area[key]) for key in ("target_type", "random", "aoe_order_delay") if area.get(key) is not None]


# Ability numbers that get a tile of their own on the attack card; the rest stay in the parameter list.
TILE_KEYS = frozenset({"damage_type", "attack", "armor_piercing_percent", "critical_hit_percent", "shots_per_attack",
                       "attacks_per_use", "attack_direction", "min_range", "max_range", "line_of_fire", "charge_time",
                       "ability_cooldown", "ammo_required"})


def ability_tags(stats: Dict[str, Any], m, f: Formatter) -> List[Tuple[str, str]]:
    """(key, label) of what an attack covers, in reading order; single-target attacks get no tag."""
    pattern = m.attack_pattern(stats)
    tags = []
    for key in ("back", "fixed", "multi", "random", "splash"):
        if pattern[key]:
            tags.append((key, f.l(f"pattern_{key}")))
    return tags


def attack_tiles(stats: Dict[str, Any], m, f: Formatter) -> List[Dict[str, Any]]:
    """The numbers a player reads first, in the order the wikis list an attack: range, how it fires, how well it
    hits, what gets through armour, how many hits, then the costs in turns and ammo. Each is
    {"label", "value", "note"}; zero-valued optional ones are left out."""
    pattern = m.attack_pattern(stats)
    shots, attacks = int(stats.get("shots_per_attack") or 0), int(stats.get("attacks_per_use") or 0)
    turns = f.l("abil_turns")
    tiles = [{"label": f.l("col_range"), "value": f"{stats.get('min_range')}–{stats.get('max_range')}"}]
    lof = m.line_of_fire_key(stats.get("line_of_fire"))
    if lof or "line_of_fire" in stats:
        tiles.append({"label": f.t("lineoffire"), "value": f.t(lof) if lof else str(stats.get("line_of_fire"))})
    tiles.append({"label": f.l("col_attack"), "value": f.ability_value("int", stats.get("attack"))})
    if stats.get("critical_hit_percent") is not None:
        tiles.append({"label": f.l("abil_crit"), "value": f.pct(stats["critical_hit_percent"])})
    piercing = stats.get("armor_piercing_percent")
    tiles.append({"label": f.l("abil_ap"), "value": f.ability_value("frac_pct", piercing) if piercing is not None else "—"})
    tiles.append({"label": f.l("abil_hits"), "value": f"×{pattern['hits']}",
                  "note": f.l("abil_hits_detail").replace("{shots}", str(shots)).replace("{attacks}", str(attacks))})
    if stats.get("ability_cooldown") is not None:
        tiles.append({"label": f.l("col_cooldown"), "value": turns.replace("{n}", str(stats.get("ability_cooldown")))})
    if stats.get("charge_time"):
        tiles.append({"label": f.t("chargetime"), "value": turns.replace("{n}", str(stats.get("charge_time")))})
    if stats.get("ammo_required"):
        tiles.append({"label": f.t("ammorequired"), "value": str(stats.get("ammo_required"))})
    return tiles


def ability_view(ability: Ability, m, f: Formatter) -> Dict[str, Any]:
    stats = ability.stats
    fields = [(f.l(label_key), f.ability_value(kind, stats[key])) for key, label_key, kind in ABILITY_FIELDS
              if key in stats and key not in TILE_KEYS and (key in ALWAYS_SHOWN or stats[key])]
    statuses = [(int(sid), f.status(int(sid)), f.pct(chance)) for sid, chance in (stats.get("status_effects") or {}).items()
                if int(sid) in m.status_effects]
    crit = [(int(tag), f.tag(int(tag)), f.pct(bonus)) for tag, bonus in (stats.get("critical_bonuses") or {}).items()]
    targets = [(int(tag), f.tag(int(tag))) for tag in stats.get("targets") or []]
    raw = [(key, stats[key]) for key in sorted(stats) if key in MULTIPLIER_FIELDS and stats[key]]
    unlocks = sorted((uid, req) for uid, req in ability.unlocks.items() if uid in m.units)
    tiles_raw = tile_rows(stats, f)
    return {
        "tiles": attack_tiles(stats, m, f), "tags": ability_tags(stats, m, f), "range": m.range_matrix(stats),
        "fields": fields, "statuses": statuses, "field": battlefield(stats, m, f),
        "crit": crit, "targets": targets, "raw": raw, "area_fields": area_fields(stats), "tiles_raw": tiles_raw,
        "unlocks": unlocks, "users": sorted(set(ability.user_unit_ids)),
    }


def status_view(status: StatusEffect, m, f: Formatter) -> Dict[str, Any]:
    cfg = status.config
    family = m.families.get(cfg.get("family")) or {}
    skip = {"family", "status_effect_type", "duration"}
    params = []
    for key in sorted(cfg):
        if key in skip or key.startswith("stun_"):
            continue
        if key == "dot_damage_type":
            params.append((f.l("status_dot_damage_type"), f.damage_type(cfg[key])))
        elif isinstance(cfg[key], bool):
            params.append((key, f.l("yes") if cfg[key] else f.l("no")))
        else:
            params.append((key, cfg[key]))
    effects = []
    if cfg.get("status_effect_type") == 2:  # Stun-type statuses carry their behaviour as stun_* flags
        if cfg.get("stun_block_action"):
            effects.append(f.l("status_block_action"))
        if cfg.get("stun_block_movement"):
            effects.append(f.l("status_block_move"))
        if cfg.get("stun_damage_break"):
            effects.append(f.l("status_damage_break"))
    mods = []
    hp_mods = m.damage_mod_rows(cfg.get("stun_damage_mods") or {}, f.lang)
    armor_mods = m.damage_mod_rows(cfg.get("stun_armor_damage_mods") or {}, f.lang)
    for did, _, value in hp_mods:
        armor_value = next((v for d, _, v in armor_mods if d == did), None)
        mods.append((f.damage_type(did), f"{value:g}", None if armor_value is None else f"{armor_value:g}",
                     m.damage_type_icon(did)))
    return {
        "name": f.status(status.id), "icon": m.status_icon(status.id),
        "family_name": f.t(family.get("display_name")) if family else None,
        "color": family.get("color_hex"), "type": f.status_type(cfg.get("status_effect_type")),
        "duration": cfg.get("duration"), "params": params, "effects": effects, "mods": mods,
        "appliers": sorted(status.applier_ids), "immunes": sorted(status.immune_unit_ids),
    }


def is_test_data(name_key: str) -> bool:
    """The game's own naming marks its internal test encounters (test_enc_*, 000_demo_*)."""
    return name_key.startswith(("test_enc_", "000_demo"))


def encounter_groups(m, f: Formatter) -> List[Dict[str, Any]]:
    """One summary row per encounter name (a group of army variants).

    Order: named encounters first, then those the game ships without a display name, test data last.
    """
    rows = []
    for name_key, army_ids in m.encounter_groups.items():
        armies = [m.encounters[i] for i in army_ids]
        levels = [a["level"] for a in armies if a.get("level") is not None]
        placements = Counter(m.placement_kind(a) for a in armies)
        icons = Counter(a["icon"] for a in armies if a.get("icon"))
        wave_counts = [army_wave_count(a) for a in armies]
        rows.append({
            "name_key": name_key, "name": f.t(name_key), "count": len(army_ids), "test": is_test_data(name_key),
            "named": name_key in m.strings.get(f.lang, {}),
            "icon": icons.most_common(1)[0][0] if icons else None,  # variants mostly share one icon
            "level_min": min(levels) if levels else None, "level_max": max(levels) if levels else None,
            "placements": dict(placements),
            "waves": (min(wave_counts), max(wave_counts)),
            "tables": len({tid for i in army_ids for tid, _ in m.army_tables(i)}),
            "missions": len({mid for i in army_ids for mid, _, _ in m.mission_references(i)}),
        })
    # Several groups can share one display name; those get their key shown as a tell-apart.
    name_counts = Counter(r["name"] for r in rows)
    for r in rows:
        r["ambiguous"] = name_counts[r["name"]] > 1
    return sorted(rows, key=lambda r: (r["test"], not r["named"], r["name"], r["name_key"]))


def army_units(m, army: dict, f: Formatter, key: str = "units") -> List[Tuple[int, str, int, Optional[str]]]:
    """(unit id, name, count, icon sprite name) of an army's unit list, aggregated and sorted by name."""
    counts = Counter(int(e["unit_id"]) for e in army.get(key) or [])
    return sorted(((uid, f.unit(uid), n, m.units[uid].icon if uid in m.units else None)
                   for uid, n in counts.items()), key=lambda item: (item[1], item[0]))


def sandbox_link(army_id: int, army: dict, wave: Optional[int] = None) -> Optional[str]:
    """A link that opens the lineup sandbox with this army's placed units as its preset, one wave at a time
    (wave 0 is the group the game lists without a wave number). None where that wave has nothing to show, i.e. no
    unit of it has a cell (ten encounters number waves whose units all stand without a cell). The player units
    are placed whichever wave is chosen, so an army whose enemy units all lack cells still links (the players
    are then all the sandbox shows)."""
    placed = [u for u in army.get("units") or [] if u.get("grid_id") is not None]
    players = any(u.get("grid_id") is not None for u in army.get("player_units") or [])
    if not players and (wave or 0) not in {(u.get("wave_number") or 0) for u in placed}:
        return None
    return f"/battle/#l={army.get('layout_id') or DEFAULT_LAYOUT}&e={army_id}&w={wave or 0}"


def army_waves(m, army: dict, f: Formatter, key: str = "units") -> List[Dict[str, Any]]:
    """An army's unit list split into the waves the game fields them in.

    Each entry is {"wave": number or None, "units": [(unit id, name, count, icon sprite name)]}. Entries without a
    wave number all go into a single unnamed wave and come first, here as in the sandbox: the data does not say
    whether those units turn up before or together with the numbered waves, and the page says so. Single-wave
    encounters stay flat.
    """
    buckets: Dict[Optional[int], List[dict]] = {}
    for entry in army.get(key) or []:
        wave = entry.get("wave_number")
        buckets.setdefault(wave if isinstance(wave, int) else None, []).append(entry)
    waves = []
    for wave in sorted(buckets, key=lambda w: (w is not None, w or 0)):
        units = Counter(int(e["unit_id"]) for e in buckets[wave])
        rows = sorted(((uid, f.unit(uid), n, m.units[uid].icon if uid in m.units else None)
                       for uid, n in units.items()), key=lambda item: (item[1], item[0]))
        waves.append({"wave": wave, "units": rows})
    return waves


def army_wave_count(army: dict) -> int:
    """How many waves an encounter fields; 1 when the game gives its units no wave numbers."""
    numbers = [e.get("wave_number") for e in army.get("units") or [] if isinstance(e.get("wave_number"), int)]
    return max(numbers) if numbers else 1


def variant_label(unit: Unit, group: List[Unit], f: Formatter) -> str:
    """The variant's side, numbered when several variants share it ("敌对 2": the second weakest enemy version)."""
    same_side = [u for u in group if u.side == unit.side]
    label = f.side(unit.side)
    return f"{label} {same_side.index(unit) + 1}" if len(same_side) > 1 else label


def unit_group_rows(m, group: List[Unit], f: Formatter) -> List[Dict[str, Any]]:
    """One comparison row per variant of a shared name, in the model's order (player version first)."""
    rows = []
    for unit in group:
        first = unit.ranks[0] if unit.ranks else {}
        levels = m.unit_level_range(unit.id)
        rows.append({
            "id": unit.id, "label": variant_label(unit, group, f), "side": unit.side, "icon": unit.icon,
            "class_id": unit.class_id, "ranks": unit.max_rank, "hp": first.get("hp", 0), "armor": first.get("armor_hp", 0),
            "accuracy": first.get("accuracy", 0), "dodge": first.get("dodge", 0), "defense": first.get("defense", 0),
            "level_range": interval_text({"min": levels[0], "max": levels[1]}) if levels else "—",
            "armies": len(unit.army_ids),
        })
    return rows


def unit_group_list(m, f: Formatter) -> List[Dict[str, Any]]:
    """Rows of the units index: one per display name, with its trainable version (if any) as the example."""
    rows = []
    for name_key, group in m.unit_groups.items():
        primary = group[0]
        sides = Counter(u.side for u in group)
        rows.append({
            "name_key": name_key, "name": f.t(name_key), "primary": primary, "count": len(group),
            "side_labels": [(f.side(side), n) for side, n in sorted(sides.items(), key=lambda kv: m.side_rank(kv[0]))],
            "sides": sorted(sides),  # the side numbers, the tokens the side filter matches
            "ids": [u.id for u in group],
            "status_families": status_families(m, unit_statuses(m, primary)),
            "immunity_families": status_families(m, primary.immunities),
        })
    return sorted(rows, key=lambda r: r["primary"].id)


def status_families(m, status_ids) -> List[int]:
    """The status families behind a list of status ids, in id order. The game names its status effects by family
    (every "fire" status, however long it burns, is family 5), so the unit list filters by family, not by variant."""
    families = set()
    for sid in status_ids:
        if int(sid) in m.status_effects:
            family = m.status_effects[int(sid)].config.get("family")
            if family in m.families:
                families.add(family)
    return sorted(families)


def family_options(m, f: Formatter, rows: List[Dict[str, Any]], key: str) -> List[Tuple[int, str]]:
    """(family id, name) of every family that occurs in the rows' `key` list, for a filter's select: an option that
    no row can match is not offered. Two used families with one name (the game has two "poison" families) are told
    apart by their number."""
    used = Counter(fid for row in rows for fid in row[key])
    names = Counter(f.t(m.families[fid].get("display_name")) for fid in used)
    options = []
    for fid in sorted(used):
        name = f.t(m.families[fid].get("display_name"))
        options.append((fid, name if names[name] == 1 else f"{name} #{fid}"))
    return options


def mission_objectives(m, mission, f: Formatter) -> List[Dict[str, Any]]:
    rows = []
    for objective in mission.objectives:
        components = objective.get("objective_components") or []
        text_key = next((c.get("objective_text") for c in components if c.get("_t") == "objective_identity_config"), None)
        prereq = next((c["prereq"] for c in components if c.get("_t") == "objective_completion_config" and "prereq" in c), None)
        army_ids = []
        if prereq:
            army_ids = [int(x) for x in prereq.get("encounter_ids") or []]
            if prereq.get("encounter_id") is not None:
                army_ids.append(int(prereq["encounter_id"]))
        rows.append({"text": f.t(text_key) if text_key else None, "requirement": f.prereq(prereq) if prereq else None,
                     "requirement_html": f.prereq_html(prereq) if prereq else None,
                     "army_ids": army_ids, "raw": prereq})
    return rows


def interval_text(interval: Any) -> str:
    """"min–max" for an interval config; some tables carry a single number or only one bound."""
    if isinstance(interval, dict):
        low, high = interval.get("min"), interval.get("max")
        if low is None and high is None:
            return "—"
        if low is None or high is None or low == high:
            return f"{(low if low is not None else high):g}"
        return f"{low:g}–{high:g}"
    return f"{interval:g}" if isinstance(interval, (int, float)) else "—"


def settings_rows(m, f: Formatter) -> List[Tuple[str, Any, str]]:
    """(path, raw value, human-readable time or empty) for battle_config.settings without the tag metadata."""
    rows: List[Tuple[str, Any, str]] = []

    def walk(prefix: str, value: Any) -> None:
        if isinstance(value, dict):
            for key in sorted(value, key=str):
                walk(f"{prefix}.{key}" if prefix else str(key), value[key])
        else:
            human = f.seconds(value) if isinstance(value, (int, float)) and prefix.endswith(("_seconds", "_secs")) else ""
            rows.append((prefix, value, human))

    walk("", {k: v for k, v in m.settings.items() if k != "unit_tag_metadata"})
    return rows


# Field names the diff page translates: player-level configs and the cells of an ability's target area.
LEVEL_LABEL_KEYS = {"next_level_xp": "level_xp", "population_limit": "level_population", "encounter_limits": "level_encounters",
                    "attack_zones_count": "level_attack_zones", "awards": "level_awards"}


def diff_field_label(kind: str, field: str, f: Formatter, entity: Any = None) -> str:
    """Readable label for a flattened diff path such as ``rank3.hp`` or ``weapons.2.stats.base_damage_max``.

    Every segment the site has a name for is named (the rank, a stat, a resource, a damage type, a weapon slot);
    a segment it has no name for stays as written. The page keeps the path itself next to the label. `entity` is
    the unit an ability's or a unit's path belongs to, for the name of a weapon slot.
    """
    m = f.m
    path = field.split(".")
    prefix = ""
    match = re.match(r"(pvp_)?rank(\d+)$", path[0])
    if match:
        prefix = ("PvP R" if match.group(1) else "R") + match.group(2) + " · "
        path = path[1:]
    if path and path[0] in ("stats", "config", "base"):
        path = path[1:]
    names: List[str] = []
    i = 0
    while i < len(path):
        seg = path[i]
        nxt = path[i + 1] if i + 1 < len(path) else None
        if seg in ("damage_mods", "armor_damage_mods"):
            names.append(f.l("diff_damage_mods" if seg == "damage_mods" else "diff_armor_damage_mods"))
            damage_id = next((v for name, v in m.damage_types.items() if name.lower() == (nxt or "").lower()), None)
            if damage_id is not None:
                names.append(f.damage_type(damage_id))
                i += 1
        elif seg == "level_up_cost" and nxt:
            names += [f.l("stat_level_up_cost"), f.resource(nxt)]
            i += 1
        elif seg == "healing" and nxt == "heal_cost" and i + 2 < len(path):
            names += [f.l("unit_heal_cost"), f.resource(path[i + 2])]
            i += 2
        elif seg == "weapons" and nxt and nxt.isdigit() and path[i + 2:i + 3] == ["stats"] and i + 3 < len(path):
            slot = int(nxt)  # the path names a weapon by its slot, not by its place in the unit's list
            weapon = next((w for w in entity.weapons if w.slot == slot), None) if entity is not None else None
            names.append(f.weapon_type(weapon.type_id) if weapon else f.l("diff_weapon_n", n=slot))
            names.append(f.l(WEAPON_STAT_KEYS[path[i + 3]]) if path[i + 3] in WEAPON_STAT_KEYS else path[i + 3])
            i += 3
        elif seg == "target_area" and nxt and nxt.startswith("data[") and nxt.endswith("]") and i + 2 < len(path):
            names += [f.l("ability_target_area"), f.l("diff_cell_n", n=int(nxt[5:-1]) + 1)]
            field = path[i + 2]
            names.append(f.l(AREA_LABEL_KEYS.get(field) or ABILITY_LABEL_KEYS.get(field)) if field in AREA_LABEL_KEYS or field in ABILITY_LABEL_KEYS else field)
            i += 2
        else:
            label = f.stat_label(seg)
            if label != f"stat_{seg}":
                names.append(label)
            elif seg in ABILITY_LABEL_KEYS:
                names.append(f.l(ABILITY_LABEL_KEYS[seg]))
            elif seg in LEVEL_LABEL_KEYS:
                names.append(f.l(LEVEL_LABEL_KEYS[seg]))
            else:
                names.append(seg)
        i += 1
    return prefix + " · ".join(names)


def diff_value(value: Any, f: Formatter) -> str:
    if value is None:
        return f.l("not_applicable")
    if isinstance(value, bool):
        return f.l("yes") if value else f.l("no")
    return f"{value:g}" if isinstance(value, float) else str(value)


def boss_strike_rows(strike, m, f: Formatter) -> List[Dict[str, Any]]:
    """One row per tier: its point requirement, rewards and the raw progress-point cost."""
    rows = []
    for number, tier in enumerate(strike.tiers, 1):
        cost = tier.get("tier_progress_cost") or {}
        rewards = tier.get("rewards") or {}
        rows.append({
            "n": number, "points": tier.get("required_completion_points"), "reward_image": tier.get("reward_image"),
            "resources": dict(rewards.get("resources") or {}), "units": {int(k): v for k, v in (rewards.get("units") or {}).items()},
            "awarded": cost.get("awarded_points"), "cost": dict(cost.get("cost") or {}),
        })
    return rows


def building_list(m, f: Formatter) -> List[Dict[str, Any]]:
    """Rows of the buildings index, grouped by build menu in the game's own order."""
    rows = []
    for menu_id, menu in sorted(m.build_menus.items()):
        for ident in menu["options"]:
            building = m.buildings.get(ident)
            if building is None:  # listed in the menu but the game ships no composition for it (validate() warns)
                continue
            rows.append({"id": ident, "name": f.building(ident), "icon": building.menu.get("icon"), "menu_id": menu_id,
                         "cost": dict(building.menu.get("cost") or {}), "size": building.size,
                         "jobs": len([j for j in building.job_ids if j in m.jobs]),
                         "units": len([u for u in building.unit_ids if u in m.units])})
    return rows


def building_facts(building, m, f: Formatter) -> List[Tuple[str, Any, str]]:
    """(label, value, config field) pairs for a building page; values are strings or reward dicts the template
    renders, and the field is the raw name the value came from, kept as the label's tooltip."""
    facts: List[Tuple[str, Any, str]] = [(f.l("building_cost"), dict(building.menu.get("cost") or {}), "cost")]
    if building.size:
        facts.append((f.l("building_size"), f"{building.size[0]} × {building.size[1]}", "placeable_config.width/height"))
    construction = building.components.get("construction_config") or {}
    if "build_time" in construction:
        facts.append((f.l("building_build_time"), f.seconds(construction["build_time"]), "construction_config.build_time"))
    sellable = building.components.get("sellable_config") or {}
    if sellable.get("amount"):
        facts.append((f.l("building_sell"), dict(sellable["amount"]), "sellable_config.amount"))
    workers = building.components.get("require_workers_config") or {}
    if "workers" in workers:
        facts.append((f.l("building_workers"), workers["workers"], "require_workers_config.workers"))
    taxes = building.components.get("taxes_config") or {}
    if taxes:
        facts.append((f.l("building_tax_interval"), taxes.get("payment_interval"), "taxes_config.payment_interval"))
        facts.append((f.l("building_tax_rewards"), dict(taxes.get("rewards") or {}), "taxes_config.rewards"))
    return facts


def building_upgrade_rows(building, m, f: Formatter) -> Optional[Dict[str, Any]]:
    """Upgrade levels as a table. The per-level fields vary by building kind: each column is named by the game's
    own label for it when there is one, and carries the config key as its tooltip."""
    levels = building.upgrade_levels
    if not levels:
        return None
    value_keys = [key for key in ("output", "input", "time", "xp_output", "maximum_healing_queue_size", "population_limit_increase")
                  if any(key in level for level in levels)]
    upgrade = building.components.get("building_upgrade_config") or {}
    labels = {key: f.t(upgrade.get(f"{key}_label")) if upgrade.get(f"{key}_label") else key for key in value_keys}
    headers = [f.l("col_level")] + [labels[key] for key in value_keys] + [f.l("building_upgrade_cost"), f.l("building_upgrade_time")]
    raw_headers = [None] + list(value_keys) + ["upgrade_cost", "upgrade_time"]
    rows = [[f"L{i}"] + [level.get(key) for key in value_keys]
            + [dict(level.get("upgrade_cost") or {}) or None, f.seconds(level["upgrade_time"]) if "upgrade_time" in level else None]
            for i, level in enumerate(levels, 1)]
    return {"headers": headers, "raw_headers": raw_headers, "rows": rows}


def job_rows(building, m, f: Formatter) -> List[List[Any]]:
    rows = []
    for ident in building.job_ids:
        job = m.jobs.get(ident)
        if job is None:
            continue
        prereqs = "; ".join(f.prereq(p) for p in job.prereqs)
        rows.append([ident, job.icon, f.job(ident), dict(job.cost), f.seconds(job.build_time) if job.build_time is not None else "—",
                     dict(job.rewards), job.building_level or "—", prereqs or "—"])
    return rows


def boss_strike_list(m, f: Formatter) -> List[Tuple[int, Any, List[Dict[str, Any]]]]:
    """(id, strike, tier rows) of every configured event, newest id first."""
    return [(strike.id, strike, boss_strike_rows(strike, m, f)) for strike in sorted(m.boss_strikes.values(), key=lambda s: -s.id)]


def promotion_rows(m, f: Formatter) -> Tuple[List[Dict[str, Any]], List[Tuple[int, str]]]:
    """Every rank-up in the game, one row per (unit, promotion), and the selectable target ranks as (rank, "R<rank>"):
    the rank is the token a row carries in data-to (until 0.6.0 the two were swapped and the select filtered nothing).

    The per-unit table already shows this on each unit page; this one puts all units side by side so
    "what does the next promotion cost" can be read across units.
    """
    rows: List[Dict[str, Any]] = []
    targets: Set[int] = set()
    for unit in sorted(m.units.values(), key=lambda u: u.id):
        for number, rank in enumerate(unit.ranks, 1):
            if not any(rank.get(k) for k in PROMOTION_KEYS):
                continue
            targets.add(number + 1)
            rows.append({
                "uid": unit.id, "name": f.unit(unit.id), "icon": unit.icon, "from": number, "to": number + 1,
                "sp": rank.get("level_cutoff"), "cost": dict(rank.get("level_up_cost") or {}),
                "time": f.seconds(rank["level_up_time"]) if rank.get("level_up_time") else None,
                "rewards": dict(rank.get("level_up_rewards") or {}),
                "prereqs": "; ".join(f.prereq(p) for p in rank.get("prereqs_for_level") or []) or None,
                "min_drop": rank.get("min_drop_level"),
            })
    return rows, [(number, f"R{number}") for number in sorted(targets)]


def unit_statuses(m, unit: Unit) -> List[int]:
    """Status effects any of the unit's abilities can apply, in id order."""
    ids: Set[int] = set()
    for weapon in unit.weapons:
        for ability_id in weapon.ability_ids + weapon.pvp_ability_ids:
            ability = m.abilities.get(ability_id)
            if ability:
                ids.update(int(sid) for sid in (ability.stats.get("status_effects") or {}) if int(sid) in m.status_effects)
    return sorted(ids)
