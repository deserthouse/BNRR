"""The query side of 0.6.0 under a real pointer: the compact header of a phone and where anchors land, the search
box and the search page, the table filters across a round trip, the version-diff page's two kinds of field names,
and the way from an encounter to the sandbox.

The external review of 2026-12-04 found: on a phone the fixed header took about a third of the screen and pushed
the search into a second row; on pages with a tab row anchors landed under the header; a bare id found nothing in
the search; the filters were lost on the way back; the version page said "weapons.2.stats.base_damage_max".

Needs pytest-playwright and its engine (requirements-ci.txt); skipped where neither is installed.
"""
from __future__ import annotations

import html
import re
from urllib.parse import urlparse

import pytest

pytest.importorskip("playwright.sync_api", reason="pytest-playwright is not installed here (see requirements-ci.txt)")

from bnrr.site.labels import Formatter  # noqa: E402
from browser_support import NO_SCRIPT_PHONE, PHONE, SMALL_PHONE, site_url  # noqa: E402
from browser_support import _engine, no_page_errors  # noqa: E402,F401 - the fixtures this module's tests run under

ENCOUNTER_PAGE = "encounters/boss10-event-silverwolf-enc/"  # holds #238: a group without a wave number, then waves 1 to 3
WHOLE_HEADER = ("#site-nav", "#site-tabs", ".brand", ".lang-switch", ".theme-toggle")


def settled(page):
    """Wait until app.js has measured the header: it writes the height into --header-h on <html>."""
    page.wait_for_function("document.documentElement.style.getPropertyValue('--header-h') !== ''")


def header_height(page):
    return page.locator("header.top").bounding_box()["height"]


def gap_under_header(page, selector):
    """Pixels between the header's bottom edge and the top edge of the element: 0 is flush, negative is under it."""
    header = page.locator("header.top").bounding_box()
    return page.locator(selector).bounding_box()["y"] - header["y"] - header["height"]


def open_at_anchor(page, url, path):
    """Open a page straight at one of its anchors once layout and fonts are done; return the gap under the header."""
    page.goto(url + path)
    page.wait_for_load_state("load")
    settled(page)
    page.wait_for_function("document.fonts ? document.fonts.status === 'loaded' : true")
    page.wait_for_timeout(100)
    return gap_under_header(page, "#" + path.split("#")[1])


def search_results(page, query):
    """Type into the search box; return what the dropdown lists as (href, title, kind), without its last line."""
    page.locator("#search-input").fill(query)
    page.wait_for_function(
        "() => { const list = document.getElementById('search-results');"
        " return list && !list.hidden && (list.querySelector('li .title') || list.querySelector('li.state')); }")
    return [(site_path(item.locator("a").get_attribute("href")), item.locator(".title").inner_text().strip(),
             item.locator(".kind").inner_text().strip())
            for item in page.locator("#search-results li").all() if item.locator(".kind").count()]


def site_path(href):
    """Path and fragment of an href as the DOM reports it (absolute); what the index lists without the origin."""
    parts = urlparse(href)
    return parts.path + (f"#{parts.fragment}" if parts.fragment else "")


def wait_for_results(page, selector):
    page.wait_for_function(f"() => document.querySelectorAll('{selector} li .title').length > 0")


# ---- header ----

