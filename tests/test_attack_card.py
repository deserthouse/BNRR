"""The attack card: line of fire, hits per use and the battlefield picture (the unit in its front row, the cells
it reaches, the cells a hit damages), read off the client data."""
from __future__ import annotations

import re

from bnrr.site.labels import Formatter
from bnrr.site.views import ability_tags, ability_view, attack_tiles, battlefield, splash_board


def test_line_of_fire_codes_pair_with_the_game_names_in_order(model):
    """line_of_fire is a bare 0-3 code. The pairing with the game's four names rests on the abilities
    under each code; these checks are that evidence, so a data change that breaks it is noticed."""
    for code, key in enumerate(("touch", "direct", "precise", "indirect")):
        assert model.line_of_fire_key(code) == key
        assert model.text(key, "en") == ("Contact", "Direct", "Precise", "Indirect")[code]
    assert model.line_of_fire_key(None) is None and model.line_of_fire_key(9) is None
    by_code = {code: [a for a in model.abilities.values() if a.stats["line_of_fire"] == code] for code in range(4)}
    assert {code: len(abilities) for code, abilities in by_code.items()} == {0: 77, 1: 158, 2: 71, 3: 282}
    # nearly only the indirect code keeps a minimum distance from its target (one artillery spit does too)
    assert all(a.stats["min_range"] == 1 for code in (0, 1) for a in by_code[code])
    assert [a.id for a in by_code[2] if a.stats["min_range"] > 1] == [579]
    assert sum(1 for a in by_code[3] if a.stats["min_range"] > 1) == 32
    # the Trooper's rifle is the game's plain direct fire
    assert model.line_of_fire_key(model.abilities[216].stats["line_of_fire"]) == "direct"


def test_range_matrix_counts_rows_from_the_attacker(model):
    assert model.rows_per_side == 3  # every battlefield layout is 3 rows deep on each side
    artillery = model.range_matrix({"min_range": 2, "max_range": 5, "attack_direction": 1})
    assert [cell[0] for cell in artillery["cells"][0]] == [1, 2, 3]  # distances from the front row
    assert artillery["cells"][0][0] == (1, False, True)  # the adjacent enemy row is too close
    assert all(reach for line in artillery["cells"][1:] for _, reach, _ in line)
    rifle = model.range_matrix({"min_range": 1, "max_range": 2, "attack_direction": 1})
    assert [[reach for _, reach, _ in line] for line in rifle["cells"]] == [[True, True, False], [True, False, False], [False, False, False]]
    assert model.range_matrix({"min_range": 1, "max_range": 5, "attack_direction": 1})["all"] is True
    assert model.range_matrix({"min_range": 1, "max_range": 5, "attack_direction": 2}) is None  # back-facing


def test_hits_are_shots_times_attacks_and_tags_follow_the_configs(model):
    double = model.abilities[218]  # the Trooper's Double Shot: two attacks of one shot
    assert (double.stats["shots_per_attack"], double.stats["attacks_per_use"]) == (1, 2)
    assert model.attack_pattern(double.stats)["hits"] == 2
    assert model.attack_pattern(model.abilities[1].stats) == {
        "fixed": False, "random": False, "multi": False, "splash": True, "back": False, "hits": 4}
    assert model.attack_pattern(model.abilities[4].stats)["fixed"] is True  # Stinging Gas: a fixed area
    assert model.attack_pattern(model.abilities[2].stats)["random"] is True  # Low Yo-Yo drops at random
    assert model.attack_pattern(model.abilities[5].stats) == {  # Air Raid: many tiles, each with a splash
        "fixed": False, "random": False, "multi": True, "splash": True, "back": False, "hits": 1}
    assert model.attack_pattern(model.abilities[106].stats)["back"] is True


def flag(bf, row, name):
    """One flag of one row of the picture over its cells; the back row's corners do not exist."""
    return "".join(" " if cell is None else "1" if cell[name] else "." for cell in bf["rows"][row]["cells"])


def values(bf, row):
    return [None if cell is None else cell["value"] for cell in bf["rows"][row]["cells"]]


