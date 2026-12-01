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

Everything here is unpacked from the latest version of the game files: **4.21.1** (Steam build 27031189, released 2026-12-01), extracted on 2026-12-01 — units, abilities, status effects, damage types, encounters, spawn tables, missions, player levels and global settings, shown with the game's own icons. After a game update the files are unpacked again.

## 📸 Screenshots

| Unit page: version switch, contents and stats by rank | Boss Strike page: rewards by tier |
|---|---|
| ![Unit page](docs/screenshots/unit.png) | ![Boss Strike page](docs/screenshots/boss-strike.png) |

## ✨ Contents

- **Everything comes from the game client**: config tables, localized text, code enums and icon assets. No wiki or other website is used.
- **Simplified Chinese and English**, with names taken from the game's own text.
- **Site search and list filters** run in the browser; the search index is downloaded on first use.
- **Versions of a unit that share a name sit together**: 494 names, 932 versions (the trainable one and enemy versions tiered by encounter level) compared side by side.
- **Abilities stay with their units**: an ability is not a page of its own but an attack card — range as a table by row, area drawn on the whole battlefield (cells in reach outlined, damaged cells amber with their share, landing cell red), hits, cooldown and line of fire at a glance.
- **Light and dark themes** follow the system and can be chosen by hand.
- **Version diff**: after a game update, extract again and every change between the two versions is listed (units, abilities, status effects, classes, settings, player levels, spawn tables, encounters, and the config tables shown as they are: buildings, jobs, missions, boss strikes and others).
- The generated site is static: no cookies, no analytics, no third-party requests.

| Section | What it covers |
|---|---|
| Units | Stats and kill rewards by rank, damage modifiers, SP and costs to rank up, weapons and abilities, status immunities, training and healing costs, the building that trains it, which encounters feature it; versions that share a name are compared |
| Abilities | Shown on the unit page, one attack card per ability: a table of which enemy rows the attack reaches from the attacker's front / middle / back row, hits per use, line of fire, attack, crit chance, armor piercing, cooldown, prep time, a picture of the whole battlefield with the unit in its front row (the enemy cells it reaches, the cells a hit damages with their share of the damage), applied status effects and their chances, unlock requirements; plus one table of all abilities filterable by damage type and area |
| Status effects | Duration, control effects, damage taken while active, abilities that apply it, units immune to it |
| Damage types | Every type and the damage modifier table by unit class |
| Encounters | Enemy composition (wave by wave for multi-wave fights), level, placement, fixed rewards, spawn tables that contain it, missions that need it |
| Spawn tables | Player level range, respawn interval, concurrent limit, encounter composition |
| Missions / player levels / settings | Objectives and rewards; XP, population and encounter limits; raw battle and encounter parameters |
| Buildings | 225 buildings with descriptions, cost, footprint, upgrade table, taxes, production jobs and the units trained there |
| Boss Strike | Every tier's point requirements, rewards and progress cost for each configured event |
| Promotions | SP, cost, time, rewards and requirements of every rank-up, comparable across units |
| Version diff | Every difference between two game versions (needs two snapshots) |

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

The repository already contains two snapshots (Steam build 26921030 / game 4.21.0 and Steam build 27031189 / game 4.21.1), so the game itself is not needed to build; the version diff page is generated from them.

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
python -m pytest         # about 4 minutes: builds the whole site once and crawls every link
```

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