@PHONE
def test_a_phone_keeps_one_row_of_the_header_and_the_rest_waits_behind_a_menu_button(page, site_url):
    """Review item 04: at 390 the header was three fixed rows, about a third of the screen, with the search in the second."""
    page.goto(site_url + "units/506/")
    settled(page)
    assert {"compact", "js"} <= set(page.locator("html").get_attribute("class").split())
    closed = header_height(page)
    assert closed <= 64, closed
    assert page.locator(".menu-toggle").is_visible() and page.locator("#search-input").is_visible()
    menu_top = page.locator(".menu-toggle").bounding_box()["y"]
    assert abs(page.locator("#search-input").bounding_box()["y"] - menu_top) < 12  # the same row, not a second one
    for selector in WHOLE_HEADER:
        assert page.locator(selector).is_hidden(), selector
    page.evaluate("window.scrollTo(0, 600)")
    box = page.locator("header.top").bounding_box()
    assert box["y"] == 0 and box["height"] == closed  # what stays on top is the one row
    reserved = float(page.evaluate("document.documentElement.style.getPropertyValue('--header-h')")[:-2])
    assert closed <= reserved < closed + 1  # rounded up: not a fraction of a pixel shows through

    page.locator(".menu-toggle").click()
    assert page.locator(".menu-toggle").get_attribute("aria-expanded") == "true"
    for selector in WHOLE_HEADER:
        assert page.locator(selector).is_visible(), selector
    assert header_height(page) > closed + 100

    page.keyboard.press("Escape")
    assert page.locator(".menu-toggle").get_attribute("aria-expanded") == "false" and header_height(page) == closed
    assert page.evaluate("document.activeElement.classList.contains('menu-toggle')")  # the focus goes back to what closed it
    page.locator(".menu-toggle").click()
    page.touchscreen.tap(385, 820)  # a touch anywhere else closes it
    assert header_height(page) == closed

    page.locator(".menu-toggle").click()
    page.locator('#site-nav a[href$="/buildings/"]').click()  # on a phone the way out of a page leads through the menu
    page.wait_for_url("**/buildings/")
    settled(page)
    assert page.locator(".menu-toggle").get_attribute("aria-expanded") == "false" and page.locator("#site-nav").is_hidden()


@SMALL_PHONE
def test_the_compact_header_fits_a_320_pixel_phone_open_and_closed(page, site_url):
    page.goto(site_url + "buildings/119/")
    settled(page)
    assert header_height(page) <= 64 and page.evaluate("document.documentElement.scrollWidth") <= 320
    page.locator(".menu-toggle").tap()
    assert page.locator("#site-nav").is_visible() and page.locator("#site-tabs").count() == 0  # a building page has no tab row
    assert header_height(page) < 400  # the open menu leaves most of the screen to the page
    assert page.evaluate("document.documentElement.scrollWidth") <= 320


def test_an_anchor_lands_below_the_header_whatever_its_height(page, site_url):
    """Review item 04: 99px were reserved for a header that is 143px tall on a page with a tab row, so the first
    lines of the section lay under it."""
    with_tabs = header_height_of(page, site_url, "units/506/")
    without_tabs = header_height_of(page, site_url, "buildings/119/")
    assert with_tabs > 99 and with_tabs - without_tabs > 30  # the tab row is what the old reserve left out
    for path in ("units/506/#weapons", "buildings/119/#upgrades", ENCOUNTER_PAGE + "#e238"):
        gap = open_at_anchor(page, site_url, path)
        assert 0 <= gap < 48, (path, gap)
    page.goto(site_url + "units/506/")
    settled(page)
    page.locator("nav.toc a[href='#promotion']").click()  # the page's own table of contents aims the same way
    assert 0 <= gap_under_header(page, "#promotion") < 48 and page.evaluate("window.scrollY") > 600


def header_height_of(page, url, path):
    page.goto(url + path)
    settled(page)
    return header_height(page)


@PHONE
def test_an_anchor_lands_below_the_compact_bar_on_a_phone(page, site_url):
    for path in ("units/506/#weapons", ENCOUNTER_PAGE + "#e238"):
        gap = open_at_anchor(page, site_url, path)
        assert 0 <= gap < 48, (path, gap)


@pytest.mark.browser_context_args(java_script_enabled=False)
def test_without_javascript_the_desktop_header_stays_whole_and_anchors_still_clear_it(page, site_url):
    page.goto(site_url + "units/506/#weapons")
    page.wait_for_load_state("load")
    assert "compact" not in (page.locator("html").get_attribute("class") or "")
    assert page.locator("#site-nav").is_visible() and page.locator("#site-tabs").is_visible() and page.locator(".menu-toggle").is_hidden()
    assert page.locator("header.top").evaluate("e => getComputedStyle(e).position") == "sticky"
    assert 0 <= gap_under_header(page, "#weapons") < 48


@NO_SCRIPT_PHONE
def test_without_javascript_the_header_of_a_phone_scrolls_away_instead_of_covering_the_page(page, site_url):
    page.goto(site_url + "units/506/#weapons")
    page.wait_for_load_state("load")
    assert page.locator("#site-nav").is_visible() and page.locator(".menu-toggle").is_hidden()
    assert page.locator("header.top").evaluate("e => getComputedStyle(e).position") == "static"
    assert -1 <= page.locator("#weapons").bounding_box()["y"] < 48  # the target at the top edge, under no header