def test_battlefield_shows_the_unit_its_reach_and_the_damage(model):
    """Six rows: the enemy's back, middle and front rows, then our front, middle and back rows, the unit in the
    middle of our front row. A side has thirteen cells (the back row only its three middle ones). Enemy cells in
    reach are flagged, cells inside the minimum range too, damaged cells carry their share of the damage and the
    landing cell is marked."""
    f = Formatter(model, "zh-hans")
    shoot = battlefield(model.abilities[216].stats, model, f)  # the Trooper's rifle: 1-2, one target cell
    assert [row["label"] for row in shoot["rows"]] == ["敌方后排", "敌方中排", "敌方前排", "己方前排", "己方中排", "己方后排"]
    assert (flag(shoot, 3, "unit"), flag(shoot, 0, "unit")) == ("..1..", " ... ")
    assert (flag(shoot, 0, "range"), flag(shoot, 1, "range"), flag(shoot, 2, "range")) == (" ... ", "11.11", "11111")
    assert flag(shoot, 1, "target") == "..1.." and flag(shoot, 1, "hit") == "..1.." and values(shoot, 1) == [None] * 5
    assert [kind for kind, _ in shoot["key"]] == ["range", "uniform", "target"] and shoot["splash"] is None

    shell = battlefield(model.abilities[77].stats, model, f)  # artillery: 2-5, the splash lands on the middle row
    assert (flag(shell, 0, "range"), flag(shell, 1, "range"), flag(shell, 2, "near")) == (" 1.1 ", "1...1", "11.11")
    assert flag(shell, 2, "range") == "....."  # the adjacent row cannot be targeted, only splashed
    assert values(shell, 0) == [None, None, "25%", None, None] and values(shell, 1) == [None, "25%", "100%", "25%", None]
    assert values(shell, 2) == [None, None, "25%", None, None] and flag(shell, 1, "target") == "..1.."
    assert [kind for kind, _ in shell["key"]] == ["range", "near", "target"]

    gas = battlefield(model.abilities[4].stats, model, f)  # Stinging Gas: a fixed block covering the whole enemy side
    assert (flag(gas, 0, "hit"), flag(gas, 1, "hit"), flag(gas, 2, "hit")) == (" 111 ", "11111", "11111")
    assert all(flag(gas, row, "target") == (" ... " if row == 0 else ".....") for row in range(3))
    assert dict(gas["key"])["clipped"] == "另有 32 格落在敌方场地之外"

    raid = battlefield(model.abilities[5].stats, model, f)  # Air Raid: a spread of cells, each splashing sideways
    assert (flag(raid, 0, "hit"), flag(raid, 1, "hit"), flag(raid, 2, "hit")) == (" 1.1 ", "1.1.1", ".1.1.")
    assert flag(raid, 1, "target") == "..1.." and dict(raid["key"])["clipped"] == "另有 14 格落在敌方场地之外"  # 4 off the board, 3 on our own front row
    assert [[cell["value"] for cell in row["cells"]] for row in raid["splash"]["rows"]] == [["20%", "100%", "20%"]]

    yo_yo = battlefield(model.abilities[2].stats, model, f)  # Low Yo-Yo: random drops, the weights in the cells
    assert values(yo_yo, 1) == [None, 50, 82, 50, None] and flag(yo_yo, 1, "target") == "..1.."
    assert "weight" in dict(yo_yo["key"]) and yo_yo["splash"] is not None

    flame = battlefield(model.abilities[172].stats, model, f)  # Deep Flame: one column ahead, falling off with distance
    assert [values(flame, row)[2] for row in range(3)] == ["85%", "100%", "100%"] and dict(flame["key"])["clipped"] == "另有 1 格落在敌方场地之外"

    far = battlefield(model.abilities[261].stats, model, f)  # minimum range 4: nothing in reach from the front row
    assert all(flag(far, row, "near") == (" 111 " if row == 0 else "11111") and flag(far, row, "range") == (" ... " if row == 0 else ".....") for row in range(3))
    assert "unreachable" in dict(far["key"])


