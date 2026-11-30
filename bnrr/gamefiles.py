"""Locate the installed game and read the client files the database is built from.

Everything here is read-only: the game directory is never modified.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

try:
    import winreg
except ImportError:  # the game ships for Windows only; elsewhere (CI runners) there is no Steam registry
    winreg = None

STEAM_APP_ID = 251670
GAME_DATA_DIR = "BattleNations_Data"
ENV_GAME_DIR = "BNRR_GAME_DIR"

# Site language code -> fragment of the Addressables bundle holding that language's string table.
LANGUAGE_BUNDLES = {
    "en": "localization-string-tables-english",
    "zh-hans": "localization-string-tables-chinese(simplified)(zh-hans)",
}
SHARED_TABLE_BUNDLE = "localization-assets-shared"
CONFIGS_BUNDLE = "configs_assets"
# Icon packs: every sprite of the small packs is exported; the large packs are only searched for
# the few icons that configs reference but the small packs do not contain.
ICON_PACKS = (
    "uniticons_assets", "abilities_assets", "statuseffects_assets", "damageicons_assets",
    "encountericons_assets", "missionicons_assets", "resources_assets", "unitstats_assets",
)
LARGE_ICON_PACKS = ("buildingicons_assets", "npcicons_assets", "uniticonsback_assets", "jobicons_assets",
                    "/ui_assets_all_")  # the leading slash pins the file name: "vectorui_assets" also matches
ICON_CONFIGS = ("battle_units", "battle_abilities", "status_effect_families_config", "battle_encounters",
                "battle_config", "boss_strike_config", "compositions", "job_info")  # configs whose icons the site shows
ICON_KEYS = {"icon", "ui_icon", "effect_icon", "reward_image", "mission_icon", "status_effect_icon"}  # fields naming a sprite
ICON_SIZE = 96  # icons are centred on a square canvas of this size, in pixels
WEBP_OPTIONS = {"quality": 85, "method": 4}  # method 6 is ~50x slower for a ~2% smaller file

_ACF_PAIR = re.compile(r'"(?P<key>[^"]+)"\s+"(?P<value>[^"]*)"')


class GameNotFoundError(FileNotFoundError):
    pass


@dataclass(frozen=True)
class SteamManifest:
    build_id: str
    depot_manifest: str
    installdir: str
    name: str


def parse_appmanifest(text: str) -> SteamManifest:
    pairs = _ACF_PAIR.findall(text)
    values = {}
    for key, value in pairs:
        values.setdefault(key, value)
    manifest = re.search(r'"manifest"\s+"(\d+)"', text)
    if "buildid" not in values or "installdir" not in values or not manifest:
        raise ValueError("appmanifest is missing buildid, installdir or depot manifest")
    return SteamManifest(values["buildid"], manifest.group(1), values["installdir"], values.get("name", ""))


def _steam_install_dirs() -> List[Path]:
    """Steam client folders to search: the ones the registry names, then the default location."""
    if winreg is None:
        return []
    roots = []
    for hive, key_path in (
        (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam"),
    ):
        for value_name in ("SteamPath", "InstallPath"):
            try:
                with winreg.OpenKey(hive, key_path) as key:
                    value, _ = winreg.QueryValueEx(key, value_name)
                if value:
                    roots.append(Path(value))
            except OSError:
                continue
    roots.append(Path(r"C:\Program Files (x86)\Steam"))
    return roots


def find_game_dirs() -> List[Path]:
    """Return every Steam library copy of Battle Nations found on this machine."""
    found = []
    for root in _steam_install_dirs():
        vdf = root / "steamapps" / "libraryfolders.vdf"
        libraries = [root]
        if vdf.exists():
            libraries += [Path(m.replace("\\\\", "\\")) for m in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text(encoding="utf-8"))]
        for library in libraries:
            acf = library / "steamapps" / f"appmanifest_{STEAM_APP_ID}.acf"
            if not acf.exists():
                continue
            try:
                manifest = parse_appmanifest(acf.read_text(encoding="utf-8", errors="replace"))
            except ValueError:
                continue
            game_dir = library / "steamapps" / "common" / manifest.installdir
            if (game_dir / GAME_DATA_DIR).is_dir():
                found.append(game_dir)
    return sorted(set(found))


def resolve_game_dir(explicit: Optional[str] = None) -> Path:
    """Pick the game directory: explicit argument, environment variable, or a single Steam copy."""
    import os

    if explicit:
        path = Path(explicit)
        if not (path / GAME_DATA_DIR).is_dir():
            raise GameNotFoundError(f"{path} does not contain {GAME_DATA_DIR}")
        return path
    if os.environ.get(ENV_GAME_DIR):
        return resolve_game_dir(os.environ[ENV_GAME_DIR])
    candidates = find_game_dirs()
    if not candidates:
        raise GameNotFoundError("Battle Nations was not found in any Steam library; pass --game-dir")
    if len(candidates) > 1:
        raise GameNotFoundError("multiple copies found, pass --game-dir: " + ", ".join(map(str, candidates)))
    return candidates[0]


class GameFiles:
    """Read access to the files of one installed copy of the game."""

    def __init__(self, game_dir: Path):
        self.game_dir = Path(game_dir)
        self.data_dir = self.game_dir / GAME_DATA_DIR
        self.aa_dir = self.data_dir / "StreamingAssets" / "aa" / "StandaloneWindows64"
        self.metadata_path = self.data_dir / "il2cpp_data" / "Metadata" / "global-metadata.dat"
        self.manifest: Optional[SteamManifest] = None
        acf = self.game_dir.parent.parent.parent / "steamapps" / f"appmanifest_{STEAM_APP_ID}.acf"
        if acf.exists():
            try:
                self.manifest = parse_appmanifest(acf.read_text(encoding="utf-8", errors="replace"))
            except ValueError:
                self.manifest = None

    def _bundle(self, fragment: str) -> Path:
        """The one bundle whose file name contains fragment; a leading "/" anchors it to the start of the name."""
        pattern = f"{fragment.lstrip('/')}*.bundle" if fragment.startswith("/") else f"*{fragment}*.bundle"
        matches = sorted(self.aa_dir.glob(pattern))
        if len(matches) != 1:
            raise FileNotFoundError(f"expected exactly one bundle matching {fragment!r} in {self.aa_dir}, found {len(matches)}")
        return matches[0]

    def player_settings(self) -> Tuple[str, str, str]:
        """Return (product name, company, game version) from Unity's PlayerSettings."""
        import UnityPy

        env = UnityPy.load(str(self.data_dir / "globalgamemanagers"))
        for obj in env.objects:
            if obj.type.name == "PlayerSettings":
                # Unity 6000.6 PlayerSettings reads 4 bytes short of the typetree size; the fields we
                # need sit before that, so the strict size check is skipped deliberately.
                data = obj.read(check_read=False)
                return data.productName, data.companyName, data.bundleVersion
        raise ValueError("PlayerSettings not found in globalgamemanagers")

    def config_assets(self) -> List[Tuple[str, bytes]]:
        """All JSON text assets of the configs bundle as (name, raw bytes), sorted by name."""
        import UnityPy

        assets = []
        for obj in UnityPy.load(str(self._bundle(CONFIGS_BUNDLE))).objects:
            if obj.type.name != "TextAsset":
                continue
            data = obj.read()
            raw = data.m_Script if isinstance(data.m_Script, bytes) else data.m_Script.encode("utf-8")
            json.loads(raw)  # raises if an asset is not JSON; everything downstream relies on that
            assets.append((data.m_Name, raw))
        return sorted(assets)

    def localization(self, languages: Iterable[str] = LANGUAGE_BUNDLES) -> Dict[str, Dict[str, str]]:
        """Return {language: {key: text}} for the requested languages (missing keys are omitted)."""
        import UnityPy

        key_by_id = {}
        for obj in UnityPy.load(str(self._bundle(SHARED_TABLE_BUNDLE))).objects:
            if obj.type.name == "MonoBehaviour":
                tree = obj.read_typetree()
                for entry in tree.get("m_Entries") or []:
                    key_by_id[entry["m_Id"]] = entry["m_Key"]
        result = {}
        for language in languages:
            table = {}
            for obj in UnityPy.load(str(self._bundle(LANGUAGE_BUNDLES[language]))).objects:
                if obj.type.name != "MonoBehaviour":
                    continue
                tree = obj.read_typetree()
                for entry in tree.get("m_Entries") or tree.get("m_TableData") or []:
                    key = key_by_id.get(entry["m_Id"])
                    if key is not None:
                        table[key] = entry["m_Localized"]
            if not table:
                raise ValueError(f"no string table entries found for language {language!r}")
            result[language] = table
        return result

    def icons(self, configs: List[Tuple[str, bytes]]) -> Dict[str, Any]:
        """All icon sprites as {sprite name: square RGBA image}, ready to be written as icons.

        Config fields that name an icon (ICON_KEYS) but match nothing in the small packs are looked
        up in the large packs, where some icons exist only as a loose texture.
        """
        from PIL import Image
        import UnityPy
        from UnityPy.export import SpriteHelper

        def square(image: Any) -> Any:
            image = image.convert("RGBA")
            image.thumbnail((ICON_SIZE, ICON_SIZE), Image.LANCZOS)
            canvas = Image.new("RGBA", (ICON_SIZE, ICON_SIZE), (0, 0, 0, 0))
            canvas.paste(image, ((ICON_SIZE - image.width) // 2, (ICON_SIZE - image.height) // 2))
            return canvas

        result: Dict[str, Any] = {}
        for pack in ICON_PACKS:
            for obj in UnityPy.load(str(self._bundle(pack))).objects:
                if obj.type.name == "Sprite":
                    sprite = obj.read()
                    result[sprite.m_Name] = square(SpriteHelper.get_image_from_sprite(sprite))

        wanted = self.referenced_icon_names(configs) - set(result)
        for pack in LARGE_ICON_PACKS:
            if not wanted:
                break
            loose: Dict[str, Any] = {}
            for obj in UnityPy.load(str(self._bundle(pack))).objects:
                kind = obj.type.name
                if kind == "Sprite":
                    sprite = obj.read()
                    if sprite.m_Name in wanted:
                        result[sprite.m_Name] = square(SpriteHelper.get_image_from_sprite(sprite))
                elif kind == "Texture2D":
                    data = obj.read()
                    if data.m_Name in wanted:
                        loose[data.m_Name] = data
            for name, texture in loose.items():  # only when no sprite of that name exists here
                result.setdefault(name, square(texture.image))
            wanted -= set(result)
        return result

    @staticmethod
    def referenced_icon_names(configs: List[Tuple[str, bytes]]) -> Set[str]:
        names: Set[str] = set()

        def walk(value: Any) -> None:
            if isinstance(value, dict):
                for key, item in value.items():
                    if key in ICON_KEYS and isinstance(item, str):
                        names.add(item)
                    else:
                        walk(item)
            elif isinstance(value, list):
                for item in value:
                    walk(item)

        for name, raw in configs:
            if name in ICON_CONFIGS:
                walk(json.loads(raw))
        return names

    def fingerprints(self, languages: Iterable[str] = LANGUAGE_BUNDLES) -> Dict[str, str]:
        """SHA-256 of every source file the extraction reads (relative to the game directory)."""
        paths = [self._bundle(CONFIGS_BUNDLE), self._bundle(SHARED_TABLE_BUNDLE), self.metadata_path]
        paths += [self._bundle(LANGUAGE_BUNDLES[lang]) for lang in languages]
        paths += [self._bundle(pack) for pack in ICON_PACKS]
        result = {}
        for path in paths:
            digest = hashlib.sha256()
            with open(path, "rb") as f:
                for block in iter(lambda: f.read(1 << 20), b""):
                    digest.update(block)
            result[path.relative_to(self.game_dir).as_posix()] = digest.hexdigest()
        return result
