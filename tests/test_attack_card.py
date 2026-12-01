"""The attack card: line of fire, hits per use, range by rows and the tile picture on the enemy half, read off
the client data."""
from __future__ import annotations

import re

from bnrr.site.labels import Formatter
from bnrr.site.views import ability_tags, ability_view, attack_board, attack_tiles, splash_board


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


def kinds(board, row):
    return [None if cell is None else cell["kind"] for cell in board["rows"][row]["cells"]]


def test_attack_board_lays_the_tiles_on_the_enemy_half(model):
    """The picture is the enemy half (three rows of five) with the attack's tiles on it: the chosen tile
    red, the other tiles amber, what falls outside the half dashed."""
    raid = attack_board(model.abilities[5].stats, model)  # Air Raid: a 21-tile spread centred on the chosen tile
    assert (raid["framed"], raid["fixed"], raid["numbers"]) == (True, False, None)  # every tile takes the full damage: no numbers
    assert [row["label"] for row in raid["rows"]] == [None, "back", "mid", "front", None] and (raid["x0"], raid["x1"]) == (-4, 4)
    assert kinds(raid, 2) == ["off", None, "hit", "plain", "target", "plain", "hit", None, "off"]  # the middle row
    assert kinds(raid, 0) == [None, None, "off", None, "off", None, "off", None, "off"]  # beyond the enemy's back row
    assert (raid["total"], raid["on_board"], raid["overflow"]) == (21, 7, True)

    gas = attack_board(model.abilities[4].stats, model)  # Stinging Gas: a fixed 5 x 9 block in front of the attacker
    assert (gas["framed"], gas["fixed"]) == (True, True) and len(gas["rows"]) == 5
    assert kinds(gas, 3) == ["off", "off", "hit", "hit", "hit", "hit", "hit", "off", "off"]  # the enemy's back row
    assert kinds(gas, 4) == kinds(gas, 3) and gas["rows"][4]["label"] == "front"
    assert (gas["total"], gas["on_board"]) == (45, 15)

    flame = attack_board(model.abilities[172].stats, model)  # Deep Flame: one column ahead, falling off with distance
    assert flame["numbers"] == "pct" and (flame["x0"], flame["x1"]) == (-2, 2)  # the whole half is drawn, the column sits in its middle
    assert [(kinds(flame, r)[2], flame["rows"][r]["cells"][2]["value"]) for r in range(4)] == [
        ("off", 55), ("hit", 85), ("hit", 100), ("hit", 100)]  # from beyond the back row down to the front row
    assert (flame["total"], flame["on_board"]) == (4, 3)

    yo_yo = attack_board(model.abilities[2].stats, model)  # Low Yo-Yo: three candidate tiles with their weights
    assert yo_yo["numbers"] == "weight" and [row["label"] for row in yo_yo["rows"]] == ["back", "mid", "front"]
    assert kinds(yo_yo, 1) == ["plain", "hit", "target", "hit", "plain"]
    assert [cell["value"] for cell in yo_yo["rows"][1]["cells"]] == [None, 50, 82, 50, None]

    back = attack_board(model.abilities[106].stats, model)  # back-facing: no row geometry, just the shape
    assert (back["framed"], len(back["rows"]), back["on_board"]) == (False, 1, 9)
    assert kinds(back, 0) == ["hit"] * 4 + ["target"] + ["hit"] * 4
    assert attack_board(model.abilities[216].stats, model) is None  # one target tile: no picture


def test_splash_board_shows_the_tile_hit_and_its_neighbours(model):
    machine_gun = splash_board(model.abilities[1].stats)
    assert kinds(machine_gun, 0) == [None, "hit", None] and kinds(machine_gun, 1) == ["hit", "target", "hit"]
    assert machine_gun["rows"][1]["cells"][1]["value"] == 100 and machine_gun["rows"][0]["cells"][1]["value"] == 25
    air_raid = splash_board(model.abilities[5].stats)  # only the neighbours left and right of the tile hit
    assert len(air_raid["rows"]) == 1 and kinds(air_raid, 0) == ["hit", "target", "hit"]
    assert [cell["value"] for cell in air_raid["rows"][0]["cells"]] == [20, 100, 20]
    assert splash_board(model.abilities[216].stats) is None  # no splash