def test_a_back_facing_attack_gets_its_bare_shape(model):
    f = Formatter(model, "zh-hans")
    back = battlefield(model.abilities[106].stats, model, f)  # no row geometry to anchor to
    assert back["rows"] is None and len(back["shape"]["rows"]) == 1
    assert [None if cell is None else cell["kind"] for cell in back["shape"]["rows"][0]["cells"]] == ["hit"] * 4 + ["target"] + ["hit"] * 4


def test_splash_board_shows_the_tile_hit_and_its_neighbours(model):
    machine_gun = splash_board(model.abilities[1].stats)
    kinds = [[None if cell is None else cell["kind"] for cell in row["cells"]] for row in machine_gun["rows"]]
    assert kinds == [[None, "hit", None], ["hit", "target", "hit"], [None, "hit", None]]
    assert machine_gun["rows"][1]["cells"][1]["value"] == "100%" and machine_gun["rows"][0]["cells"][1]["value"] == "25%"
    air_raid = splash_board(model.abilities[5].stats)  # only the neighbours left and right of the tile hit
    assert [[cell["value"] for cell in row["cells"]] for row in air_raid["rows"]] == [["20%", "100%", "20%"]]
    assert splash_board(model.abilities[216].stats) is None  # no splash


def card(site, model, ident, lang=""):
    """The attack card of an ability as rendered on the page of the unit that hosts it."""
    page = (site / lang / "units" / str(model.ability_home(ident)) / "index.html").read_text(encoding="utf-8")
    assert f'id="a{ident}"' in page, ident
    tail = page.split(f'id="a{ident}"', 1)[1]
    return tail.split('class="ability-card"', 1)[0]


def test_attack_cards_render_on_the_unit_pages(model, site):
    zh = card(site, model, 216)  # the Trooper's Shoot
    for needle in ("直瞄射击", "伤害段数", "×1", "1–2", "冷却", "暴击率", "5%"):
        assert needle in zh, needle
    tile_block = zh.split('<dl class="tiles">', 1)[1].split("</dl>", 1)[0]  # the order the wikis list an attack in
    assert tile_block.index("射程") < tile_block.index("武器射击方法") < tile_block.index("攻击力") < tile_block.index("暴击率") \
        < tile_block.index("穿甲") < tile_block.index("伤害段数")
    assert 'class="grid matrix"' in zh  # the row-by-row table sits in the folded notes
    assert 'class="field"' not in zh and "field-key" not in zh  # the page's one battlefield sits above the cards
    yo_yo = card(site, model, 2)
    assert "随机落点" in yo_yo and "溅射" in yo_yo and "数字是落点权重" not in yo_yo
    back = card(site, model, 106)
    assert "后向" in back and "触碰打击" in back and "敌方后排" not in back
    english = card(site, model, 77, "en")
    assert "Indirect" in english and "Enemy Middle" not in english
    double = card(site, model, 218)  # the Trooper's Double Shot, on the Trooper's page
    assert "×2" in double and "每轮 1 发 × 2 轮" in double and "1–2" in double
    assert 'href="/units/506/#a218"' in (site / "abilities" / "218" / "index.html").read_text(encoding="utf-8")
    index = (site / "abilities" / "index.html").read_text(encoding="utf-8")
    assert "段数" in index and 'data-area="splash' in index and 'data-key="area"' in index
    # the page's field is the server-drawn picture of the unit's first ability, with its key
    page = (site / "units" / "500" / "index.html").read_text(encoding="utf-8")
    lab = page.split('<div class="battle-lab"', 1)[1]
    assert lab.count('class="cell enemy hit"') == 8 and lab.count(' hit target"') == 1 and "落点" in lab


