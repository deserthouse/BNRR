"""0.7.0 under a real browser: the lists' filters (named, the rare ones behind a summary), the unit list and the
sandbox on a phone, the home page on the smallest phone.

The filters get every one of their options chosen once: until 0.6.0 three of them (side, damage type, promotion)
could not match a row, and no test had ever chosen anything.

Needs pytest-playwright and its engine (requirements-ci.txt); skipped where neither is installed.
"""
from __future__ import annotations

import pytest

pytest.importorskip("playwright.sync_api", reason="pytest-playwright is not installed here (see requirements-ci.txt)")

from browser_support import PHONE, SMALL_PHONE, open_sandbox, site_url  # noqa: E402
from browser_support import _engine, no_page_errors  # noqa: E402,F401 - the fixtures this module's tests run under

LISTS = ("units/", "abilities/", "encounters/", "buildings/", "status-effects/", "promotions/")

# every select of the page's filter bar with each option and how many rows carry its value (app.js's own rule)
SELECTS = """() => {
  const bar = document.querySelector('.filters'), rows = Array.from(document.getElementById(bar.dataset.target).tBodies[0].rows);
  return {
    total: rows.length,
    selects: Array.from(bar.querySelectorAll('select[data-key]')).map(s => ({
      key: s.dataset.key, name: s.getAttribute('aria-label'), first: s.options[0].textContent,
      options: Array.from(s.options).slice(1).map(o => ({ value: o.value, text: o.textContent,
        matches: rows.filter(r => (r.getAttribute('data-' + s.dataset.key) || '').toLowerCase().split(' ').indexOf(o.value.toLowerCase()) >= 0).length }))
    }))
  };
}"""
SHOWN = """() => {
  const bar = document.querySelector('.filters');
  return { label: bar.querySelector('[data-count]').textContent,
           rows: Array.from(document.getElementById(bar.dataset.target).tBodies[0].rows).filter(r => !r.hidden).length };
}"""


def open_list(page, site_url, path, lang=""):
    page.goto(site_url + lang + path)
    page.wait_for_load_state("load")
    return page.locator(".filters")


def select(page, bar, key, index):
    """Choose an option of a filter select by its index in the page's own list (0 = back to "all")."""
    page.select_option(f'.filters select[data-key="{key}"]', index=index)
    return page.evaluate(SHOWN)


def test_every_option_of_every_list_filter_shows_exactly_the_rows_that_carry_it(page, site_url):
    for lang, label_of in (("", lambda n, total: f"显示 {n} / {total} 行"), ("en/", lambda n, total: f"Showing {n} of {total}")):
        for path in LISTS:
            bar = open_list(page, site_url, path, lang)
            info = page.evaluate(SELECTS)
            assert info["selects"] and info["total"] > 20, (path, info["total"])
            if bar.locator("details.more-filters").count():
                bar.locator(".more-filters > summary").click()
                assert bar.locator("details.more-filters").get_attribute("open") is not None
            for select_ in info["selects"]:
                assert select_["name"] != select_["key"] and select_["name"] in select_["first"], (path, select_["key"])
                assert select_["options"], (path, select_["key"])
                for number, option in enumerate(select_["options"], 1):
                    shown = select(page, bar, select_["key"], number)
                    assert option["matches"] > 0, (path, select_["key"], option)
                    assert shown == {"label": label_of(option["matches"], info["total"]), "rows": option["matches"]}, (path, select_["key"], option, shown)
                assert select(page, bar, select_["key"], 0) == {"label": label_of(info["total"], info["total"]), "rows": info["total"]}, path


def test_two_filters_narrow_the_list_together_and_the_ones_behind_the_summary_are_counted_on_its_handle(page, site_url):
    bar = open_list(page, site_url, "units/")
    more, handle = bar.locator("details.more-filters"), bar.locator(".more-filters > summary")
    assert more.get_attribute("open") is None and " ".join(handle.inner_text().split()) == "更多筛选"
    handle.click()
    info = page.evaluate(SELECTS)
    by_key = {select_["key"]: select_ for select_ in info["selects"]}

    def number(key, text):  # the option's index in the select, as page.select_option counts it
        return 1 + [o["value"] for o in by_key[key]["options"]].index(next(o["value"] for o in by_key[key]["options"] if o["text"] == text))

    def badge():  # the handle's words and count as one line (its children are laid out as flex items)
        return " ".join(handle.inner_text().split())

    fire, player, poison = number("status", "火焰"), number("side", "玩家"), number("immunity", "毒药")
    shown = select(page, bar, "status", fire)
    assert shown["rows"] == by_key["status"]["options"][fire - 1]["matches"] > 50 and badge() == "更多筛选 · 1"
    narrowed = select(page, bar, "side", player)
    assert 0 <= narrowed["rows"] < shown["rows"], narrowed
    assert badge() == "更多筛选 · 1"  # the side is in the bar itself; only what is hidden behind the summary is counted
    narrowed = select(page, bar, "immunity", poison)
    assert 0 <= narrowed["rows"] <= shown["rows"], narrowed
    assert badge() == "更多筛选 · 2"
    # the summary closes over its two filters: they stay on, and the handle keeps saying so
    handle.click()
    assert more.get_attribute("open") is None and badge() == "更多筛选 · 2"
    assert select(page, bar, "class", 0) == narrowed
    select(page, bar, "side", 0)
    assert badge() == "更多筛选 · 2"
    handle.click()  # open again to reach its selects
    select(page, bar, "status", 0)
    assert badge() == "更多筛选 · 1"
    assert select(page, bar, "immunity", 0)["rows"] == info["total"]
    assert badge() == "更多筛选"


