"""Turn a build snapshot into entities with resolved references.

Everything here is a pure function of the snapshot: no game access, no I/O beyond reading the
snapshot directory. The site generator and the version diff both consume this model.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

LANGUAGES = ("zh-hans", "en")
GAME_NS = "MadronaGames.BattleNations."
PLACEMENT_TYPES = {
    "battle_encounter_placement_random_config": "random",
    "battle_encounter_placement_location_config": "location",
    "battle_encounter_placement_building_config": "building",
}
# Numeric per-rank stats: a missing key in the config means the C# default, zero.
RANK_STATS = ("hp", "armor_hp", "accuracy", "dodge", "bravery", "critical", "defense", "power", "pv", "ability_slots")
# Sprite names for icons that no config names directly. The game pairs DamageType with sprite names
# in compiled code; the nine names it uses are string literals in global-metadata.dat
# (damage_bullet, _cold, _depth_charge, _explosion, _fire, _melee, _projectile, _shell, _torpedo).
# Same-named sprites are used as they are; Piercing and Crushing take the remaining bullet / melee
# sprites, whose pictures match (bullets, a fist). Projectile's "damage_projectile" is not shipped
# in damageicons_assets, so it gets no icon. validate() checks every name against the export.
DAMAGE_TYPE_ICONS = {
    "Piercing": "damage_bullet", "Cold": "damage_cold", "Crushing": "damage_melee",
    "Melee": "damage_melee",  # same-named sprite, shared with Crushing
    "Explosive": "damage_explosion", "Fire": "damage_fire", "Torpedo": "damage_torpedo",
    "DepthCharge": "damage_depth_charge", "Shell": "damage_shell",
}
RESOURCE_ICON_KEYS = {"bp_points": "battle_pass_points"}  # config key -> sprite name suffix
# An ability's line_of_fire is a bare 0-3 int in the configs; the metadata defines no enum for it. The
# game's text table holds exactly four line-of-fire names (touch, direct, precise, indirect), and the
# abilities under each code fit those names in this order: 0 melee-type attacks (Bite, Claw, Bash...),
# 1 rifles, machine guns and tank guns, 2 the sniper-type "aimed" shots and rays, 3 shells, grenades,
# mines and torpedoes -- and all but one of the abilities with a minimum range above 1 sit under 3.
# The pairing is the site's inference (the page says so); the names are the game's own strings.
LINE_OF_FIRE_KEYS = {0: "touch", 1: "direct", 2: "precise", 3: "indirect"}
# Order of the variants that share one display name: the trainable player version first, then
# allied and neutral ones, then the fixed-stat enemy versions from weakest to strongest.
SIDE_ORDER = ("Player", "Hero", "Villain", "Neutral", "None", "Hostile", "Test")
STAT_ICONS = {
    "hp": "unit_stat_hp_icon", "armor_hp": "unit_stat_armor_hp_icon", "accuracy": "unit_stat_accuracy_icon",
    "dodge": "unit_stat_speed_dodge_icon", "bravery": "unit_stat_bravery_icon", "critical": "unit_stat_critical_icon",
    "power": "unit_stat_power_icon", "ability_slots": "unit_stat_ability_slot_icon",
    "damage_mods": "unit_stat_damage_modifier_icon",
}


class ModelError(ValueError):
    """The snapshot is missing something the model cannot work without."""


@dataclass
class Snapshot:
    path: Path
    meta: Dict[str, Any]
    configs: Dict[str, Any]
    strings: Dict[str, Dict[str, str]]
    enums: Dict[str, Dict[str, int]]
    icons: Set[str]  # sprite names for which icons/<name>.webp exists

    @property
    def build_id(self) -> str:
        return self.meta["build_id"]


def load_snapshot(path: Path) -> Snapshot:
    path = Path(path)
    with open(path / "meta.json", encoding="utf-8") as f:
        meta = json.load(f)
    configs = {}
    for file in sorted((path / "configs").glob("*.json")):
        with open(file, "rb") as f:
            configs[file.stem] = json.loads(f.read())
    strings = {}
    for lang in meta["counts"]["localization_keys"]:
        with open(path / "localization" / f"{lang}.json", encoding="utf-8") as f:
            strings[lang] = json.load(f)
    with open(path / "enums.json", encoding="utf-8") as f:
        enums = json.load(f)
    icons = {file.stem for file in (path / "icons").glob("*.webp")} if (path / "icons").is_dir() else set()
    return Snapshot(path, meta, configs, strings, enums, icons)


def snapshot_order(path: Path) -> tuple:
    """Sort key for snapshot directories: game version, then Steam build id, both numeric."""
    numbers = re.findall(r"\d+", Path(path).name)
    return tuple(int(n) for n in numbers) if numbers else (-1,)


def int_keys(mapping: Dict[str, Any]) -> Dict[int, Any]:
    return {int(k): v for k, v in mapping.items()}


def config_of(unit_configs: List[dict], type_name: str) -> Optional[dict]:
    """The config object of a unit/mission list that has the given ``_t``."""
    return next((c for c in unit_configs if c.get("_t") == type_name), None)


def _first_rank(unit: "Unit", stat: str) -> int:
    return unit.ranks[0].get(stat, 0) if unit.ranks else 0


@dataclass
class Weapon:
    slot: int
    type_id: int
    name_key: Optional[str]
    stats: Dict[str, Any]
    ability_ids: List[int]
    pvp_ability_ids: List[int]
    pvp_stats: Dict[str, Any]


@dataclass
class Unit:
    id: int
    name_key: str
    short_name_key: Optional[str]
    icon: Optional[str]  # sprite name from the identity config
    class_id: int
    side: int
    tags: List[int]
    ranks: List[Dict[str, Any]]
    pvp_ranks: List[Dict[str, Any]]
    immunities: List[int]
    weapons: List[Weapon]
    requirements: Dict[str, Any]
    healing: Dict[str, Any]
    blocking: int
    unimportant: bool
    death_spawned_unit: Optional[int]
    transformation_table: Dict[str, int]
    army_ids: List[int] = field(default_factory=list)   # encounters that field this unit
    mission_reward_ids: List[int] = field(default_factory=list)  # missions that grant this unit
    trainer_ids: List[int] = field(default_factory=list)  # buildings whose project list trains this unit

    @property
    def max_rank(self) -> int:
        return len(self.ranks)


@dataclass
class Ability:
    id: int
    name_key: str
    stats: Dict[str, Any]
    icon: Optional[str] = None
    unlocks: Dict[int, Dict[str, Any]] = field(default_factory=dict)  # unit id -> cost/time/prereqs
    user_unit_ids: List[int] = field(default_factory=list)


@dataclass
class StatusEffect:
    id: int
    config: Dict[str, Any]
    applier_ids: List[Tuple[int, float]] = field(default_factory=list)  # (ability id, chance)
    immune_unit_ids: List[int] = field(default_factory=list)


@dataclass
class Mission:
    id: int
    title_key: str
    description_key: str
    giver: Optional[str]
    objectives: List[Dict[str, Any]]
    rewards: Dict[str, Any]  # {"resources": {name: amount}, "units": {unit id: count}}


@dataclass
class BossStrike:
    id: int
    title_key: str
    short_desc_key: str
    long_desc_key: str
    top_prize_key: str
    icon: Optional[str]  # mission_icon sprite
    status_icon: Optional[str]  # status_effect_icon sprite
    tiers: List[Dict[str, Any]]  # raw tier_info: required_completion_points, reward_image, rewards, tier_progress_cost
    guild_weights: List[Dict[str, Any]]


@dataclass
class Job:
    """A production or tax job (job_info): pay a cost, wait, collect the rewards."""
    id: int
    name_key: Optional[str]
    icon: Optional[str]
    cost: Dict[str, Any]
    rewards: Dict[str, Any]
    build_time: Optional[int]
    prereqs: List[Dict[str, Any]]
    building_level: Optional[int]


@dataclass
class Building:
    """A structure the player can place: the components of its composition, keyed by their ``_t``."""
    id: int
    menu: Dict[str, Any]  # structure_menu_config: name, description, icon, cost, group, prereqs, role texts
    categories: List[int]  # build-menu ids that list it
    components: Dict[str, Dict[str, Any]]

    @property
    def size(self) -> Optional[Tuple[int, int]]:
        placeable = self.components.get("placeable_config")
        return (placeable["width"], placeable["height"]) if placeable and "width" in placeable else None

    @property
    def upgrade_levels(self) -> List[Dict[str, Any]]:
        return list(self.components.get("building_upgrade_config", {}).get("levels") or [])

    @property
    def job_ids(self) -> List[int]:
        """Production and tax jobs this building offers (job_list_config)."""
        return [int(j) for j in self.components.get("job_list_config", {}).get("jobs") or []]

    @property
    def unit_ids(self) -> List[int]:
        """Units this building trains. A training building's "project list" names them by unit id."""
        return [int(j) for j in self.components.get("project_list_config", {}).get("jobs") or []]