def test_tile_data_stays_reachable_without_cluttering_the_picture(model, site):
    """The picture and its key carry no raw field names; every tile's config numbers sit in a folded table instead."""
    flame = card(site, model, 172)  # Deep Flame: four cells ahead
    page = (site / "units" / "32" / "index.html").read_text(encoding="utf-8")
    lab = page.split('<div class="battle-lab"', 1)[1]
    shown = lab.split('<script type="application/json"', 1)[0].split("<details", 1)[0]  # the markup, not the script's data
    assert not re.search(r"damage_percent|\border\b|weight|target_area", shown)
    assert 'class="field-key"' in shown and 'class="battle-data"' in lab  # the picture shows the first ability; the script switches
    assert flame.count('<th scope="col">pos</th>') == 1 and "damage_percent" in flame and "<td>55</td>" in flame and "<td>4</td>" in flame
    f = Formatter(model, "zh-hans")
    view = ability_view(model.abilities[4], model, f)
    assert len(view["tiles_raw"]) == 45 and view["tiles_raw"][0] == ("(-4, -5)", "100", "—", "1")  # far row first, left to right
    assert dict(ability_view(model.abilities[5], model, f)["area_fields"])["target_type"] == 2
    assert dict(ability_view(model.abilities[4], model, f)["area_fields"])["target_type"] == 1


def test_abilities_live_on_unit_pages_and_old_addresses_redirect(model, site):
    """An ability is shown on the page of a unit that has it; /abilities/<id>/ still resolves there."""
    unused = sorted(a.id for a in model.abilities.values() if not a.user_unit_ids)
    assert len(unused) == 24 and unused[:4] == [14, 16, 33, 34]
    # the trainable version of the lowest id hosts an ability; a generic attack shared by many units
    # (Shoot: 22 units) lands on the first of them, never on a redirect loop
    assert model.ability_home(218) == 506 and model.ability_home(4) == 8
    shoot_users = model.abilities[216].user_unit_ids
    assert model.ability_home(216) == min(u for u in shoot_users if model.units[u].side == 1)
    for ability in sorted(model.abilities.values(), key=lambda a: a.id):
        page = (site / "abilities" / str(ability.id) / "index.html").read_text(encoding="utf-8")
        home = model.ability_home(ability.id)
        if home is None:  # no unit has it: it keeps a page of its own and says so
            assert "没有任何单位使用这个技能" in page and f'id="a{ability.id}"' in page, ability.id
            assert 'http-equiv="refresh"' not in page
        else:
            assert f'content="0; url=/units/{home}/#a{ability.id}"' in page, ability.id
            assert f'id="a{ability.id}"' in (site / "units" / str(home) / "index.html").read_text(encoding="utf-8")
            assert 'class="ability-card"' not in page  # a redirect, not a second copy of the card
    english = (site / "en" / "abilities" / "216" / "index.html").read_text(encoding="utf-8")
    assert f'url=/en/units/{model.ability_home(216)}/#a216' in english
    # every ability a unit has is a card on that unit's page, PvP-only ones included
    helicopter = (site / "units" / "9" / "index.html").read_text(encoding="utf-8")
    for weapon in model.units[9].weapons:
        for ident in weapon.ability_ids + weapon.pvp_ability_ids:
            assert f'id="a{ident}"' in helicopter, ident


def test_tiles_and_tags_for_a_known_ability(model):
    f = Formatter(model, "zh-hans")
    tiles = attack_tiles(model.abilities[4].stats, model, f)
    assert [t["label"] for t in tiles] == ["射程", "武器射击方法", "攻击力", "暴击率", "穿甲", "伤害段数", "冷却", "准备时间"]
    by_label = {t["label"]: t for t in tiles}
    assert by_label["射程"]["value"] == "1–5"
    assert by_label["伤害段数"]["value"] == "×1" and by_label["伤害段数"]["note"] == "每轮 1 发 × 1 轮"
    assert by_label["武器射击方法"]["value"] == "间瞄射击"
    assert by_label["准备时间"]["value"] == "5 回合" and by_label["暴击率"]["value"] == "0%"
    assert "使用弹药" not in by_label  # zero: left out
    assert [key for key, _ in ability_tags(model.abilities[5].stats, model, f)] == ["multi", "splash"]
    assert [key for key, _ in ability_tags(model.abilities[2].stats, model, f)] == ["random", "splash"]
    assert ability_tags(model.abilities[216].stats, model, f) == []  # a single-target shot needs no tag
    sprayed = ability_view(model.abilities[13], model, f)["field"]  # a splash with a single target cell
    assert values(sprayed, 1)[2] == "100%" and values(sprayed, 0)[2] == "25%"
    assert flag(ability_view(model.abilities[216], model, f)["field"], 1, "target") == "..1.."