def unit_list_on_a_phone(page, site_url, width, lang=""):
    open_list(page, site_url, "units/", lang)
    heads = page.eval_on_selector_all("#tbl-units thead th", "els => els.filter(e => getComputedStyle(e).display !== 'none').map(e => e.textContent.replace(/\\s+/g, ' ').trim())")
    assert heads == (["Name", "Versions", "HP R1"] if lang else ["名称", "版本", "生命值 R1"]), heads
    measured = page.evaluate("""() => {
      const wrap = document.querySelector('.table-wrap'), table = document.getElementById('tbl-units');
      const shown = e => getComputedStyle(e).display !== 'none';
      const right = wrap.getBoundingClientRect().right;
      const cut = Array.from(table.querySelectorAll('thead th, tbody td, tbody th')).filter(e => shown(e) && e.getBoundingClientRect().right > right + 0.5).length;
      const broken = Array.from(table.querySelectorAll('td.versions .chip')).filter(c => c.getBoundingClientRect().height > 40).length;
      return { cut, broken, sideways: wrap.scrollWidth - wrap.clientWidth, page: document.documentElement.scrollWidth, width: innerWidth,
               ranks: Array.from(table.querySelectorAll('th.num .r1')).map(e => getComputedStyle(e).display),
               rows: Array.from(table.tBodies[0].rows).length };
    }""")
    assert measured["rows"] > 400
    # nothing is cut off at the wrap's edge, nothing scrolls sideways, every version chip stays on one line, the rank sits under the stat's name
    assert measured["cut"] == 0 and measured["broken"] == 0, measured
    assert measured["sideways"] <= 0 and measured["page"] <= width, measured
    assert measured["ranks"] == ["block", "block"], measured


@PHONE
def test_the_unit_list_on_a_phone_shows_name_versions_and_hp_and_cuts_nothing(page, site_url):
    for lang in ("", "en/"):
        unit_list_on_a_phone(page, site_url, 390, lang)


@SMALL_PHONE
def test_the_unit_list_on_the_smallest_phone_cuts_nothing_in_either_language(page, site_url):
    """English names carry words such as "Malfunctioning": on 320 pixels they break before they widen the table."""
    for lang in ("", "en/"):
        unit_list_on_a_phone(page, site_url, 320, lang)
    page.goto(site_url + "units/506/")
    page.wait_for_load_state("load")
    assert page.evaluate("document.documentElement.scrollWidth") <= 320


def filter_geometry(page):
    """top and width of every control of the page's filter bar, by key (the text box is "text", the summary "more")."""
    return page.evaluate("""() => {
      const bar = document.querySelector('.filters');
      const controls = Array.from(bar.querySelectorAll(':scope > input, :scope > select, :scope > .more-filters > summary, :scope > .more-filters select'));
      return Object.fromEntries(controls.map(e => [e.dataset.key || 'more', { top: Math.round(e.getBoundingClientRect().top), width: Math.round(e.getBoundingClientRect().width) }]));
    }""")


@PHONE
def test_on_a_phone_the_filters_go_two_abreast_and_the_rare_ones_take_a_row_each(page, site_url):
    for path in LISTS:
        bar = open_list(page, site_url, path)
        assert page.evaluate("document.documentElement.scrollWidth") <= 390, path
    bar = open_list(page, site_url, "units/")
    geometry = filter_geometry(page)
    assert geometry["class"]["top"] == geometry["side"]["top"] and geometry["class"]["width"] == geometry["side"]["width"] > 100
    bar.locator(".more-filters > summary").click()
    geometry = filter_geometry(page)
    assert geometry["status"]["top"] > geometry["more"]["top"] and geometry["status"]["width"] == geometry["immunity"]["width"]
    assert geometry["status"]["width"] > geometry["text"]["width"] * 0.8, geometry  # a row of its own, not half of one
    assert page.evaluate("document.documentElement.scrollWidth") <= 390


