"""Static site generator: model in, HTML out.

The site is plain HTML plus one stylesheet and one script. Every page exists in both site languages
(zh-Hans at the root, English under /en/) and is written as ``<path>/index.html`` so that clean URLs
work on any static host, including GitHub Pages under a sub-path.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import jinja2

from ..diff import diff_models
from ..model import Model, load_snapshot, snapshot_order
from .battle import field_data, key_labels, sandbox_data, to_json, unit_abilities
from .labels import Formatter

TEMPLATES = Path(__file__).parent / "templates"
STATIC = Path(__file__).parent / "static"
DEFAULT_LANG = "zh-hans"
OTHER_LANG = "en"
MANIFEST_NAME = ".build-manifest.json"

# (url path, label key, template) of every table page.
SECTIONS: List[Tuple[str, str, str]] = [
    ("/units/", "nav_units", "units_index.html"),
    ("/abilities/", "nav_abilities", "abilities_index.html"),
    ("/promotions/", "nav_promotions", "promotions.html"),
    ("/battle/", "tab_battle", "battle.html"),
    ("/buildings/", "nav_buildings", "buildings_index.html"),
    ("/encounters/", "nav_encounters", "encounters_index.html"),
    ("/spawn-tables/", "nav_tables", "tables_index.html"),
    ("/boss-strike/", "nav_boss_strike", "boss_strikes.html"),
    ("/missions/", "nav_missions", "missions_index.html"),
    ("/levels/", "nav_levels", "levels.html"),
    ("/status-effects/", "nav_status", "status_index.html"),
    ("/damage-types/", "nav_damage", "damage_types.html"),
    ("/settings/", "nav_settings", "settings.html"),
]
# What the top navigation shows: the pages above grouped the way a player looks for them (2026-12-01 project
# owner: concise where it should be concise, rich where it should be rich). A group's first page is where its
# navigation link goes; the others are reached through the group's tab bar, which every page of the group
# carries. Every page keeps its address, so links from elsewhere keep working.
SECTION_GROUPS: List[Tuple[str, List[str]]] = [
    ("nav_units", ["/units/", "/abilities/", "/promotions/", "/battle/"]),
    ("nav_buildings", ["/buildings/"]),
    ("nav_encounters", ["/encounters/", "/spawn-tables/", "/boss-strike/"]),
    ("nav_missions_levels", ["/missions/", "/levels/"]),
    ("nav_combat_data", ["/status-effects/", "/damage-types/", "/settings/"]),
]
SECTION_OF = {path: key for key, paths in SECTION_GROUPS for path in paths}
# Tab labels differ from navigation labels where the group already carries the page's name.
TAB_LABELS = {
    "/units/": "tab_units", "/abilities/": "tab_abilities", "/promotions/": "tab_promotions",
    "/encounters/": "tab_encounters",
    "/battle/": "tab_battle",
}
KIND_LABEL_KEYS = {
    "unit": "nav_units", "ability": "nav_abilities", "status": "nav_status", "encounter": "nav_encounters",
    "spawn_table": "nav_tables", "mission": "nav_missions", "building": "nav_buildings",
    "boss_strike": "nav_boss_strike",
}
ICON_PX = {"xs": 20, "s": 28, "m": 48, "l": 96}  # rendered icon sizes; files are 96 px squares


class OutputError(RuntimeError):
    pass


class SiteWriter:
    """Writes the site into an output directory it owns, tracked by a manifest file.

    Ownership is recorded before anything else is written, so a build that crashes half-way can never
    leave a directory the next build refuses to touch. Rebuilding removes only what this tool wrote:
    after a complete build, files the new build no longer produces; after a crashed one, every leftover.
    """

    def __init__(self, out_dir: Path):
        self.out = out_dir
        self.out.mkdir(parents=True, exist_ok=True)
        self.root = out_dir.resolve()
        manifest = self.out / MANIFEST_NAME
        self.previous_status: Optional[str] = None
        if manifest.exists():
            with open(manifest, encoding="utf-8") as f:
                data = json.load(f)
            self.previous = set(data.get("files") or [])
            self.previous_status = data.get("status", "complete")  # "in-progress" means the last build crashed
        else:
            self.previous = set()
            if any(p.name != ".git" for p in self.out.iterdir()):
                raise OutputError(f"{self.out} is not empty and was not written by this tool; choose an empty --out")
        self.written: set = set()
        self.bytes = 0

    def write(self, relative: str, content: Any) -> None:
        path = self.out / relative
        path.resolve().relative_to(self.root)  # never write outside the output directory
        path.parent.mkdir(parents=True, exist_ok=True)
        data = content if isinstance(content, bytes) else content.encode("utf-8")
        with open(path, "wb") as f:
            f.write(data)
        self.written.add(relative.replace("\\", "/"))
        self.bytes += len(data)

    def begin(self) -> None:
        """Claim the directory before the first page is written."""
        with open(self.out / MANIFEST_NAME, "w", encoding="utf-8") as f:
            f.write(json.dumps({"status": "in-progress", "files": sorted(self.previous)}) + "\n")

    def finish(self) -> int:
        """Remove leftovers from the previous build, then record everything this build wrote."""
        crashed = self.previous_status == "in-progress"
        removed = 0
        if crashed:  # the last run died mid-build and listed nothing reliable: sweep the whole directory
            candidates = [p for p in self.out.rglob("*") if p.is_file()]
        else:
            candidates = [self.out / relative for relative in self.previous]
        for path in sorted(candidates, key=lambda p: len(p.parts), reverse=True):
            relative = path.relative_to(self.out).as_posix()
            if relative in self.written or relative == MANIFEST_NAME or not path.is_file():
                continue
            path.unlink()
            removed += 1
            for parent in path.parents:  # drop directories this build left empty
                if parent == self.out or any(parent.iterdir()):
                    break
                parent.rmdir()
        with open(self.out / MANIFEST_NAME, "w", encoding="utf-8") as f:
            f.write(json.dumps({"status": "complete", "files": sorted(self.written)}, indent=1) + "\n")
        return removed


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "x"


class SiteBuilder:
    def __init__(self, model: Model, out_dir: Path, url_prefix: str, builds: List[Model]):
        self.m = model
        self.builds = builds
        self.prefix = "/" + url_prefix.strip("/") if url_prefix.strip("/") else ""
        self.writer = SiteWriter(out_dir)
        self.env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(TEMPLATES)), autoescape=True,
                                      trim_blocks=True, lstrip_blocks=True, undefined=jinja2.StrictUndefined)
        from . import views  # noqa: E402 - local import avoids a cycle at module load
        for name in ("rank_table", "mod_grid", "promotion_table", "weapon_view", "ability_view", "status_view",
                     "encounter_groups", "army_units", "army_waves", "sandbox_link", "mission_objectives", "settings_rows", "interval_text",
                     "diff_field_label", "diff_value", "variant_label", "unit_group_rows", "unit_group_list",
                     "boss_strike_rows", "boss_strike_list", "building_list", "building_facts", "building_upgrade_rows", "job_rows",
                     "promotion_rows", "unit_statuses", "ability_tags", "family_options"):
            self.env.globals[name] = getattr(views, name)
        self.env.globals["ability_path"] = self.ability_path
        self.env.globals["unit_group_path"] = lambda name_key: f"/units/{self.unit_slugs[name_key]}/" if name_key in self.unit_slugs else f"/units/{model.unit_groups[name_key][0].id}/"
        self.formatters = {lang: Formatter(model, lang) for lang in (DEFAULT_LANG, OTHER_LANG)}
        for lang, formatter in self.formatters.items():  # prerequisites link to the entities they name, each language to its own pages
            formatter.site = lambda kind, ident, lang=lang: self.entity_href(kind, ident, lang)
        self.pages = 0
        self.search: Dict[str, List[dict]] = {DEFAULT_LANG: [], OTHER_LANG: []}
        self.group_slugs: Dict[str, str] = {}
        used = set()
        for name_key in sorted(model.encounter_groups):
            slug = slugify(name_key.removesuffix("_name"))
            while slug in used:
                slug += "-x"
            used.add(slug)
            self.group_slugs[name_key] = slug
        # Units that share a display name get one overview page; single versions keep their own page only.
        self.unit_slugs: Dict[str, str] = {}
        used = set()
        for name_key, group in sorted(model.unit_groups.items()):
            if len(group) < 2:
                continue
            slug = slugify(name_key.removesuffix("_name"))
            while slug in used or slug.isdigit():
                slug += "-x"
            used.add(slug)
            self.unit_slugs[name_key] = slug

    def entity_path(self, kind: str, ident: int) -> Optional[str]:
        """Site path (without the language prefix and the base) of an entity's page; None when the site has none."""
        if kind == "mission":
            return f"/missions/{ident}/" if ident in self.m.missions else None
        if kind == "encounter":
            army = self.m.encounters.get(ident)
            return f"/encounters/{self.group_slugs[army['name']]}/#e{ident}" if army else None
        if kind == "building":
            return f"/buildings/{ident}/" if ident in self.m.buildings else None
        if kind == "unit":
            unit = self.m.units.get(ident)
            return self.unit_path(unit.name_key) if unit else None
        return None

    def entity_href(self, kind: str, ident: int, lang: str) -> Optional[str]:
        """The address the pages of one language use for an entity: the url prefix and the language are included,
        so it is ready to be an href (the base is not added a second time); None when the site has no page for it."""
        path = self.entity_path(kind, ident)
        if path is None:
            return None
        return self.prefix + ("" if lang == DEFAULT_LANG else "/" + OTHER_LANG) + path

    def unit_path(self, name_key: str) -> str:
        """Site path of a unit name's page: the overview when it has several versions, else the unit itself."""
        if name_key in self.unit_slugs:
            return f"/units/{self.unit_slugs[name_key]}/"
        return f"/units/{self.m.unit_groups[name_key][0].id}/"

    @property
    def other(self) -> Dict[str, str]:
        return {DEFAULT_LANG: OTHER_LANG, OTHER_LANG: DEFAULT_LANG}

    # -- rendering ------------------------------------------------------------------------------
    def page(self, lang: str, path: str, template: str, title: str, active: str, **extra: Any) -> None:
        base = self.prefix + ("" if lang == DEFAULT_LANG else "/" + OTHER_LANG)
        other_base = self.prefix + ("" if lang == OTHER_LANG else "/" + OTHER_LANG)
        section = SECTION_OF.get(active)
        group = dict(SECTION_GROUPS).get(section, [])
        nav = [{"path": paths[0], "key": key, "active": key == section} for key, paths in SECTION_GROUPS]
        labels = {p: key for p, key, _ in SECTIONS}
        tabs = [(p, TAB_LABELS.get(p, labels[p]), p == active) for p in group] if len(group) > 1 else []
        context = {
            "m": self.m, "f": self.formatters[lang], "l": self.formatters[lang].l, "lang": lang,
            "f_alt": self.formatters[self.other[lang]],
            "base": base, "prefix": self.prefix, "switch": other_base + path, "path": path, "title": title, "nav": nav,
            "tabs": tabs,
            "slugs": self.group_slugs, "icon_px": ICON_PX, "unit_slugs": self.unit_slugs,
            **extra,
        }
        html = self.env.get_template(template).render(**context)
        relative = (path.lstrip("/") if lang == DEFAULT_LANG else OTHER_LANG + path) + "index.html"
        self.writer.write(relative, html)
        self.pages += 1

    def ability_path(self, ident: int) -> str:
        """Site path where an ability is shown: its first user's unit page (anchored), else its own page."""
        home = self.m.ability_home(ident)
        return f"/units/{home}/#a{ident}" if home is not None else f"/abilities/{ident}/"

    def entry(self, kind: str, path: str, ident: int, name_key: Optional[str], **extra: Any) -> None:
        """Add an entity to both language indexes (called once per entity, in either language)."""
        for lang, other in self.other.items():
            here, there = self.formatters[lang], self.formatters[other]
            title = {"unit": lambda: here.unit(ident), "ability": lambda: here.ability(ident),
                     "status": lambda: here.status(ident), "spawn_table": lambda: here.l("nav_tables") + f" #{ident}",
                     "mission": lambda: here.mission_title(ident), "building": lambda: here.building(ident)}
            alt = {"unit": lambda: there.unit(ident), "ability": lambda: there.ability(ident),
                   "status": lambda: there.status(ident), "spawn_table": lambda: there.l("nav_tables") + f" #{ident}",
                   "mission": lambda: there.mission_title(ident), "building": lambda: there.building(ident)}
            icon = {"unit": lambda: self.m.icon(self.m.units[ident].icon),
                    "ability": lambda: self.m.icon(self.m.abilities[ident].icon),
                    "status": lambda: self.m.icon(self.m.status_icon(ident)),
                    "building": lambda: self.m.icon(self.m.buildings[ident].menu.get("icon")) if ident in self.m.buildings else None,
                    "boss_strike": lambda: self.m.icon(self.m.boss_strikes[ident].icon) if ident in self.m.boss_strikes else None}
            self.search[lang].append({"k": kind, "u": path, "i": ident,
                                      "t": title[kind]() if kind in title else here.t(name_key),
                                      "a": alt[kind]() if kind in alt else there.t(name_key),
                                      "ic": icon[kind]() if kind in icon else None, **extra})

    def changelog(self) -> List[dict]:
        """Differences between each pair of consecutive builds, newest first."""
        pairs = []
        for older, newer in zip(self.builds, self.builds[1:]):
            changes = diff_models(older, newer)
            pairs.append({"older": older.meta["build_id"], "newer": newer.meta["build_id"], "changes": changes,
                          "by_kind": dict(sorted(Counter(c["kind"] for c in changes).items()))})
        return pairs[::-1]

    # -- pages ----------------------------------------------------------------------------------
    def build(self) -> Dict[str, Any]:
        m = self.m
        self.writer.begin()
        diffs = self.changelog() if len(self.builds) > 1 else []
        # the encounters whose units (or preset player units) stand on named cells: what the sandbox can load
        lineup_encounters = sum(1 for army in m.encounters.values()
                                if any(u.get("grid_id") is not None for u in (army.get("units") or []) + (army.get("player_units") or [])))
        for lang in (DEFAULT_LANG, OTHER_LANG):
            f = self.formatters[lang]
            register = lang == DEFAULT_LANG  # every entity goes into both search indexes exactly once
            self.page(lang, "/", "home.html", "", "/")
            for path, key, template in SECTIONS:
                extra = {"lineup_encounters": lineup_encounters, "key": key_labels(f)} if path == "/battle/" else {}
                self.page(lang, path, template, f.l(key), path, **extra)
            self.page(lang, "/changelog/", "changelog.html", f.l("nav_changelog"), "/changelog/", diffs=diffs,
                      builds=[b.meta for b in self.builds][::-1])
            self.page(lang, "/about/", "about.html", f.l("nav_about"), "/about/")
            self.page(lang, "/search/", "search.html", f.l("search_placeholder"), "/search/")

            for name_key, group in sorted(m.unit_groups.items(), key=lambda kv: kv[1][0].id):
                primary = group[0]
                for unit in group:  # every version keeps its own page and URL; the header links the siblings
                    path = f"/units/{unit.id}/"
                    overview = self.unit_path(name_key)
                    battle = field_data(m, f, unit)
                    first = None
                    if battle:  # the picture shown before the script takes over: the unit's first ability with a battlefield
                        from .views import ability_view
                        for aid in unit_abilities(unit):
                            field = ability_view(m.abilities[aid], m, f)["field"]
                            if field and field["rows"]:
                                first = field
                                break
                    self.page(lang, path, "unit.html", f.unit(unit.id), "/units/", unit=unit, group=group,
                              group_path=overview, battle=battle, battle_json=to_json(battle) if battle else "",
                              first_field=first if battle else None)
                if overview != f"/units/{primary.id}/":
                    self.page(lang, overview, "unit_group.html", f.unit(primary.id), "/units/", name_key=name_key, group=group)
                if register:
                    self.entry("unit", overview, primary.id, name_key, ids=[u.id for u in group], n=len(group))
            for ability in sorted(m.abilities.values(), key=lambda a: a.id):
                path = f"/abilities/{ability.id}/"
                home = m.ability_home(ability.id)  # abilities live on the pages of the units that have them
                if home is None:
                    self.page(lang, path, "ability.html", f.ability(ability.id), "/units/", ability=ability, static_picture=True)
                else:
                    self.page(lang, path, "redirect.html", f.ability(ability.id), "/abilities/", ability=ability, home=home)
                if register:
                    self.entry("ability", self.ability_path(ability.id), ability.id, ability.name_key)
            for status in sorted(m.status_effects.values(), key=lambda s: s.id):
                path = f"/status-effects/{status.id}/"
                self.page(lang, path, "status.html", f.status(status.id), "/status-effects/", status=status)
                if register:
                    self.entry("status", path, status.id, None)
            for name_key, army_ids in sorted(m.encounter_groups.items(), key=lambda kv: f.t(kv[0])):
                path = f"/encounters/{self.group_slugs[name_key]}/"
                # Pages are generated for every group; the list page orders them (named first, test data last).
                self.page(lang, path, "encounter.html", f.t(name_key), "/encounters/", name_key=name_key,
                          army_ids=sorted(army_ids))
                if register:
                    self.entry("encounter", path, min(army_ids), name_key)
            for table_id in sorted(m.spawn_tables):
                path = f"/spawn-tables/{table_id}/"
                self.page(lang, path, "table.html", f.l("nav_tables") + f" #{table_id}", "/spawn-tables/", table_id=table_id)
                if register:
                    self.entry("spawn_table", path, table_id, None)
            for mission in sorted(m.missions.values(), key=lambda x: x.id):
                path = f"/missions/{mission.id}/"
                self.page(lang, path, "mission.html", f.mission_title(mission.id), "/missions/", mission=mission)
                if register:
                    self.entry("mission", path, mission.id, mission.title_key)
            for building in sorted(m.buildings.values(), key=lambda b: b.id):
                path = f"/buildings/{building.id}/"
                self.page(lang, path, "building.html", f.building(building.id), "/buildings/", building=building)
                if register:
                    self.entry("building", path, building.id, building.menu.get("name"))
            for strike in sorted(m.boss_strikes.values(), key=lambda s: s.id):
                path = f"/boss-strike/{strike.id}/"
                self.page(lang, path, "boss_strike.html", f.t(strike.title_key), "/boss-strike/", strike=strike)
                if register:
                    self.entry("boss_strike", path, strike.id, strike.title_key)

        for lang in (DEFAULT_LANG, OTHER_LANG):
            payload = {"entries": sorted(self.search[lang], key=lambda e: (e["k"], e["i"]))}
            # the lineup sandbox loads its data lazily: three files per language, named in that language
            for name, battle_payload in sandbox_data(m, self.formatters[lang]).items():
                self.writer.write(f"data/{lang}/battle-{name}.json", to_json(battle_payload))
            self.writer.write("search-index.json" if lang == DEFAULT_LANG else f"{OTHER_LANG}/search-index.json",
                              json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
        for static in sorted(STATIC.iterdir()):
            self.writer.write(static.name, static.read_bytes())
        icon_dir = self.m.snapshot.path / "icons"
        for file in sorted(icon_dir.glob("*.webp")) if icon_dir.is_dir() else []:
            self.writer.write(f"icons/{file.name}", file.read_bytes())
        removed = self.writer.finish()
        return {"pages": self.pages, "bytes": self.writer.bytes, "removed_stale": removed,
                "search_entries": {lang: len(entries) for lang, entries in self.search.items()}}


def build_site(snapshot_dir: Path, out_dir: Path, url_prefix: str = "", builds_root: Optional[Path] = None) -> Dict[str, Any]:
    """Generate the site for ``snapshot_dir``; ``builds_root`` (default: its parent) supplies older builds for the diff page."""
    snapshot_dir = Path(snapshot_dir)
    model = Model(load_snapshot(snapshot_dir))
    root = builds_root or snapshot_dir.parent
    builds = []
    for candidate in sorted((p for p in root.iterdir() if (p / "meta.json").is_file()), key=snapshot_order):
        if candidate == snapshot_dir:
            builds.append(model)
        else:
            try:
                builds.append(Model(load_snapshot(candidate)))
            except Exception:  # an unreadable older snapshot must not block the current site
                continue
    return SiteBuilder(model, out_dir, url_prefix, builds).build()
