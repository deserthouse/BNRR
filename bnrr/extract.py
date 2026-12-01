"""Extract the client data one game build into a committed, deterministic snapshot.

The snapshot is a faithful copy, not an interpretation: config text assets are stored byte for byte,
localization is stored as the subset of keys the configs reference, and enums come from the IL2CPP
metadata. All interpretation lives in :mod:`bnrr.model`, which is a pure function of a snapshot.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any, Dict, Iterator, List, Set

from . import gamefiles
from .gamefiles import ICON_SIZE, GameFiles, GameNotFoundError
from .metadata import Metadata

EXTRACTOR_VERSION = 7
GAME_NAMESPACES = ("MadronaGames.BattleNations",)
# Assets whose strings are presentation only (animation/sound/dialogue tables); they add thousands
# of dialogue lines without anything the database shows.
KEY_SCAN_EXCLUDES = frozenset({"dialogues", "animation_file_map", "damage_anim_config"})
# UI strings the site uses as labels although no config carries them verbatim: the game's own names.
EXTRA_KEYS = ("accuracy", "armor", "bravery", "critical", "defense", "dodge", "power", "skillpoints", "depthcharge",
              # the in-game attack tooltip's vocabulary: line of fire and its four values, prep time, ammo used
              "lineoffire", "touch", "direct", "precise", "indirect", "chargetime", "ammorequired", "attacks", "aoe")


def dump_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _string_values(value: Any) -> Iterator[str]:
    """Every string in a config, dict keys included: damage types and resources appear as keys."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from _string_values(item)
    elif isinstance(value, list):
        for item in value:
            yield from _string_values(item)


def referenced_keys(configs: List[tuple], known: Set[str]) -> List[str]:
    """Localization keys used as values by the scanned configs, plus the site's label allowlist."""
    used = set(EXTRA_KEYS) & known
    for name, raw in configs:
        if name in KEY_SCAN_EXCLUDES:
            continue
        used.update(v for v in _string_values(json.loads(raw)) if v in known)
    return sorted(used)


def extract(game_dir: Path, builds_root: Path) -> Path:
    """Snapshot the installed game; nothing is written unless every source parsed successfully."""
    files = GameFiles(game_dir)
    product, company, version = files.player_settings()
    steam_build = files.manifest.build_id if files.manifest else "unknown"
    build_id = f"{version}-steam-{steam_build}"

    configs = files.config_assets()
    localization = files.localization()
    keys = referenced_keys(configs, set(localization["en"]))
    enums = Metadata(files.metadata_path.read_bytes()).enums(GAME_NAMESPACES)
    if "MadronaGames.BattleNations.DamageType" not in enums:
        raise ValueError("the game's DamageType enum was not found; the metadata layout may have changed")
    icons = files.icons(configs)
    meta = {
        "build_id": build_id,
        "game_version": version,
        "product_name": product,
        "company": company,
        "steam_build_id": steam_build,
        "depot_manifest": files.manifest.depot_manifest if files.manifest else None,
        "extractor_version": EXTRACTOR_VERSION,
        "extracted_at_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "source_sha256": files.fingerprints(),
        "counts": {
            "configs": len(configs),
            "localization_keys": {lang: sum(1 for k in keys if k in table) for lang, table in localization.items()},
            "icons": len(icons),
        },
        "icons": {"size": ICON_SIZE, "format": "webp"},
    }

    out = builds_root / build_id
    for name, raw in configs:
        path = out / "configs" / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            f.write(raw)
    for language, table in localization.items():
        dump_json(out / "localization" / f"{language}.json", {k: table[k] for k in keys if k in table})
    dump_json(out / "enums.json", enums)
    icons_dir = out / "icons"
    icons_dir.mkdir(parents=True, exist_ok=True)
    for name, image in sorted(icons.items()):
        image.save(icons_dir / f"{name}.webp", "WEBP", **gamefiles.WEBP_OPTIONS)
    for stale in icons_dir.glob("*.webp"):  # icons this build no longer ships (all files here are ours)
        if stale.stem not in icons:
            stale.unlink()
    dump_json(out / "meta.json", meta)  # written last: its presence marks a complete snapshot
    return out