# ---- search and filters ----

def test_the_search_box_takes_a_bare_id_and_puts_the_exact_name_first(page, site_url, model):
    """Review item 05: "525" found nothing, and entries that all contain the query came in the order of their ids."""
    page.goto(site_url + "units/506/")
    found = search_results(page, "525")
    assert found[0] == ("/units/s-trooper/#v525", "步兵", "兵种 #506、#525")  # the id names one version of a shared page
    assert [kind.split(" #")[0] for _, _, kind in found[:2]] == ["兵种", "技能"]  # 525 is an ability's id too: the unit comes first
    assert "/missions/525/" in [href for href, _, _ in found]
    found = search_results(page, "3")
    assert found[0] == ("/units/air-ancient-fragment/#v3", "幸运蜻蜓", "兵种 6 个版本")  # six versions: the ids give way to a count
    found = search_results(page, "步兵")
    titles = [title for _, title, _ in found]
    assert found[0] == ("/units/s-trooper/", "步兵", "兵种 #506、#525")
    assert titles.index("步兵") < titles.index("冲击步兵")  # the exact name before one that merely contains it
    page.locator("#search-input").fill("zzzzqq")
    page.wait_for_function("() => document.getElementById('search-results').querySelector('li.state') !== null")
    assert page.locator("#search-results li.state").inner_text() == "没有匹配的结果"
    kinds = list(dict.fromkeys(re.match(r"^(.+?)(?: #| \d)", kind).group(1) for _, _, kind in search_results(page, "1")))
    f = Formatter(model, "zh-hans")
    assert kinds == [f.l("kind_units"), f.l("kind_abilities"), f.l("kind_status"), f.l("nav_buildings"), f.l("kind_encounter"),
                     f.l("nav_boss_strike"), f.l("kind_missions"), f.l("kind_spawn_tables")]


def test_the_search_speaks_the_language_of_its_page(page, site_url):
    page.goto(site_url + "en/units/506/")
    found = search_results(page, "Trooper")
    assert found[0] == ("/en/units/s-trooper/", "Trooper", "unit #506, #525")
    assert all(kind.split(" #")[0] == "unit" for _, _, kind in found)  # and not "兵种"
    kinds = list(dict.fromkeys(re.match(r"^(.+?)(?: #| \d)", kind).group(1) for _, _, kind in search_results(page, "1")))
    assert kinds == ["unit", "ability", "status effect", "Buildings", "encounter", "Boss Strike", "mission", "spawn table"]
    page.goto(site_url + "en/search/?q=Trooper")
    wait_for_results(page, "#search-page-results")
    assert re.fullmatch(r"\d+ results for “Trooper”", page.locator("#search-query").inner_text())
    page.goto(site_url + "en/search/?q=%E6%AD%A5%E5%85%B5")  # the other language's name finds it through the index's second name
    wait_for_results(page, "#search-page-results")
    assert page.locator("#search-page-results li .title").first.inner_text().strip() == "Trooper"


def test_a_search_whose_index_did_not_load_offers_a_retry_and_never_says_no_results(page, site_url):
    """Review item 05: an index that failed to load was reported as "0 results"."""
    page.route("**/search-index.json", lambda route: route.abort())
    page.goto(site_url + "units/506/")
    page.locator("#search-input").fill("步兵")
    page.wait_for_function("() => document.querySelector('#search-results li.state.failed') !== null")
    state = page.locator("#search-results li.state.failed")
    assert "搜索索引没有加载出来" in state.inner_text() and "没有匹配" not in state.inner_text()
    assert state.locator(".retry").inner_text() == "重试"
    page.unroute("**/search-index.json")
    state.locator(".retry").click()
    wait_for_results(page, "#search-results")
    assert page.locator("#search-results li .title").first.inner_text().strip() == "步兵"

    page.route("**/search-index.json", lambda route: route.abort())
    page.goto(site_url + "search/?q=%E6%AD%A5%E5%85%B5")
    page.wait_for_function("() => !document.getElementById('search-error').hidden")
    assert "搜索索引没有加载出来" in page.locator("#search-error").inner_text()
    assert page.locator("#search-query").inner_text() == "" and page.locator("#search-page-results li").count() == 0
    page.unroute("**/search-index.json")
    page.locator("#search-retry").click()
    wait_for_results(page, "#search-page-results")
    assert page.locator("#search-error").is_hidden() and re.fullmatch(r"“步兵”：\d+ 条结果", page.locator("#search-query").inner_text())