class Model:
    def __init__(self, snapshot: Snapshot):
        self.snapshot = snapshot
        self.meta = snapshot.meta
        self.strings = snapshot.strings
        self._enum_cache: Dict[str, Dict[str, int]] = {}
        c = snapshot.configs
        for required in ("battle_units", "battle_abilities", "battle_encounters", "battle_config",
                         "status_effects_config", "status_effect_families_config", "levels", "compositions", "missions"):
            if required not in c:
                raise ModelError(f"config {required!r} missing from snapshot {snapshot.build_id}")

        self.damage_types = self._enum("DamageType")
        self.sides = self._enum("UnitSide")
        self.classes_enum = self._enum("UnitClass")
        self.tags = self._enum("UnitTag")
        self.def_styles = self._enum("UnitArmorDefenseStyle")
        self.status_types = self._enum("StatusEffectType")
        self.attack_directions = self._enum("AttackDirection")
        self.weapon_types = self._enum("WeaponType")
        self.resources = self._enum("ResourceType")

        battle_config = c["battle_config"]
        self.classes = int_keys(battle_config["classes"]["class_types"])
        self.class_cutoffs = battle_config["classes"].get("configs", {})
        self.settings = battle_config.get("settings", {})
        self.layouts = battle_config.get("layouts") or {}
        self.zones = int_keys(battle_config.get("zones", {}))
        self.tag_hierarchy = {int(k): v for k, v in battle_config.get("tag_hierarchy", {}).items()}
        self.families = int_keys(c["status_effect_families_config"])
        self.compositions = int_keys(c["compositions"])
        encounters = c["battle_encounters"]
        self.encounters = int_keys(encounters["armies"])
        self.spawn_tables = int_keys(encounters["tables"])
        self.levels = int_keys(c["levels"])

        self.abilities = self._load_abilities(c["battle_abilities"])
        self.status_effects = self._load_status_effects(c["status_effects_config"])
        self.units = self._load_units(c["battle_units"])
        self.missions = self._load_missions(c["missions"])
        self.build_menus = self._load_build_menus(c.get("structure_menu"))
        self.jobs = self._load_jobs(c.get("job_info"))
        listed = {option for menu in self.build_menus.values() for option in menu["options"]}
        self.buildings = self._load_buildings(c.get("compositions"), listed)
        self.boss_strikes = self._load_boss_strikes(c.get("boss_strike_config"))
        self._link()
        self.encounter_groups = self._group_encounters()
        self.unit_groups = self._group_units()

    def side_rank(self, side: int) -> int:
        name = self.by_name(self.sides, side)
        return SIDE_ORDER.index(name) if name in SIDE_ORDER else len(SIDE_ORDER)

    # -- loading --------------------------------------------------------------------------------
    def _enum(self, name: str) -> Dict[str, int]:
        try:
            return self.snapshot.enums[GAME_NS + name]
        except KeyError:
            raise ModelError(f"enum {name!r} missing from snapshot {self.snapshot.build_id}") from None

    def _load_abilities(self, raw: Dict[str, Any]) -> Dict[int, Ability]:
        abilities = {}
        for key, value in raw.items():
            unlocks = {}
            for unit_key, req in (value.get("reqs") or {}).items():
                unlocks[int(unit_key)] = req
            abilities[int(key)] = Ability(id=int(key), name_key=value["name"], stats=value["stats"],
                                          icon=value.get("icon"), unlocks=unlocks)
        return abilities

    def _load_status_effects(self, raw: Dict[str, Any]) -> Dict[int, StatusEffect]:
        return {int(k): StatusEffect(int(k), v) for k, v in raw.items()}

    def _load_units(self, raw: Dict[str, Any]) -> Dict[int, Unit]:
        units = {}
        for key, configs in raw.items():
            uid = int(key)
            identity = config_of(configs, "battle_unit_identity_config")
            stats = config_of(configs, "battle_unit_stats_config") or {}
            weapons_cfg = config_of(configs, "battle_unit_weapons_config") or {}
            if identity is None:
                raise ModelError(f"unit {uid} has no identity config")
            weapons = []
            for slot_key, w in sorted((weapons_cfg.get("weapons") or {}).items(), key=lambda kv: int(kv[0])):
                weapons.append(Weapon(
                    slot=int(slot_key), type_id=int(slot_key), name_key=w.get("name"), stats=w.get("stats") or {},
                    ability_ids=[int(a) for a in w.get("abilities") or []],
                    pvp_ability_ids=[int(a) for a in w.get("pvp_abilities") or []],
                    pvp_stats=w.get("pvp_stats") or {},
                ))
            ranks = [self._rank(r) for r in stats.get("stats") or []]
            pvp_ranks = [self._rank(r) for r in stats.get("pvp_stats") or []]
            units[uid] = Unit(
                id=uid, name_key=identity["name"], short_name_key=identity.get("short_name"),
                icon=identity.get("icon"),
                class_id=identity["class_name"], side=identity["side"], tags=list(identity.get("tags") or []),
                ranks=ranks, pvp_ranks=pvp_ranks,
                immunities=[int(s) for s in stats.get("status_effect_immunities") or []],
                weapons=weapons, requirements=config_of(configs, "battle_unit_requirements_config") or {},
                healing=config_of(configs, "battle_unit_healing_config") or {},
                blocking=int(stats.get("blocking") or 0), unimportant=bool(stats.get("unimportant")),
                death_spawned_unit=stats.get("death_spawned_unit"),
                transformation_table={k: int(v) for k, v in (stats.get("transformation_table") or {}).items()},
            )
        return units

    @staticmethod
    def _rank(raw: Dict[str, Any]) -> Dict[str, Any]:
        rank = dict(raw)
        for stat in RANK_STATS:
            rank.setdefault(stat, 0)
        return rank

    def _load_missions(self, raw: Dict[str, Any]) -> Dict[int, Mission]:
        missions = {}
        for key, configs in raw.items():
            identity = config_of(configs, "mission_identity_config")
            if identity is None:
                continue
            objectives = (config_of(configs, "mission_objectives_config") or {}).get("objectives") or []
            rewards = config_of(configs, "mission_rewards_config") or {}
            missions[int(key)] = Mission(
                int(key), identity["title"], identity.get("description") or "", identity.get("giver"), objectives,
                {"resources": dict(rewards.get("resources") or {}),
                 "units": {int(k): v for k, v in (rewards.get("units") or {}).items()}},
            )
        return missions

    # -- linking --------------------------------------------------------------------------------
    @staticmethod
    def _load_build_menus(raw: Optional[Dict[str, Any]]) -> Dict[int, Dict[str, Any]]:
        """Build-menu categories by id, each with the structure ids it offers."""
        if not raw:
            return {}
        menus = {}
        for menu in raw.get("menus") or []:
            menus[int(menu["id"])] = {**menu, "options": [int(o) for o in menu.get("options") or []]}
        return menus

    @staticmethod
    def _load_jobs(raw: Optional[Dict[str, Any]]) -> Dict[int, Job]:
        return {int(k): Job(int(k), v.get("name"), v.get("icon"), dict(v.get("cost") or {}), dict(v.get("rewards") or {}),
                            v.get("build_time"), list(v.get("prereqs") or []), v.get("building_level"))
                for k, v in (raw or {}).items()}

    @staticmethod
    def _load_buildings(raw: Optional[Dict[str, Any]], listed: Set[int]) -> Dict[int, Building]:
        """The structures the build menus offer; later components of one type replace earlier ones."""
        buildings: Dict[int, Building] = {}
        for key, parts in (raw or {}).items():
            if int(key) not in listed:
                continue
            components: Dict[str, Dict[str, Any]] = {}
            for part in parts:
                components[part.get("_t", "")] = part
            buildings[int(key)] = Building(int(key), components.get("structure_menu_config") or {}, [], components)
        return buildings

    @staticmethod
    def _load_boss_strikes(raw: Optional[Dict[str, Any]]) -> Dict[int, BossStrike]:
        strikes = {}
        for key, value in (raw or {}).items():
            ui = value.get("ui_config") or {}
            strikes[int(key)] = BossStrike(
                int(key), ui.get("event_title") or "", ui.get("event_short_desc") or "", ui.get("event_long_desc") or "",
                ui.get("top_prize_desc") or "", ui.get("mission_icon"), ui.get("status_effect_icon"),
                [dict(tier) for tier in value.get("tier_info") or []], list(value.get("guild_weights") or []))
        return strikes

    def _link(self) -> None:
        for building in self.buildings.values():
            building.categories = sorted(mid for mid, menu in self.build_menus.items() if building.id in menu["options"])
            for uid in building.unit_ids:
                if uid in self.units:
                    self.units[uid].trainer_ids.append(building.id)
        for unit in self.units.values():
            for weapon in unit.weapons:
                for ability_id in weapon.ability_ids + weapon.pvp_ability_ids:
                    if ability_id in self.abilities:
                        self.abilities[ability_id].user_unit_ids.append(unit.id)
        for ability in self.abilities.values():
            for status_key, chance in (ability.stats.get("status_effects") or {}).items():
                if int(status_key) in self.status_effects:
                    self.status_effects[int(status_key)].applier_ids.append((ability.id, float(chance)))
        for army_id, army in self.encounters.items():
            for entry in army.get("units") or []:
                uid = int(entry["unit_id"])
                if uid in self.units:
                    self.units[uid].army_ids.append(army_id)
        for unit in self.units.values():
            for status_id in unit.immunities:
                if status_id in self.status_effects:
                    self.status_effects[status_id].immune_unit_ids.append(unit.id)
        self._army_missions: Dict[int, List[Tuple[int, str, int]]] = {}
        for mission in self.missions.values():
            for objective in mission.objectives:
                prereq = next((c["prereq"] for c in objective.get("objective_components") or []
                               if c.get("_t") == "objective_completion_config" and "prereq" in c), None)
                if not prereq:
                    continue
                army_ids = [int(x) for x in prereq.get("encounter_ids") or []]
                if prereq.get("encounter_id") is not None:
                    army_ids.append(int(prereq["encounter_id"]))
                text_key = next((c.get("objective_text") for c in objective.get("objective_components") or []
                                 if c.get("_t") == "objective_identity_config" and c.get("objective_text")), None)
                for army_id in army_ids:
                    self._army_missions.setdefault(army_id, []).append(
                        (mission.id, text_key, int(prereq.get("count") or 1)))
        self._army_tables: Dict[int, List[Tuple[int, int]]] = {}
        for table_id, table in self.spawn_tables.items():
            for entry in table["encounters"]:
                self._army_tables.setdefault(int(entry["encounter_id"]), []).append((table_id, int(entry["spawn_percent"])))
        for mid, configs in self.snapshot.configs["missions"].items():
            rewards = config_of(configs, "mission_rewards_config") or {}
            for unit_key in rewards.get("units") or {}:
                uid = int(unit_key)
                if uid in self.units:
                    self.units[uid].mission_reward_ids.append(int(mid))

    def mission_references(self, army_id: int) -> List[Tuple[int, str, int]]:
        """(mission id, objective text key, required count) for missions whose objectives need this encounter."""
        return self._army_missions.get(army_id, [])

    def army_rewards(self, army: dict) -> Dict[str, Any]:
        """Fixed rewards of an encounter: {"resources": {...}, "units": {unit id: count}} (may be empty)."""
        inline = army.get("rewards")
        if inline is not None:
            return {"resources": dict(inline.get("resources") or {}),
                    "units": {int(k): v for k, v in (inline.get("units") or {}).items()}}
        ref = army.get("rewards_ref")
        if ref is None or int(ref) not in self.compositions:
            return {"resources": {}, "units": {}}
        reward = next((c["rewards"] for c in self.compositions[int(ref)] if c.get("_t") == "battle_reward_config"), {})
        return {"resources": dict(reward or {}), "units": {}}

    def army_tables(self, army_id: int) -> List[Tuple[int, int]]:
        """(spawn table id, spawn_percent) for every spawn table that lists this encounter."""
        return sorted(self._army_tables.get(army_id, []))

    def _group_encounters(self) -> Dict[str, List[int]]:
        groups: Dict[str, List[int]] = {}
        for army_id, army in self.encounters.items():
            groups.setdefault(army["name"], []).append(army_id)
        return groups

    def _group_units(self) -> Dict[str, List[Unit]]:
        """Units that share a display name (a trainable version plus fixed-stat enemy versions)."""
        groups: Dict[str, List[Unit]] = {}
        for unit in self.units.values():
            groups.setdefault(unit.name_key, []).append(unit)
        for units in groups.values():
            units.sort(key=lambda u: (self.side_rank(u.side), _first_rank(u, "hp"), _first_rank(u, "armor_hp"), u.id))
        return groups

    def unit_level_range(self, unit_id: int) -> Optional[Tuple[int, int]]:
        """(lowest, highest) encounter level this unit appears in; None when it is never fielded."""
        levels = [self.encounters[a].get("level") for a in self.units[unit_id].army_ids]
        levels = [level for level in levels if isinstance(level, int)]
        return (min(levels), max(levels)) if levels else None

    # -- naming ---------------------------------------------------------------------------------
    def text(self, key: Optional[str], lang: str, fallback: Optional[str] = None) -> str:
        """Localized text of a key; falls back to the other snapshot language.

        A key without any text resolves to ``fallback`` when given (even if empty), else to the key
        itself so callers can tell "shown as-is" from "missing".
        """
        if not key:
            return fallback if fallback is not None else ""
        other = "en" if lang != "en" else "zh-hans"
        for language in (lang, other):
            table = self.strings.get(language) or {}
            if key in table:
                return table[key]
        return fallback if fallback is not None else key

    def damage_type_name_key(self, member: str) -> Optional[str]:
        """Localization key of a DamageType enum member, when the game has a display string for it."""
        return {"DepthCharge": "depthcharge"}.get(member, member.lower())

    # -- icons ----------------------------------------------------------------------------------
    def icon(self, name: Optional[str]) -> Optional[str]:
        """Site path of an icon the snapshot exports, else None (callers render without it)."""
        return f"icons/{name}.webp" if name and name in self.snapshot.icons else None

    def damage_type_icon(self, damage_id: int) -> Optional[str]:
        return DAMAGE_TYPE_ICONS.get(self.by_name(self.damage_types, damage_id) or "")

    def resource_icon(self, key: str) -> Optional[str]:
        return "resource_" + RESOURCE_ICON_KEYS.get(key, key)

    def status_icon(self, status_id: int) -> Optional[str]:
        family = self.families.get(self.status_effects[int(status_id)].config.get("family")) if int(status_id) in self.status_effects else None
        return (family.get("ui_icon") or family.get("effect_icon")) if family else None

    def encounter_icon(self, army_id: int) -> Optional[str]:
        return self.encounters[army_id].get("icon") if army_id in self.encounters else None

    def stat_icon(self, field: str) -> Optional[str]:
        return STAT_ICONS.get(field)

    def by_name(self, enum: Dict[str, int], value: int) -> Optional[str]:
        return next((name for name, v in enum.items() if v == value), None)

    def damage_mod_rows(self, mods: Dict[str, Any], lang: str) -> List[Tuple[int, str, float]]:
        """Sort damage mods keyed by DamageType id (ints) or member name (strings) into id order."""
        rows = []
        for key, value in mods.items():
            if isinstance(key, int) or (isinstance(key, str) and key.isdigit()):
                damage_id = int(key)  # status effects key mods by DamageType id
            else:  # units spell ids as names like "depth_charge"
                damage_id = next((v for name, v in self.damage_types.items()
                                  if name.lower().replace("_", "") == key.lower().replace("_", "")), None)
            if damage_id is None:
                continue
            rows.append((damage_id, self.by_name(self.damage_types, damage_id) or str(damage_id), float(value)))
        return sorted(rows)

    def placement_kind(self, army: dict) -> str:
        return PLACEMENT_TYPES.get(army["placement"]["_t"], army["placement"]["_t"])

    # -- attacks --------------------------------------------------------------------------------
    def line_of_fire_key(self, code: Any) -> Optional[str]:
        """Text key of an ability's line_of_fire code; see LINE_OF_FIRE_KEYS for the evidence behind it."""
        try:
            return LINE_OF_FIRE_KEYS.get(int(code))
        except (TypeError, ValueError):
            return None

    @property
    def rows_per_side(self) -> int:
        """Rows each side deploys on, read from the battlefield layouts (3 in every layout); 0 if unknown."""
        rows = set()
        for layout in self.layouts.values():
            grid = (layout.get("base_grids") or {}).get("attacker")
            if isinstance(grid, list) and grid:
                rows.add(len(grid))
        return rows.pop() if len(rows) == 1 else 0

    def range_matrix(self, stats: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Which enemy rows an attack reaches from each of the attacker's own rows.

        Range counts rows from the attacker's position. An attacker k rows behind its own front line is
        k + 1 rows away from the enemy front line, so a 1-2 attack from the middle row only reaches the
        enemy front. None when the grids are unknown or the attack faces backwards.
        """
        rows = self.rows_per_side
        if not rows or stats.get("attack_direction") == 2 or "min_range" not in stats or "max_range" not in stats:
            return None
        low, high = int(stats["min_range"]), int(stats["max_range"])
        # cells[attacker row][enemy row] = (distance, in range, too close for the minimum range)
        cells = [[(k + e + 1, low <= k + e + 1 <= high, k + e + 1 < low) for e in range(rows)] for k in range(rows)]
        return {"rows": rows, "cells": cells, "all": all(reach for line in cells for _, reach, _ in line), "low": low, "high": high}

    @staticmethod
    def attack_pattern(stats: Dict[str, Any]) -> Dict[str, Any]:
        """What an attack covers, read off its configs (the labels for these are the site's own)."""
        area = stats.get("target_area") or {}
        data = area.get("data") or []
        return {
            "fixed": area.get("target_type") == 1,  # a fixed area in front of the unit; its aim cannot move
            "random": bool(area.get("random")),
            "multi": area.get("target_type") == 2 and len(data) > 1 and not area.get("random"),
            "splash": bool(stats.get("damage_area")),
            "back": stats.get("attack_direction") == 2,
            "hits": int(stats.get("shots_per_attack") or 0) * int(stats.get("attacks_per_use") or 0),
        }

    def ability_home(self, ability_id: int) -> Optional[int]:
        """The unit whose page shows this ability: its trainable version if any, else its first user by id.
        None when no unit has the ability."""
        users = self.abilities[ability_id].user_unit_ids
        if not users:
            return None
        return min(users, key=lambda uid: (self.side_rank(self.units[uid].side), uid))

    # -- validation -----------------------------------------------------------------------------
    def validate(self) -> Dict[str, Any]:
        errors: List[str] = []
        warnings: List[str] = []

        def check(condition: bool, message: str) -> None:
            if not condition:
                errors.append(message)

        check(bool(self.units) and bool(self.abilities) and bool(self.status_effects), "an entity table is empty")
        check(set(self.damage_types.values()) >= {1, 2, 3, 4, 5, 6, 7}, "DamageType enum is incomplete")
        check(self.levels and sorted(self.levels) == list(range(1, max(self.levels) + 1)), "player levels are not contiguous")

        for unit in self.units.values():
            check(unit.side in self.sides.values(), f"unit {unit.id}: unknown side {unit.side}")
            check(unit.class_id in self.classes_enum.values(), f"unit {unit.id}: unknown class {unit.class_id}")
            check(unit.class_id in self.classes, f"unit {unit.id}: class {unit.class_id} has no class config")
            for tag in unit.tags:
                check(tag in self.tags.values(), f"unit {unit.id}: unknown tag {tag}")
            for status_id in unit.immunities:
                check(status_id in self.status_effects, f"unit {unit.id}: immunity to unknown status {status_id}")
            if unit.death_spawned_unit is not None:
                check(unit.death_spawned_unit in self.units, f"unit {unit.id}: death_spawned_unit unknown")
            for rank in unit.ranks + unit.pvp_ranks:
                style = rank.get("armor_def_style")
                check(style is None or style in self.def_styles.values(), f"unit {unit.id}: unknown armor_def_style {style}")
                for key in list(rank.get("damage_mods") or {}) + list(rank.get("armor_damage_mods") or {}):
                    known = {name.lower() for name in self.damage_types} | {"depth_charge"}
                    check(str(key).lower() in known, f"unit {unit.id}: damage mod keyed by unknown damage type {key!r}")
            for weapon in unit.weapons:
                for ability_id in weapon.ability_ids + weapon.pvp_ability_ids:
                    check(ability_id in self.abilities, f"unit {unit.id}: weapon ability {ability_id} unknown")

        for ability in self.abilities.values():
            check(ability.stats.get("damage_type") in self.damage_types.values(),
                  f"ability {ability.id}: unknown damage_type {ability.stats.get('damage_type')}")
            for status_key in (ability.stats.get("status_effects") or {}):
                check(int(status_key) in self.status_effects, f"ability {ability.id}: unknown status effect {status_key}")
            for tag in ability.stats.get("targets") or []:
                check(tag in self.tags.values(), f"ability {ability.id}: unknown target tag {tag}")
            for unit_id in ability.unlocks:
                check(unit_id in self.units, f"ability {ability.id}: unlock req for unknown unit {unit_id}")
        # A line_of_fire code outside the four known ones would show without its game name.
        odd = sorted(a.id for a in self.abilities.values() if self.line_of_fire_key(a.stats.get("line_of_fire")) is None)
        if odd:
            warnings.append(f"{len(odd)} abilities have a line_of_fire code outside 0-3: {odd[:8]}")

        for army_id, army in self.encounters.items():
            for entry in army.get("units") or []:
                check(int(entry["unit_id"]) in self.units, f"encounter {army_id}: unknown unit {entry['unit_id']}")
            check(army["placement"]["_t"] in PLACEMENT_TYPES, f"encounter {army_id}: unknown placement type")
            env = army.get("environmental_status_effect")
            check(env is None or int(env) in self.status_effects, f"encounter {army_id}: unknown environmental status {env}")
            rewards = self.army_rewards(army)
            for unit_id in rewards["units"]:
                check(unit_id in self.units, f"encounter {army_id}: reward unit {unit_id} unknown")

        for table_id, table in self.spawn_tables.items():
            for entry in table["encounters"]:
                check(int(entry["encounter_id"]) in self.encounters, f"spawn table {table_id}: unknown encounter")

        for army_id in self.encounters:
            for mission_id, _, _ in self.mission_references(army_id):
                check(mission_id in self.missions, f"encounter {army_id}: referencing mission unknown")

        missing_names = {lang: sorted(uid for uid, u in self.units.items() if u.name_key not in self.strings[lang])
                         for lang in LANGUAGES}
        for lang, ids in missing_names.items():
            if ids:
                warnings.append(f"{len(ids)} unit names missing in {lang}: {ids[:8]}")
        # Dangling references inside the game's own data: text keys that no string table defines.
        titles = {x.title_key for x in self.missions.values() if x.title_key and x.title_key not in self.strings["en"]}
        objectives = {c["objective_text"] for x in self.missions.values() for o in x.objectives
                      for c in o.get("objective_components") or [] if c.get("objective_text") and c["objective_text"] not in self.strings["en"]}
        if titles:
            warnings.append(f"{len(titles)} mission titles have no text in the game (e.g. {sorted(titles)[:3]})")
        if objectives:
            warnings.append(f"{len(objectives)} objective texts have no text in the game (e.g. {sorted(objectives)[:3]})")
        # Icons: a config may name a sprite the game does not ship (or ships under another name); the
        # page then renders without it, so this is reported rather than treated as fatal.
        exported = self.snapshot.icons
        absent = {
            "unit": sorted(u.id for u in self.units.values() if u.icon and u.icon not in exported),
            "ability": sorted(a.id for a in self.abilities.values() if a.icon and a.icon not in exported),
            "encounter": sorted(aid for aid, army in self.encounters.items()
                                if army.get("icon") and army["icon"] not in exported),
        }
        for kind, ids in absent.items():
            if ids:
                warnings.append(f"{len(ids)} {kind} icon sprite(s) missing from the exported icon set: {ids[:8]}")
        lost = sorted((set(DAMAGE_TYPE_ICONS.values()) | set(STAT_ICONS.values())) - exported)
        if lost:
            warnings.append(f"site-assigned icon sprites missing from the exported icon set: {lost}")
        for strike in self.boss_strikes.values():
            for tier in strike.tiers:
                for unit_key in (tier.get("rewards") or {}).get("units") or {}:
                    check(int(unit_key) in self.units, f"boss strike {strike.id}: reward unit {unit_key} unknown")
        # Buildings and jobs: dangling references inside the game's data are reported, not fatal.
        missing_jobs = sorted({j for b in self.buildings.values() for j in b.job_ids if j not in self.jobs})
        if missing_jobs:
            warnings.append(f"{len(missing_jobs)} building job(s) missing from job_info: {missing_jobs[:8]}")
        missing_units = sorted({j for b in self.buildings.values() for j in b.unit_ids if j not in self.units})
        if missing_units:
            warnings.append(f"{len(missing_units)} trained unit(s) missing from battle_units: {missing_units[:8]}")
        unlisted = sorted(o for menu in self.build_menus.values() for o in menu["options"] if o not in self.buildings)
        if unlisted:
            warnings.append(f"{len(unlisted)} build-menu entries have no composition: {unlisted[:8]}")
        counts = {"units": len(self.units), "unit_groups": len(self.unit_groups), "abilities": len(self.abilities),
                  "status_effects": len(self.status_effects), "encounters": len(self.encounters),
                  "encounter_groups": len(self.encounter_groups), "spawn_tables": len(self.spawn_tables),
                  "missions": len(self.missions), "levels": len(self.levels),
                  "buildings": len(self.buildings), "jobs": len(self.jobs), "boss_strikes": len(self.boss_strikes)}
        summary = (f"{'OK' if not errors else 'FAILED'}: {len(errors)} errors, {len(warnings)} warnings; "
                   + ", ".join(f"{v} {k}" for k, v in counts.items()))
        if errors:
            summary += " | first errors: " + " ; ".join(errors[:3])
        return {"ok": not errors, "errors": errors, "warnings": warnings, "counts": counts, "summary": summary}
