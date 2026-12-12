<div align="center">

[简体中文](README.md) · [English](README_EN.md)

# BNRR

An unofficial reference database for Battle Nations (Madrona Games remake), generated from the game's own client files.

[![Website](https://img.shields.io/badge/Website-deserthouse.github.io%2FBNRR-1f5fbf.svg)](https://deserthouse.github.io/BNRR/)
[![Release](https://img.shields.io/github/v/release/deserthouse/BNRR)](https://github.com/deserthouse/BNRR/releases)
[![CI](https://github.com/deserthouse/BNRR/actions/workflows/ci.yml/badge.svg)](https://github.com/deserthouse/BNRR/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[Website](https://deserthouse.github.io/BNRR/) · [Screenshots](#-screenshots) · [Contents](#-contents) · [Build locally](#-build-locally) · [Known limits](#-known-limits)

</div>

Everything here is unpacked from the latest version of the game files: **4.21.4** (Steam build 27308797, released 2026-12-12), extracted on 2026-12-12 — units, abilities, status effects, damage types, encounters, spawn tables, missions, player levels and global settings, shown with the game's own icons. After a game update the files are unpacked again.

## 📸 Screenshots

| Unit page: version switch, contents and stats by rank | Boss Strike page: rewards by tier |
|---|---|
| ![Unit page](docs/screenshots/unit.png) | ![Boss Strike page](docs/screenshots/boss-strike.png) |

## ✨ Contents

- **Everything comes from the game client**: config tables, localized text, code enums and icon assets. No wiki or other website is used.
- **Simplified Chinese and English**, with names taken from the game's own text.
- **Site search and list filters** run in the browser; the search index is downloaded on first use. The search box takes a bare id (`525` or `#525`); an exact name comes first; a few versions that share a name list their ids side by side ("unit #506, #525"). Each list's filter boxes say what they filter ("Class: all", "Side: all"); the ones wanted less often wait behind "More filters". On a phone each list is a stack of records, every value preceded by its column's name.
- **Requirements in words**: the unlock requirements of a building and the completion conditions of a mission's objectives name the missions, encounters, buildings and units they talk about and link to them; the config itself stays in the tooltip.
- **Versions of a unit that share a name sit together**: 494 names, 932 versions (the trainable one and enemy versions tiered by encounter level) compared side by side.
- **Abilities stay with their units**: an ability is not a page of its own. The top of a unit page is an interactive battlefield: the unit stands in the middle of its front row; click, drag or use the arrow keys on it or the landing cell to see where each ability reaches and what each cell takes (damage share and base damage switch separately, rank and same-name version can be changed; an enemy unit stands on the top side, drawn as it faces the player's units); below, one attack card per ability holds the numbers.
- **Lineup sandbox**: place any unit on either side and pick it to see its abilities' reach, or load the preset lineup of an encounter from the game (wave by wave); custom lineups can be shared by link. On a phone the field comes first and the two panels fold away; a unit picked on the field brings its panel into view.
- **Light and dark themes** follow the system and can be chosen by hand.
- **Version diff**: after a game update, extract again and every change between the two versions is listed (units, abilities, status effects, classes, settings, player levels, spawn tables, encounters, and the config tables shown as they are: buildings, jobs, missions, boss strikes and others).
- The generated site is static: no cookies, no analytics, no third-party requests.

| Section | What it covers |
|---|---|
| Units | Four pages: units, the abilities table, the promotions table, the lineup sandbox. Units: stats and kill rewards by rank, damage modifiers, SP and costs to rank up, status immunities, training and healing costs, the building that trains it, which encounters feature it; versions that share a name are compared; an interactive battlefield at the top (click, drag or use the arrow keys to move the unit or the landing cell and see, for every ability, the cells in reach and each cell's share and base damage) and below it one attack card per ability (numbers, status effects and their chances, unlock requirements). The lineup sandbox places units on both sides, loads an encounter's preset lineup and shares lineups by link. The abilities table filters by damage type and area; the promotions table lists every rank-up's SP, cost, time, rewards and requirements, comparable across units |
| Buildings | 226 buildings with descriptions, cost, footprint, upgrade table, taxes, production jobs and the units trained there; the unlock requirements name the missions and buildings they need |
| Encounters | Three pages: encounters, spawn tables, Boss Strike. Enemy composition (wave by wave for multi-wave fights, each group one tap from the lineup sandbox), level, placement, fixed rewards, missions that need it; spawn tables' player level range, respawn interval and concurrent limit; every Boss Strike event's tiers with their point requirements, rewards and progress cost |
| Missions & levels | Mission objectives, their completion conditions (naming the missions, encounters, buildings and units involved) and rewards; player levels' XP, population and encounter limits and unlocks |
| Combat data | Status effects (duration, control effects, damage taken while active, abilities that apply them, units immune to them), damage types and the modifier table by unit class, zones and battle settings |
| Version diff | Every difference between two game versions (needs two snapshots); fields under readable names, switchable to the config paths |

The top navigation holds only these groups; when a group has several pages, a row of tabs under the navigation switches between them.

## 🚀 Build locally

Requires Python 3.12 or later (verified on 3.14).

```bash
git clone https://github.com/deserthouse/BNRR.git
cd BNRR
python -m venv .venv
.venv/bin/pip install -r requirements.txt        # Windows: .venv\Scripts\pip
python -m bnrr build      # generates the site from the newest snapshot in data/builds/ into dist/
python -m bnrr serve      # preview at http://127.0.0.1:8787/ (add --port if it is taken)
```

The repository already contains four snapshots (Steam build 26921030 / game 4.21.0, Steam build 27031189 / game 4.21.1, Steam build 27106409 / game 4.21.3 and Steam build 27308797 / game 4.21.4), so the game itself is not needed to build; the version diff page is generated from them.

## ❓ Known limits

- Anything absent from the config files is absent here: the order of operations in the damage formula, drop probabilities settled by the server, and long unit descriptions.
- `spawn_percent` values in one spawn table do not add up to 100, so they are shown raw and never converted into probabilities.
- The game itself references a few names that have no text (3 unit names, the titles of 104 missions, 24 objective texts); the pages show ids or keys instead.
- One display name can belong to several units or encounters; lists tell them apart by id or key.
- Icons: the snapshot holds 1,515 game sprites. Entities whose icon the game neither defines nor ships (4 units, 1 encounter, the Projectile damage type) are shown as text only; the damage types page explains how icons are paired.
- Damage: the minimum–maximum damage the game displays comes from a formula that is not in the client configs, so the site shows the configured base value and computes no averages.
- Line of fire: a 0-3 code in the configs with no name table. The four names shown (Contact, Direct, Precise, Indirect) are the game's own strings; pairing them with the codes is this site's inference from the abilities under each code, which the attack card says.
- When a field's meaning cannot be determined from the data alone, the page shows the raw value under its field name instead of stating how the mechanic works.

## 🔄 After a game update

```bash
python -m bnrr update   # after a game update: the four steps below in one go, stopping at the first failure

python -m bnrr extract   # read-only scan of the local Steam install -> data/builds/<version>-steam-<build>/
python -m bnrr check     # validate the newest snapshot and report whether the installed game still matches it
python -m bnrr build     # rebuild; the version diff page lists every change against the previous snapshot
python -m pytest         # builds the whole site once and crawls every link; one group needs a browser engine, see below
```

Install `requirements-dev.txt` to run the tests. One group drives the built site in a real browser; it needs `pip install -r requirements-ci.txt` and `python -m playwright install --only-shell chromium` (about 300 MB once installed, kept in a cache under your home folder), and is skipped without them.

## 🛠️ How it works

```
game install ──extract──▶ data/builds/<build>/ ──model──▶ entities + reverse index ──site──▶ dist/*.html
(read-only)                 config files / localized subset / enums / icons / fingerprints
```

- The extractor only copies: config assets are stored byte for byte, localization keeps the keys the configs reference, enums come from the IL2CPP metadata, sprites are stored as 96×96 WebP.
- What a unit's damage modifiers mean (damage_mods apply to HP, armor_damage_mods to the armor; both are damage taken) follows the developer's v4.21.0 release notes, which the page says.
- The model is a pure function of the snapshot: entities, reverse indexes and referential validation.
- The site is rendered from Jinja2 templates with one stylesheet and one script, no external dependencies; the same snapshot always yields the same pages.

```
bnrr/
  gamefiles.py   finds the Steam install, reads asset bundles and sprites (read-only)
  metadata.py    reads enums from IL2CPP metadata (version 108)
  extract.py     snapshot extraction: config files, referenced localization, enums, icons, source fingerprints
  model.py       snapshot -> entities and reverse indexes, with referential validation
  diff.py        every difference between two snapshots
  site/          site generation: views, templates, stylesheet, script
tests/           pytest; the site tests build the whole site once and crawl every link
data/builds/     one snapshot per game version (configs/, localization/, enums.json, icons/)
```

Design constraints live in [AGENTS.md](AGENTS.md) (Chinese), the current state in [project_status.md](project_status.md) (Chinese), and the change history in [CHANGELOG.md](CHANGELOG.md) (Chinese).

## 🤖 AI disclosure

This project contains no human ingredients. Code, tests and documentation were written by AI (ZCode); the maintainer sets the scope and constraints and reviews the results. Game data and icon assets retain their own credits.

## ⚠️ Disclaimer

> This is a **hobby project**, provided as is, without warranties of any kind.
>
> - **Unofficial and unaffiliated**: not affiliated with or endorsed by Madrona Games. Battle Nations and related trademarks belong to their respective owners.
> - **Accuracy and timeliness are not guaranteed**: the content is a snapshot of one game build's client data (see the version in every page footer) and may no longer match the game after an update. Whatever the client configs lack is lacking here too.
> - **No commitment to further development**: the maintainer makes no promise about future updates, schedules or continued maintenance.
> - **Use at your own risk**: the maintainer is not liable for any consequence of using this content.
> - **Use is your own decision**: the maintainer is not responsible for any misuse.

## 📄 Copyright

- Game data (config values, names and text) and icon art belong to Madrona Games and are presented here as an unofficial reference only; no rights are claimed.
- This is a non-commercial fan reference. It contains neither the game nor any executable.
- If you hold rights in this material and have a concern, please open an Issue or contact the maintainer and it will be addressed.

## ⚖️ License

The code in this repository is released under the [MIT License](LICENSE). The license does not cover the game data or icons, which remain the property of their owner.

---

<div align="center">

If this project helps you, a ⭐ Star is appreciated

</div>