def test_the_filters_are_still_applied_after_coming_back_to_the_list(page, site_url):
    """Review item 05: the browser put the typed text back into the box, but the list showed every row again."""
    page.goto(site_url + "units/")
    text = page.locator('.filters[data-target="tbl-units"] [data-key="text"]')
    text.fill("Trooper")
    kept = page.evaluate("document.querySelectorAll('#tbl-units tbody tr:not([hidden])').length")
    total = page.evaluate("document.querySelectorAll('#tbl-units tbody tr').length")
    assert 0 < kept < total
    assert kept == sum("trooper" in row.lower() for row in page.evaluate("Array.from(document.querySelectorAll('#tbl-units tbody tr'), e => e.dataset.text || '')"))
    page.locator("#tbl-units tbody tr:not([hidden]) a").first.click()
    page.wait_for_url(re.compile(r".*/units/[^/]+/$"))
    page.go_back()
    page.wait_for_load_state("load")
    assert text.input_value() == "Trooper"  # the browser put it back
    page.wait_for_function(f"() => document.querySelectorAll('#tbl-units tbody tr:not([hidden])').length === {kept}")
    assert f"显示 {kept} / {total} 行" in page.locator(".filters [data-count]").inner_text()


# ---- version-diff page and encounters ----

def test_the_version_page_shows_readable_names_and_shows_the_config_paths_on_request(page, site_url):
    """Review item 06: a unit's damage change was labelled "weapons.2.stats.base_damage_max"."""
    page.goto(site_url + "changelog/")
    cell = page.locator("td.field").filter(has=page.locator("code.raw-key", has_text="weapons.2.stats.base_damage_max")).first
    button = cell.locator("xpath=ancestor::*[contains(@class, 'table-wrap')]/preceding-sibling::button[contains(@class, 'raw-toggle')]")
    assert button.is_visible() and button.inner_text() == "显示配置里的字段名" and button.get_attribute("aria-pressed") == "false"
    assert cell.locator(".readable").is_visible() and cell.locator(".readable").inner_text() == "副武器 · 最大伤害"
    assert cell.locator(".raw-key").is_hidden() and "base_damage_max" not in page.locator("main").inner_text()
    button.click()
    assert button.inner_text() == "显示可读名称" and button.get_attribute("aria-pressed") == "true"
    assert cell.locator(".readable").is_hidden() and cell.locator(".raw-key").is_visible()
    assert "weapons.2.stats.base_damage_max" in page.locator("main").inner_text() and "副武器 · 最大伤害" not in page.locator("main").inner_text()
    assert page.locator(".raw-toggle[aria-pressed='false']").count() >= 1  # the tables of the other kinds of entity keep their names
    button.click()
    assert cell.locator(".readable").is_visible() and button.get_attribute("aria-pressed") == "false"


