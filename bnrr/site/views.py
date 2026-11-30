"""View builders: turn model entities into plain rows and cells that the templates only lay out.

Keeping this logic out of the templates makes it testable in Python and keeps the HTML thin.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

from ..model import Ability, StatusEffect, Unit, Weapon
from .labels import ABILITY_FIELDS, Formatter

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


def area_grid(entries: List[dict]) -> Optional[Dict[str, Any]]:
    """Grid of positions relative to the target; entries without a position are ignored here."""
    positioned = [e for e in entries if "pos" in e]
    if not positioned:
        return None
    xs = [max(-AREA_RADIUS, min(AREA_RADIUS, e["pos"].get("x", 0))) for e in positioned]
    ys = [max(-AREA_RADIUS, min(AREA_RADIUS, e["pos"].get("y", 0))) for e in positioned]
    cells = {}
    for e in positioned:
        x, y = e["pos"].get("x", 0), e["pos"].get("y", 0)
        # (main text, secondary text): damage percent or random weight first, hit order as a footnote
        parts = []
        if "damage_percent" in e:
            parts.append(f"{e['damage_percent']}%")
        if "weight" in e:
            parts.append(f"w{e['weight']}")
        cells[(x, y)] = (" ".join(parts), f"#{e['order']}" if "order" in e else "")
    rows = [[cells.get((x, y)) for x in range(min(xs), max(xs) + 1)] for y in range(max(ys), min(ys) - 1, -1)]
    return {"rows": rows, "x0": min(xs), "y_top": max(ys)}


def ability_view(ability: Ability, m, f: Formatter) -> Dict[str, Any]:
    stats = ability.stats
    fields = [(f.l(label_key), f.ability_value(kind, stats[key])) for key, label_key, kind in ABILITY_FIELDS
              if key in stats and (key in ALWAYS_SHOWN or stats[key])]
    statuses = [(int(sid), f.status(int(sid)), f.pct(chance)) for sid, chance in (stats.get("status_effects") or {}).items()
                if int(sid) in m.status_effects]
    area = stats.get("target_area") or {}
    grid = area_grid(area.get("data") or [])
    splash = area_grid(stats.get("damage_area") or [])
    crit = [(int(tag), f.tag(int(tag)), f.pct(bonus)) for tag, bonus in (stats.get("critical_bonuses") or {}).items()]
    targets = [(int(tag), f.tag(int(tag))) for tag in stats.get("targets") or []]
    raw = [(key, stats[key]) for key in sorted(stats) if key in MULTIPLIER_FIELDS and stats[key]]
    unlocks = sorted((uid, req) for uid, req in ability.unlocks.items() if uid in m.units)
    return {
        "fields": fields, "statuses": statuses, "grid": grid, "splash": splash, "crit": crit, "targets": targets,
        "raw": raw, "area_random": bool(area.get("random")), "area_delay": area.get("aoe_order_delay"),
        "area_target_type": area.get("target_type"), "unlocks": unlocks,
        "users": sorted(set(ability.user_unit_ids)),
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
        rows.append({
            "name_key": name_key, "name": f.t(name_key), "count": len(army_ids), "test": is_test_data(name_key),
            "named": name_key in m.strings.get(f.lang, {}),
            "icon": icons.most_common(1)[0][0] if icons else None,  # variants mostly share one icon
            "level_min": min(levels) if levels else None, "level_max": max(levels) if levels else None,
            "placements": dict(placements),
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


def army_waves(m, army: dict, f: Formatter, key: str = "units") -> List[Dict[str, Any]]:
    """An army's unit list split into the waves the game fields them in.

    Each entry is {"wave": number or None, "units": [(unit id, name, count, icon sprite name)]}. Entries
    without a wave number all go into a single unnamed wave, so single-wave encounters stay flat.
    """
    buckets: Dict[Optional[int], List[dict]] = {}
    for entry in army.get(key) or []:
        wave = entry.get("wave_number")
        buckets.setdefault(wave if isinstance(wave, int) else None, []).append(entry)
    waves = []
    for wave in sorted(buckets, key=lambda w: (w is None, w)):
        units = Counter(int(e["unit_id"]) for e in buckets[wave])
        rows = sorted(((uid, f.unit(uid), n, m.units[uid].icon if uid in m.units else None)
                       for uid, n in units.items()), key=lambda item: (item[1], item[0]))
        waves.append({"wave": wave, "units": rows})
    return waves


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
            "ids": [u.id for u in group],
        })
    return sorted(rows, key=lambda r: r["primary"].id)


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


def diff_field_label(kind: str, field: str, f: Formatter) -> str:
    """Readable label for a flattened diff path such as ``rank3.hp`` or ``stats.ability_cooldown``."""
    path = field.split(".")
    head = path[0]
    rank_prefix = ""
    match = re.match(r"(pvp_)?rank(\d+)$", head)
    if match:
        rank_prefix = ("PvP R" if match.group(1) else "R") + match.group(2) + " · "
        path = path[1:]
    if path and path[0] in ("stats", "config", "base"):
        path = path[1:]
    name = path[0] if path else ""
    label = f.stat_label(name) if name else ""
    if label == f"stat_{name}":  # no label defined for this raw config field: show the field name itself
        label = name
    if name in ("weapons", "unlocks") or len(path) > 1:
        return rank_prefix + ".".join(path)
    return rank_prefix + label


def diff_value(value: Any, f: Formatter) -> str:
    if value is None:
        return f.l("not_applicable")
    if isinstance(value, bool):
        return f.l("yes") if value else f.l("no")
    return f"{value:g}" if isinstance(value, float) else str(value)