def card(site, model, ident, lang=""):
    """The attack card of an ability as rendered on the page of the unit that hosts it."""
    page = (site / lang / "units" / str(model.ability_home(ident)) / "index.html").read_text(encoding="utf-8")
    assert f'id="a{ident}"' in page, ident
    tail = page.split(f'id="a{ident}"', 1)[1]
    return tail.split('class="ability-card"', 1)[0]


def test_attack_cards_render_on_the_unit_pages(model, site):
    zh = card(site, model, 216)  # the Trooper's Shoot
    for needle in ("能打到哪几行", "直瞄射击", "伤害段数", "×1", "1–2", "冷却", "前排", "暴击率", "5%"):
        assert needle in zh, needle
    assert 'class="ok"' in zh and 'class="far"' in zh and "射程覆盖全部行距" not in zh
    tile_block = zh.split('<dl class="tiles">', 1)[1].split("</dl>", 1)[0]  # the order the wikis list an attack in
    assert tile_block.index("射程") < tile_block.index("武器射击方法") < tile_block.index("攻击力") < tile_block.index("暴击率") \
        < tile_block.index("穿甲") < tile_block.index("伤害段数")
    gas = card(site, model, 4)  # Stinging Gas: a fixed area in front of the attacker
    assert gas.count('<td class="tile-cell hit">') == 15 and gas.count('<td class="tile-cell off">') == 30
    assert "<span>▲ 攻击者</span>" in gas and "固定区域" in gas and "15 格在半场内" in gas and 'row-name">后排' in gas
    yo_yo = card(site, model, 2)  # random drops with a splash
    picture = yo_yo.split('<div class="board', 1)[1].split("</details>", 1)[0]  # the boards and their notes, not the raw table
    assert picture.count(">50<") == 2 and ">82<" in picture and ">100<" in picture and picture.count(">25<") == 4
    assert "随机落点" in yo_yo and "溅射" in yo_yo and "射程覆盖全部行距" in yo_yo
    back = card(site, model, 106)  # back-facing: reach is not a row count, so no range table
    assert "后向" in back and "触碰打击" in back and "能打到哪几行" not in back
    english = card(site, model, 77, "en")  # artillery: the adjacent enemy row is too close
    assert "Indirect" in english and "too close" in english and "Rows it reaches" in english
    double = card(site, model, 218)  # the Trooper's Double Shot, on the Trooper's page
    assert "×2" in double and "每轮 1 发 × 2 轮" in double and "1–2" in double
    assert 'href="/units/506/#a218"' in (site / "abilities" / "218" / "index.html").read_text(encoding="utf-8")
    index = (site / "abilities" / "index.html").read_text(encoding="utf-8")
    assert "段数" in index and 'data-area="splash' in index and 'data-key="area"' in index


def test_tile_data_stays_reachable_without_cluttering_the_picture(model, site):
    """The picture carries no raw field names; every tile's config numbers sit in a folded table instead."""
    flame = card(site, model, 172)  # Deep Flame: four tiles ahead
    notes = re.findall(r'<p class="note board-note">(.*?)</p>', flame, re.S)
    assert notes and all(not re.search(r"damage_percent|\border\b|weight", note) for note in notes)
    assert "格内数字是伤害百分比" in notes[0]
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
    # with three or more cards the tile pictures start folded
    assert helicopter.count("<details class=\"note pictures\">") >= 1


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
    view = ability_view(model.abilities[13], model, f)
    assert view["board"] is None and len(view["splash"]["rows"]) == 3  # a splash, no attack area
    assert ability_view(model.abilities[216], model, f)["board"] is None  # one target tile: no picture