@SMALL_PHONE
def test_on_the_smallest_phone_every_filter_takes_a_row_of_its_own(page, site_url):
    for lang in ("", "en/"):
        for path in LISTS:
            bar = open_list(page, site_url, path, lang)
            assert page.evaluate("document.documentElement.scrollWidth") <= 320, (lang, path)
            geometry = filter_geometry(page)
            if "more" in geometry:  # only the unit list keeps filters behind a summary
                assert geometry["text"]["width"] == geometry["more"]["width"], (lang, path, geometry)
                bar.locator(".more-filters > summary").click()
                geometry = filter_geometry(page)
            assert len({g["top"] for g in geometry.values()}) == len(geometry), (lang, path, geometry)


@SMALL_PHONE
def test_the_home_page_fits_the_smallest_phone(page, site_url):
    for lang in ("", "en/"):
        page.goto(site_url + lang)
        page.wait_for_load_state("load")
        assert page.evaluate("document.documentElement.scrollWidth") <= 320, lang
        assert page.locator("a.card").count() == 6 and page.locator(".source-line").count() == 1


def panel_states(box):
    panels = box.locator("details.sb-panel")
    return [panels.nth(i).get_attribute("open") for i in range(panels.count())]


@PHONE
def test_the_sandbox_on_a_phone_shows_the_field_first_and_folds_a_panel_after_a_pick(page, site_url):
    """The two side panels (the units, the preset lineups) used to take the first screen of a phone and push the
    field below it. They now wait closed under their titles, and close again once something was picked in one."""
    box = open_sandbox(page, site_url)
    panels = box.locator("details.sb-panel")
    assert panel_states(box) == [None, None]
    assert [panels.nth(i).locator(":scope > summary").inner_text() for i in range(2)] == ["单位", "预设阵容"]
    place = page.evaluate("""() => {
      const main = document.querySelector('.sb-main'), field = main.querySelector('.field').getBoundingClientRect();
      return { toolbar: main.querySelector('.sb-toolbar').getBoundingClientRect().top, top: field.top, bottom: field.bottom, screen: innerHeight };
    }""")
    assert 0 < place["toolbar"] < place["top"] < place["bottom"] <= place["screen"], place  # the whole field is in the first screen
    panels.nth(0).locator(":scope > summary").tap()
    assert panel_states(box) == ["", None]
    page.fill(".sb-unit-search", "#506")
    box.locator(".sb-unit-results button").first.tap()
    assert panel_states(box) == [None, None]
    back = page.evaluate("""() => {
      const main = document.querySelector('.sb-main'), field = main.querySelector('.field').getBoundingClientRect();
      return { reserved: parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--header-h')),
               top: main.getBoundingClientRect().top, bottom: field.bottom, screen: innerHeight };
    }""")
    assert back["reserved"] <= back["top"] and back["bottom"] <= back["screen"], back  # the toolbar and the field are back in view, under the header
    box.locator('td.cell[data-cell="3:2"]').tap()
    assert box.locator("td.cell.unit").count() == 1 and box.locator(".sb-selected-head b").inner_text().endswith("#506")
    panels.nth(1).locator(":scope > summary").tap()
    assert panel_states(box) == [None, ""]
    page.fill(".sb-enc-search", "#238")
    box.locator(".sb-enc-results button").first.tap()
    assert panel_states(box) == [None, None]
    # the lineup is on the field and named in the panel that just closed (inner_text of a closed panel is empty)
    assert box.locator("td.cell.unit.enemy").count() > 0 and "沃格尔博士的军队" in box.locator(".sb-loaded").text_content()
    assert box.locator(".sb-wave").is_enabled()


def test_the_sandbox_on_a_desktop_opens_both_panels_and_shows_no_handle(page, site_url):
    box = open_sandbox(page, site_url)
    panels = box.locator("details.sb-panel")
    assert panel_states(box) == ["", ""]
    for i in range(2):
        assert panels.nth(i).locator(":scope > summary > h2").is_visible()
        handle = panels.nth(i).locator(":scope > summary")
        assert handle.evaluate("e => getComputedStyle(e).pointerEvents") == "none"  # the title of an open panel, not a handle
    page.fill(".sb-unit-search", "#506")
    box.locator(".sb-unit-results button").first.click()
    box.locator('td.cell[data-cell="3:2"]').click()
    assert box.locator("td.cell.unit").count() == 1 and panel_states(box) == ["", ""]  # a pick leaves them open