def test_an_encounter_page_opens_each_of_its_groups_in_the_sandbox(page, site_url):
    """Review item 06: to see an encounter in the sandbox one had to walk there through the units section."""
    page.goto(site_url + ENCOUNTER_PAGE + "#e238")
    row = page.locator("tr#e238")
    assert row.locator(".wave-label").all_inner_texts() == ["未标注波次", "第 1 波", "第 2 波", "第 3 波"]
    assert [html.unescape(href) for href in row.locator("a.sandbox-link").evaluate_all("els => els.map(e => e.getAttribute('href'))")] == [
        f"/battle/#l=2&e=238&w={wave}" for wave in range(4)]
    assert "没标波次编号的单位排在最前，这只是本站的排版约定" in page.locator("main").inner_text()
    row.locator('a.sandbox-link[href="/battle/#l=2&e=238&w=3"]').click()
    page.wait_for_url("**/battle/#l=2&e=238&w=3")
    page.wait_for_function("document.querySelector('.sandbox.js') !== null")
    box = page.locator(".sandbox")
    assert box.locator("td.cell.unit.enemy").count() == 7
    assert "沃格尔博士的军队" in box.locator(".sb-loaded").inner_text() and box.locator(".sb-wave").input_value() == "3"
    page.goto(site_url + ENCOUNTER_PAGE)
    page.locator('a.sandbox-link[href="/battle/#l=2&e=238&w=0"]').first.click()  # the group without a wave number
    page.wait_for_url("**/battle/#l=2&e=238&w=0")
    page.wait_for_function("document.querySelector('.sandbox.js') !== null")
    assert page.locator(".sandbox td.cell.unit.enemy").count() == 11
    assert page.locator(".sandbox .sb-wave option").all_inner_texts() == ["未标注波次 (1/4)", "第 1 波 (2/4)", "第 2 波 (3/4)", "第 3 波 (4/4)"]


@PHONE
def test_a_tap_on_an_encounter_page_opens_that_wave_in_the_sandbox_on_a_phone(page, site_url):
    page.goto(site_url + ENCOUNTER_PAGE + "#e238")
    link = page.locator('tr#e238 a.sandbox-link[href="/battle/#l=2&e=238&w=2"]')
    link.scroll_into_view_if_needed()
    link.tap()
    page.wait_for_url("**/battle/#l=2&e=238&w=2")
    page.wait_for_function("document.querySelector('.sandbox.js') !== null")
    assert page.locator(".sandbox td.cell.unit.enemy").count() == 9 and page.locator(".sandbox .sb-wave").input_value() == "2"


@pytest.mark.parametrize("width", [390, 320])
def test_the_pages_this_release_changed_do_not_scroll_sideways_on_a_phone(page, site_url, width):
    page.set_viewport_size({"width": width, "height": 844})
    for path in ("units/", "buildings/119/", ENCOUNTER_PAGE, "changelog/", "search/?q=%E6%AD%A5%E5%85%B5", "units/506/"):
        page.goto(site_url + path)
        page.wait_for_load_state("load")
        settled(page)
        assert page.evaluate("document.documentElement.scrollWidth") <= width, (path, width)
        page.locator(".menu-toggle").click()
        assert page.evaluate("document.documentElement.scrollWidth") <= width, (path, width, "menu open")
        page.keyboard.press("Escape")


@PHONE
def test_on_a_phone_an_encounter_and_a_change_get_the_whole_width(page, site_url):
    """The first build of this release squeezed the unit lists of an encounter into the width of one chip, and the
    version page's names into two characters a line."""
    page.goto(site_url + ENCOUNTER_PAGE + "#e238")
    settled(page)
    assert page.locator(".encounter-table thead").is_hidden()
    row = page.locator("tr#e238")
    assert row.locator("td.enemies").bounding_box()["width"] > 340  # of 390: the lists, not a column among six
    assert row.locator(".wave-label").first.bounding_box()["width"] < 200  # a chip stays a chip
    assert row.locator(".wave").count() == 4 and row.locator("a.sandbox-link").count() == 4
    level = row.locator("td.level")
    assert level.inner_text() == "15" and level.evaluate("e => getComputedStyle(e, '::before').content") == '"等级 "'
    page.goto(site_url + "changelog/")
    settled(page)
    name = page.locator("table.changes tbody th[scope='row']").first
    assert name.bounding_box()["width"] > 340 and name.bounding_box()["height"] < 40  # one line of its own
    values = page.locator("table.changes tbody tr").first.locator("td")
    assert values.nth(1).bounding_box()["y"] == values.nth(2).bounding_box()["y"]  # old and new share a line
    assert "→" in values.nth(2).evaluate("e => getComputedStyle(e, '::before').content")  # and are told apart


@SMALL_PHONE
def test_the_smallest_phone_lays_an_encounter_out_the_same_way(page, site_url):
    page.goto(site_url + ENCOUNTER_PAGE)
    settled(page)
    assert page.locator(".encounter-table tbody td.enemies").first.bounding_box()["width"] > 270  # of 320: the rest is padding
    assert page.evaluate("document.documentElement.scrollWidth") <= 320
