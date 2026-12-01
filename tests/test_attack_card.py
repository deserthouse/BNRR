"""The attack card: line of fire, hits per use, range by rows and tile areas, read off the client data."""
from __future__ import annotations

import re

from bnrr.site.labels import Formatter
from bnrr.site.views import ability_tags, ability_view, area_grid, attack_tiles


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


def test_area_grid_marks_the_origin_and_keeps_each_tiles_numbers():
    grid = area_grid([{"pos": {"x": -1}, "damage_percent": 25, "order": None}, {"pos": {}, "damage_percent": 100, "order": 1},
                      {"pos": {"x": 1}, "damage_percent": 25}, {"pos": {"y": -1}, "damage_percent": 25},
                      {"pos": {"y": 1}, "damage_percent": 25}], "target")
    assert (grid["x0"], grid["y_bottom"], grid["y_top"]) == (-1, -1, 1)
    assert grid["rows"][1][1] == {"pct": 100, "order": 1, "weight": None} and grid["origin_hit"] is True
    # a tile area that does not cover its origin still spans it, as an untargeted origin on the attacker's row (last)
    away = area_grid([{"pos": {"y": -5}, "damage_percent": 100}], "attacker")
    assert away["rows"][0][0]["pct"] == 100 and away["rows"][5][0] is False
    assert len(away["rows"]) == 6 and away["origin_hit"] is False
    assert area_grid([{"damage_percent": 100}], "target") is None  # no positions: no picture
    weights = area_grid([{"pos": {"x": x}, "weight": w} for x, w in ((-1, 50), (0, 82), (1, 50))], "target")
    assert weights["random"] is True and [c["weight"] for c in weights["rows"][0]] == [50, 82, 50]


def card(site, model, ident, lang=""):
    """The attack card of an ability as rendered on the page of the unit that hosts it."""
    page = (site / lang / "units" / str(model.ability_home(ident)) / "index.html").read_text(encoding="utf-8")
    assert f'id="a{ident}"' in page, ident
    tail = page.split(f'id="a{ident}"', 1)[1]
    return tail.split('class="ability-card"', 1)[0]


def test_attack_cards_render_on_the_unit_pages(model, site):
    zh = card(site, model, 216)  # the Trooper's Shoot
    for needle in ("能打到哪几行", "直瞄射击", "伤害段数", "×1", "1–2", "冷却", "前排"):
        assert needle in zh, needle
    assert 'class="ok"' in zh and 'class="far"' in zh
    gas = card(site, model, 4)  # Stinging Gas: a fixed area in front of the attacker
    assert gas.count('<td class="hit') == 45 and "▲" in gas and "固定区域" in gas and "5 回合" in gas
    yo_yo = card(site, model, 2)  # random drops with a splash
    assert ">50<" in yo_yo and ">82<" in yo_yo and "随机落点" in yo_yo and "溅射" in yo_yo
    back = card(site, model, 106)  # back-facing: reach is not a row count, so no range table
    assert "后向" in back and "触碰打击" in back and "能打到哪几行" not in back
    english = card(site, model, 77, "en")  # artillery: the adjacent enemy row is too close
    assert "Indirect" in english and "too close" in english and "Rows it reaches" in english
    double = card(site, model, 218)  # the Trooper's Double Shot, on the Trooper's page
    assert "×2" in double and "每轮 1 发 × 2 轮" in double and "1–2" in double
    assert 'href="/units/506/#a218"' in (site / "abilities" / "218" / "index.html").read_text(encoding="utf-8")
    index = (site / "abilities" / "index.html").read_text(encoding="utf-8")
    assert "段数" in index and 'data-area="splash' in index and 'data-key="area"' in index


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
    by_label = {t["label"]: t for t in tiles}
    assert by_label["射程"]["value"] == "1–5"
    assert by_label["伤害段数"]["value"] == "×1" and by_label["伤害段数"]["note"] == "每轮 1 发 × 1 轮"
    assert by_label["武器射击方法"]["value"] == "间瞄射击"
    assert by_label["准备时间"]["value"] == "5 回合"
    assert "使用弹药" not in by_label  # zero: left out
    assert [key for key, _ in ability_tags(model.abilities[5].stats, model, f)] == ["multi", "splash"]
    assert [key for key, _ in ability_tags(model.abilities[2].stats, model, f)] == ["random", "splash"]
    assert ability_tags(model.abilities[216].stats, model, f) == []  # a single-target shot needs no tag
    view = ability_view(model.abilities[13], model, f)
    assert view["grid"] is None and len(view["splash"]["rows"]) == 3  # a splash, no target picture
    assert ability_view(model.abilities[216], model, f)["grid"] is None  # one target tile: no picture
