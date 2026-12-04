"""The pages under a real pointer. Chromium (through Playwright) drives the built site the way a visitor's mouse,
finger and keyboard do: a press and a release, a drag, a tap, Tab and the arrow keys.

The external review of 2026-12-04 found these paths broken while every other test was green: 0.5.0's own checks
fired click events straight at the elements, which never go through the pointer handlers.

Needs pytest-playwright and its engine (requirements-ci.txt); skipped where neither is installed.
"""
from __future__ import annotations

import functools
import http.server
import os
import re
import threading

import pytest

pytest.importorskip("playwright.sync_api", reason="pytest-playwright is not installed here (see requirements-ci.txt)")

from bnrr.site.labels import Formatter  # noqa: E402

PHONE = pytest.mark.browser_context_args(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class _Server(http.server.ThreadingHTTPServer):
    def handle_error(self, request, client_address):  # a browser closing a connection early is not a test's concern
        pass

    def shutdown_request(self, request):
        try:
            super().shutdown_request(request)
        except OSError:
            pass


@pytest.fixture(scope="module")
def site_url(site):
    """The site built once per session, served from a local port."""
    server = _Server(("127.0.0.1", 0), functools.partial(_Quiet, directory=str(site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/"
    server.shutdown()


@pytest.fixture(scope="module", autouse=True)
def _engine(need_chromium):
    pass


@pytest.fixture(autouse=True)
def no_page_errors(page):
    found = []
    page.on("pageerror", lambda error: found.append(str(error)))
    yield
    assert found == []


def open_unit(page, url, unit_id):
    page.goto(f"{url}units/{unit_id}/")
    page.wait_for_function("document.querySelector('.battle-lab.js') !== null")
    return page.locator(".battle-lab")


def open_sandbox(page, url, suffix=""):
    page.goto(f"{url}battle/{suffix}")
    page.wait_for_function("document.querySelector('.sandbox.js') !== null")
    return page.locator(".sandbox")


def where(lab):
    return lab.locator("td.cell.unit").get_attribute("data-cell")  # "row:col", rows 0..5 from the enemy's back to ours


def hits(lab):
    return sorted(cell.get_attribute("data-cell") for cell in lab.locator("td.cell.hit").all())


def hint(lab):
    return lab.locator(".battle-hint").inner_text()


def test_a_click_and_then_a_click_moves_the_unit_and_the_picture_follows(page, site_url):
    """A press and a release on the unit starts a move, the next click on a cell of our side completes it. In 0.5.0
    the press itself counted as a drag-and-drop back onto the same cell and swallowed the click."""
    lab = open_unit(page, site_url, 506)
    assert where(lab) == "3:2"  # our front row, the middle
    assert lab.locator("td.cell.range").count() == 10 and hits(lab) == ["1:2"]  # range 1-2: the enemy's middle and front rows
    lab.locator("td.cell.unit").click()
    assert "点击同一侧" in hint(lab) and lab.locator("td.cell.drop-ok").count() == 13  # every cell of our side is offered, corners excepted
    lab.locator('td.cell[data-cell="4:2"]').click()
    assert where(lab) == "4:2" and lab.locator("td.cell.range").count() == 5 and hits(lab) == ["2:2"]
    lab.locator('td.cell[data-cell="2:2"]').click()  # the landing cell: the same two steps aim it
    lab.locator('td.cell[data-cell="2:0"]').click()
    assert hits(lab) == ["2:0"] and lab.locator("td.cell.target").get_attribute("data-cell") == "2:0"
    # the key names what the picture shows; the server-drawn key is gone
    key = lab.locator(".field-key.js-key").inner_text()
    assert key.startswith("能打到") and "受到伤害" in key and "落点" in key and "26–31" in lab.locator("td.cell.target").inner_text()
    assert lab.locator(".field-key").first.is_hidden()


def test_a_drag_moves_the_unit_and_a_corner_that_does_not_exist_refuses_it(page, site_url):
    lab = open_unit(page, site_url, 506)
    corner = lab.locator('td.cell[data-cell="5:0"]')
    assert "void" in corner.get_attribute("class") and corner.get_attribute("tabindex") is None  # not a cell, not a key target
    assert corner.evaluate("e => getComputedStyle(e).boxShadow") == "none"  # no surface, unlike a cell
    assert lab.locator('td.cell[data-cell="5:1"]').evaluate("e => getComputedStyle(e).boxShadow") != "none"
    lab.locator("td.cell.unit").drag_to(corner)
    assert where(lab) == "3:2"  # still where it was
    lab.locator("td.cell.target").drag_to(lab.locator('td.cell[data-cell="1:1"]'))  # the landing cell drags too
    assert hits(lab) == ["1:1"] and hint(lab).startswith("拖动或点击")  # and the click after the drop changed no mode
    lab.locator("td.cell.unit").drag_to(lab.locator('td.cell[data-cell="5:1"]'))
    assert where(lab) == "5:1" and hits(lab) == []  # range 1-2 reaches no enemy row from our back row


@PHONE
def test_two_taps_move_the_unit_on_a_phone(page, site_url):
    lab = open_unit(page, site_url, 506)
    lab.locator("td.cell.unit").tap()
    assert "点击同一侧" in hint(lab)
    lab.locator('td.cell[data-cell="3:1"]').tap()
    assert where(lab) == "3:1"

    def tap_cell(name):
        cell = lab.locator(f'td.cell[data-cell="{name}"]')
        box = cell.bounding_box()
        page.touchscreen.tap(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)

    tap_cell("3:2")  # a tap where nothing stands changes nothing
    assert where(lab) == "3:1"
    tap_cell("3:1")
    tap_cell("3:0")
    assert where(lab) == "3:0"


def test_the_keyboard_moves_the_unit(page, site_url):
    lab = open_unit(page, site_url, 506)
    assert lab.locator("td.cell[tabindex='0']").count() == 1  # one cell in the tab order: the unit's own
    lab.locator("td.cell.unit").focus()
    page.keyboard.press("Enter")
    page.keyboard.press("ArrowDown")
    assert page.evaluate("document.activeElement.dataset.cell") == "4:2"
    page.keyboard.press("ArrowDown")
    assert page.evaluate("document.activeElement.dataset.cell") == "5:2" and where(lab) == "3:2"
    page.keyboard.press("ArrowUp")
    page.keyboard.press("Enter")
    assert where(lab) == "4:2" and page.evaluate("document.activeElement.dataset.cell") == "4:2"
    assert lab.locator("td.cell.unit").get_attribute("aria-label").startswith("己方，中排，第 3 列，步兵 R6")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Home")  # to the first cell of the row, and back out of the field with Tab
    assert page.evaluate("document.activeElement.dataset.cell") == "4:0"


def test_a_fixed_area_is_drawn_where_it_lies_and_moves_with_the_unit(page, site_url):
    """The Chem Trooper's sweep hits the three cells in front. In 0.5.0 the page drew none of them (review, item 01)."""
    lab = open_unit(page, site_url, 332)
    assert hits(lab) == ["2:1", "2:2", "2:3"] and lab.locator("td.cell.target, td.cell.landing").count() == 0  # nothing to aim
    key = lab.locator(".field-key.js-key").inner_text()
    assert key == "能打到\n受到伤害，数字是基础伤害"  # the row in reach, and what the numbers in its cells are

    def move_to(name):
        lab.locator("td.cell.unit").click()
        lab.locator(f'td.cell[data-cell="{name}"]').click()
        assert where(lab) == name

    move_to("3:0")  # at the edge: the left-hand cell falls off the field
    assert hits(lab) == ["2:0", "2:1"] and "另有 1 格落在敌方场地之外" in lab.locator(".field-key.js-key").inner_text()
    move_to("4:1")  # a row further back: all three cells lie on our own front row, and no enemy row is within range 1
    assert hits(lab) == [] and lab.locator(".field-key.js-key").inner_text() == "另有 3 格落在敌方场地之外"


def test_a_rank_change_never_leaves_a_locked_skill_selected(page, site_url):
    """Double Shot needs R4. In 0.5.0 it stayed selected at R1, chip grey, damage still on the board (review, item 02)."""
    lab = open_unit(page, site_url, 506)
    chips = lab.locator(".battle-abilities button")
    assert [c.inner_text() for c in chips.all()] == ["射击", "双射"]
    chips.nth(1).click()
    assert " active" in chips.nth(1).get_attribute("class") and lab.locator(".rank-badge").inner_text() == "R6"
    lab.locator(".battle-rank").select_option("1")
    assert " active" in chips.nth(0).get_attribute("class") and " active" not in chips.nth(1).get_attribute("class")
    assert chips.nth(1).is_disabled() and chips.nth(1).inner_text() == "双射 · R4 解锁"
    assert "当前 R1 用不了“双射”（R4 解锁），图中改为“射击”" in hint(lab)
    assert lab.locator(".rank-badge").count() == 0  # rank 1 shows no badge


def test_an_enemy_unit_stands_on_the_enemy_side_and_the_picture_s_version_changes_only_the_picture(page, site_url):
    lab = open_unit(page, site_url, 525)  # the neutral version of the Trooper
    assert where(lab) == "2:2"  # the enemy's front row, the middle
    labels = [text.replace(" ", "") for text in lab.locator("td.rowlabel").all_inner_texts()]
    assert labels == ["敌方后排", "敌方中排", "敌方前排", "己方前排", "己方中排", "己方后排"]
    assert lab.locator("td.cell.range").count() == 10 and lab.locator("td.cell.range.own").count() == 10  # it reaches our rows
    assert lab.locator(".battle-facing-note").is_visible() and "敌方单位" in hint(lab)
    lab.locator("td.cell.unit").click()
    lab.locator('td.cell[data-cell="0:2"]').click()  # deep in the enemy's back row: nothing of ours is within 1-2 any more
    assert where(lab) == "0:2" and lab.locator("td.cell.range").count() == 0 and hits(lab) == []
    lab.locator(".battle-variant").select_option("506")
    assert where(lab) == "3:2" and lab.locator(".battle-facing-note").is_hidden()
    assert "图中显示的是 步兵 #506" in lab.locator(".battle-variant-note").inner_text() and lab.locator(".battle-variant-note").is_visible()
    assert page.locator("h1").inner_text().startswith("步兵 #525")


def test_a_back_facing_attack_shows_its_shape_in_place_of_the_field(page, site_url, model):
    name = Formatter(model, "zh-hans").ability(246)  # the Hitman's back-handed attack: three cells in a row
    lab = open_unit(page, site_url, 353)
    lab.locator(".battle-abilities button", has_text=name).click()
    assert lab.locator("table.field-grid").is_hidden() and lab.locator(".field-shape").is_visible()
    assert lab.locator(".field-shape td.hit").count() == 2 and lab.locator(".field-shape td.target").count() == 1
    assert "后向攻击" in hint(lab)
    names = Formatter(model, "zh-hans")
    lab.locator(".battle-abilities button", has_text=names.ability(244)).click()  # back-facing with no cells in its configs: the field stays, empty
    assert lab.locator("table.field-grid").is_visible() and lab.locator(".field-shape").is_hidden()
    assert lab.locator("td.cell.range, td.cell.hit").count() == 0 and "配置里也没有给出它的格子" in hint(lab)
    lab.locator(".battle-abilities button", has_text=names.ability(221)).click()
    assert lab.locator("td.cell.target").count() == 1 and "拖动或点击" in hint(lab)


def test_the_sandbox_places_units_without_an_icon_and_uses_the_same_rank_rule(page, site_url):
    """Four units have no icon in the game's files; in 0.5.0 picking one threw and left the panel blank (review, item 07)."""
    box = open_sandbox(page, site_url)
    for col, uid in enumerate((153, 212, 376, 505)):
        page.fill(".sb-unit-search", f"#{uid}")
        box.locator(".sb-unit-results button").first.click()
        box.locator(f'td.cell[data-cell="3:{col}"]').click()
        assert box.locator(".sb-selected-head b").inner_text().endswith(f"#{uid}")
        assert box.locator(f'td.cell[data-cell="3:{col}"] .no-icon').count() == 1
        assert box.locator(".sb-selected button", has_text="移除").is_visible()
        box.locator(".sb-selected button", has_text="移除").click()
    assert box.locator("td.cell.unit").count() == 0
    page.fill(".sb-unit-search", "506")
    box.locator(".sb-unit-results button").first.click()
    box.locator('td.cell[data-cell="3:2"]').click()  # placed at its top rank
    chips = box.locator(".sb-selected .chips button")
    chips.nth(1).click()
    assert " active" in chips.nth(1).get_attribute("class")
    box.locator(".sb-rank").select_option("1")
    assert " active" in chips.nth(0).get_attribute("class") and chips.nth(1).is_disabled() and chips.nth(1).inner_text() == "双射 · R4 解锁"
    assert box.locator(".sb-rank").input_value() == "1" and box.locator("td.cell[data-cell='3:2'] .rank-badge").count() == 0


@pytest.mark.browser_context_args(permissions=["clipboard-read", "clipboard-write"])
def test_a_shared_link_keeps_a_side_that_was_emptied(page, site_url):
    """In 0.5.0 a link with no enemy units meant "open the preset", so a lineup saved without enemies came back
    with all of them (review, item 07)."""
    box = open_sandbox(page, site_url, "#l=2&e=238&w=3")  # an older kind of link: opens wave 3 of an encounter, seven enemies
    assert box.locator("td.cell.unit.enemy").count() == 7
    mine = box.locator("td.cell.unit.own").count()
    free = page.evaluate("Array.from(document.querySelectorAll('.sandbox td.cell.own:not(.unit)')).find(e => e.dataset.cell[2] === '3').dataset.cell")
    page.fill(".sb-unit-search", "506")
    box.locator(".sb-unit-results button").first.click()
    box.locator(f'td.cell[data-cell="{free}"]').click()
    assert box.locator(".sb-selected-head b").inner_text().endswith("#506")
    while box.locator("td.cell.unit.enemy").count():
        box.locator("td.cell.unit.enemy").first.click()
        box.locator(".sb-selected button", has_text="移除").click()
    assert box.locator("td.cell.unit").count() == mine + 1
    box.locator(".sb-share").click()
    page.wait_for_function("document.querySelector('.sb-share').textContent === '链接已复制'")  # said only once the clipboard has it
    assert box.locator(".sb-share-out").is_hidden()
    link = page.url
    assert "k=1" in link and "506.6" in link and link.endswith("&x=&e=238&w=3"), link  # both sides are written out, the empty one too
    page.goto(link)
    page.wait_for_function("document.querySelector('.sandbox.js') !== null")
    assert box.locator("td.cell.unit.enemy").count() == 0 and box.locator("td.cell.unit.own").count() == mine + 1
    assert box.locator(f'td.cell[data-cell="{free}"]').get_attribute("class").find("unit") >= 0
    assert "沃格尔博士的军队" in box.locator(".sb-loaded").inner_text() and box.locator(".sb-wave").is_enabled()


def test_a_refused_clipboard_shows_the_link_to_copy_by_hand(page, site_url):
    box = open_sandbox(page, site_url)
    page.evaluate("() => { navigator.clipboard.writeText = () => Promise.reject(new Error('denied')); }")
    box.locator(".sb-share").click()
    out = box.locator(".sb-share-out")
    assert out.is_visible() and "无法自动复制" in out.inner_text()
    link = box.locator(".sb-share-link")
    assert link.input_value() == page.url and link.evaluate("e => e.selectionStart === 0 && e.selectionEnd === e.value.length")
    assert box.locator(".sb-share").inner_text() != "链接已复制"


@PHONE
def test_no_horizontal_scroll_on_a_phone(page, site_url):
    for path in ("units/506/", "units/353/", "battle/#l=2&e=238&w=3"):
        page.goto(site_url + path)
        page.wait_for_load_state("load")
        assert page.evaluate("document.documentElement.scrollWidth") <= 390, path
