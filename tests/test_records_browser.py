"""0.8.0 under a real browser: on a phone every list is a stack of records that still filters, no table of any kind
of page squeezes a chip to one character a line, the waves of an encounter stand apart, the unit picked on the
sandbox's field is brought into view, and the version shown in a unit's picture is never cut short.

Needs pytest-playwright and its engine (requirements-ci.txt); skipped where neither is installed.
"""
from __future__ import annotations

import re

import pytest

pytest.importorskip("playwright.sync_api", reason="pytest-playwright is not installed here (see requirements-ci.txt)")

from browser_support import PHONE, SMALL_PHONE, site_url  # noqa: E402
from browser_support import _engine, no_page_errors  # noqa: E402,F401 - the fixtures this module's tests run under

RECORD_LISTS = ("missions/", "promotions/", "buildings/", "abilities/", "levels/", "spawn-tables/", "status-effects/", "encounters/")
ENCOUNTER_PAGE = "encounters/boss10-event-silverwolf-enc/"  # holds #238: a group without a wave number, then waves 1 to 3
PHONES = [(390, ""), (320, ""), (390, "en/"), (320, "en/")]
# every kind of page with a table, the largest of each kind among them
SAMPLE = ("units/", "abilities/", "encounters/", "buildings/", "promotions/", "spawn-tables/", "missions/", "levels/", "status-effects/",
          "changelog/", "settings/", "damage-types/", "units/92/", "units/506/", "buildings/64/", "buildings/119/", "boss-strike/3/",
          ENCOUNTER_PAGE, "spawn-tables/263/", "status-effects/9/", "missions/15/")

RECORDS = """() => {
  const table = document.querySelector('table.records'), wrap = table.closest('.table-wrap');
  const box = e => e.getBoundingClientRect(), shown = e => box(e).width > 0 && box(e).height > 0;
  const said = e => getComputedStyle(e, '::before').content;
  const row = Array.from(table.tBodies[0].rows).find(r => !r.hidden), cells = Array.from(row.cells).filter(c => c.tagName === 'TD');
  return {
    stacked: getComputedStyle(table.tBodies[0]).display === 'block' && box(row).width >= wrap.clientWidth - 24,
    head: getComputedStyle(table.tHead).display, sideways: table.scrollWidth - wrap.clientWidth,
    out: Array.from(table.querySelectorAll('tbody *')).filter(e => shown(e) && box(e).right > box(wrap).right - 1).length,
    unnamed: cells.filter(c => shown(c) && !/^["']/.test(said(c))).map(c => c.textContent.trim().slice(0, 30)),
    labels: cells.filter(shown).map(c => said(c).replace(/^["']|["']$/g, '').trim()),
    chips: Array.from(table.querySelectorAll('.chip')).filter(shown).filter(c => box(c).height >= 60).length,
    page: document.documentElement.scrollWidth - innerWidth
  };
}"""

SHOWN_ROWS = """() => {
  const table = document.getElementById(document.querySelector('.filters').dataset.target), rows = Array.from(table.tBodies[0].rows);
  return { kept: rows.filter(r => !r.hidden).length, drawn: rows.filter(r => r.getBoundingClientRect().height > 0).length,
           label: document.querySelector('.filters [data-count]').textContent };
}"""

STACKED = """() => {
  const box = e => e.getBoundingClientRect();
  const out = [];
  for (const t of document.querySelectorAll('table')) {
    if (t.classList.contains('field-grid') || t.classList.contains('board-grid')) continue;
    for (const c of t.querySelectorAll('.chip')) {  // a requirement chip is a sentence by design and wraps like one
      if (!c.classList.contains('req') && box(c).width > 0 && box(c).height >= 60) out.push((t.className + ': ' + c.textContent.trim()).slice(0, 60));
    }
  }
  return out;
}"""

WAVES = """() => Array.from(document.querySelectorAll('tr#e238 .chips.wave')).map(w => {
  const label = w.querySelector('.wave-label'), link = w.querySelector('.sandbox-link'), units = Array.from(w.querySelectorAll('.wave-units .chip'));
  const b = e => e.getBoundingClientRect();
  return { labelTop: b(label).top, labelWidth: b(label).width, labelBottom: b(label).bottom, right: b(w).right,
           link: link ? { top: b(link).top, right: b(link).right } : null,
           unitsTop: units.length ? b(units[0]).top : null, lastUnitTop: units.length ? b(units[units.length - 1]).top : null };
})"""

PICKED = """() => {
  const main = document.querySelector('.sb-main'), box = e => e.getBoundingClientRect();
  const panel = box(main.querySelector('.sb-selected')), field = box(main.querySelector('.field'));
  return { scrollY: Math.round(scrollY), reserved: parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--header-h')),
           top: panel.top, bottom: panel.bottom, fieldTop: field.top, fieldBottom: field.bottom, screen: innerHeight,
           name: main.querySelector('.sb-selected-head') ? main.querySelector('.sb-selected-head').textContent.trim() : '' };
}"""

VERSION = """() => {
  const boxOf = e => e.getBoundingClientRect(), s = document.querySelector('.battle-variant');
  const saved = { flex: s.style.flex, width: s.style.width, maxWidth: s.style.maxWidth };
  const box = boxOf(s).width;
  s.style.flex = '0 0 auto'; s.style.width = 'auto'; s.style.maxWidth = 'none';  // the box the widest option asks for
  const natural = s.getBoundingClientRect().width;
  Object.assign(s.style, saved);
  const data = JSON.parse(document.querySelector('script.battle-data').textContent);
  const label = s.closest('label');
  return { box, natural, restored: Math.abs(s.getBoundingClientRect().width - box) < 0.5, share: box / label.getBoundingClientRect().width,
           name: document.querySelector('.battle-variant-name').textContent,
           expected: data.units.find(u => String(u.id) === s.value).name,
           caption: label.firstChild.textContent.trim(), nameShown: boxOf(document.querySelector('.battle-variant-name')).width > 0,
           options: Array.from(s.options).map(o => o.textContent) };
}"""


def settle(page):
    page.wait_for_load_state("load")
    page.wait_for_function("document.documentElement.style.getPropertyValue('--header-h') !== ''")


@pytest.mark.parametrize("width,lang", PHONES, ids=lambda v: str(v).strip("/"))
def test_on_a_phone_every_list_is_a_stack_of_records_that_names_each_value_and_still_filters(page, site_url, width, lang):
    """Review item V01. Until 0.8.0 a list kept its columns on a phone and the browser squeezed each column of chips
    to the width of one character; the page itself never grew wider, which is all the tests had looked at."""
    page.set_viewport_size({"width": width, "height": 844})
    for path in RECORD_LISTS:
        page.goto(site_url + lang + path)
        settle(page)
        state = page.evaluate(RECORDS)
        assert state["stacked"] and state["head"] == "none", (path, state)
        assert state["sideways"] <= 0 and state["out"] == 0 and state["page"] <= 0, (path, state)  # nothing to scroll sideways for
        assert state["chips"] == 0 and state["unnamed"] == [], (path, state)  # no chip of three lines; every value says its name
        assert all(state["labels"]), (path, state)
    # the filter still puts records away on a phone: a record is a box here, and a box laid out by the page wins
    # over the browser's own rule for [hidden]
    page.goto(site_url + lang + "promotions/")
    settle(page)
    total = page.evaluate(SHOWN_ROWS)["kept"]
    page.select_option('.filters select[data-key="to"]', index=1)
    state = page.evaluate(SHOWN_ROWS)
    assert 0 < state["kept"] < total and state["drawn"] == state["kept"] and re.findall(r"\d+", state["label"]) == [str(state["kept"]), str(total)], state
    page.fill('.filters input[data-key="text"]', "zzzz-no-such-unit")
    state = page.evaluate(SHOWN_ROWS)
    assert state == {**state, "kept": 0, "drawn": 0} and re.findall(r"\d+", state["label"])[0] == "0", state
    page.fill('.filters input[data-key="text"]', "")
    page.select_option('.filters select[data-key="to"]', index=0)
    state = page.evaluate(SHOWN_ROWS)
    assert state["kept"] == state["drawn"] == total, state


@pytest.mark.parametrize("width,lang", PHONES, ids=lambda v: str(v).strip("/"))
def test_on_a_phone_no_table_of_any_kind_of_page_squeezes_a_chip(page, site_url, width, lang):
    """Every kind of page with a table, the largest of each kind among them, in both languages and at both phone
    widths: no chip in any table is three lines tall. A table that keeps its columns on a phone now scrolls inside
    its wrapper instead (style.css). Scripts and images are not loaded: a table's layout does not depend on them."""
    page.set_viewport_size({"width": width, "height": 844})
    page.route("**/*", lambda route: route.abort() if route.request.resource_type in ("script", "image") else route.continue_())
    squeezed = []
    for path in SAMPLE:
        page.goto(site_url + lang + path)
        page.wait_for_load_state("load")
        assert page.evaluate("document.documentElement.classList.contains('compact')"), path  # laid out as a phone
        squeezed += [(path, chip) for chip in page.evaluate(STACKED)]
    assert squeezed == [], squeezed[:6]


def test_on_a_phone_each_wave_of_an_encounter_stands_apart_with_its_way_into_the_sandbox(page, site_url):
    """Review item V02: the wave's number and the way into the sandbox share a line, the units take the lines under
    them; the number and the link are the same colour, and at the end of the units the link read as the next wave."""
    for width, lang in ((390, ""), (320, "en/")):
        page.set_viewport_size({"width": width, "height": 844})
        page.goto(site_url + lang + ENCOUNTER_PAGE)
        settle(page)
        waves = page.evaluate(WAVES)
        assert len(waves) == 4 and all(w["link"] for w in waves)
        for wave in waves:
            assert abs(wave["link"]["top"] - wave["labelTop"]) < 6 and wave["link"]["right"] >= wave["right"] - 2, wave  # one line, at its end
            assert wave["labelTop"] < wave["labelBottom"] <= wave["unitsTop"] + 1 and wave["labelWidth"] < 200, wave  # the units under it
    # on a wide screen the wave flows on as before: the number, the units, the link after the last of them
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(site_url + ENCOUNTER_PAGE)
    settle(page)
    for wave in page.evaluate(WAVES):
        assert wave["link"]["top"] >= wave["lastUnitTop"] - 1 and wave["labelTop"] <= wave["unitsTop"] + 1, wave


def picked(page, site_url, lang):
    """Opens the sandbox with wave 2 of encounter #238 placed, taps the first unit of the field, and says where the
    field and the panel lay before and after (viewport coordinates)."""
    page.goto("about:blank")  # the same page with another fragment would not load again
    page.goto(site_url + lang + "battle/#l=2&e=238&w=2")
    page.wait_for_function("document.querySelector('.sandbox.js') !== null")
    page.wait_for_function("document.querySelector('.sb-loaded') && document.querySelector('.sb-loaded').textContent.length > 3")
    settle(page)
    before = page.evaluate(PICKED)
    field = page.locator(".sb-main td.cell.unit").first
    field.scroll_into_view_if_needed()
    field.tap()
    page.wait_for_timeout(200)
    return before, page.evaluate(PICKED)


@PHONE
def test_on_a_phone_a_unit_picked_on_the_field_shows_its_panel_under_the_whole_field(page, site_url):
    """Review item V03: the panel of the unit picked on the field came below the edge of the screen; the page now
    scrolls by what it takes to show it, field and all, in both languages."""
    for lang in ("", "en/"):
        before, after = picked(page, site_url, lang)
        assert "#1" in after["name"] and after["scrollY"] > before["scrollY"], (before, after)  # it did take a scroll
        assert after["reserved"] <= after["fieldTop"] < after["fieldBottom"] <= after["screen"], after  # the whole field is in view
        assert after["fieldBottom"] < after["top"] < after["bottom"] <= after["screen"], after  # and the panel under it


@SMALL_PHONE
def test_on_the_smallest_phone_the_panel_of_a_unit_picked_on_the_field_is_in_view(page, site_url):
    """640 pixels high cannot hold the field and an English panel: the panel is shown whole, the field above it as
    far as the screen allows."""
    for lang in ("", "en/"):
        before, after = picked(page, site_url, lang)
        assert after["scrollY"] > before["scrollY"], (before, after)
        assert after["reserved"] <= after["top"] < after["bottom"] <= after["screen"], after
        assert after["fieldTop"] < after["top"] and after["fieldBottom"] > after["reserved"], after  # (part of) the field is still above it


WIDE_FONT = ".battle-ctl select { font-family: Verdana, 'DejaVu Sans', sans-serif; }"  # wider than Segoe UI: what a Linux machine or a Mac shows
WIDEST = 94  # its picture's widest option is the widest of the site ("#94 (Encounter level 100-100)")


@pytest.mark.parametrize("width", [1440, 390, 320])
@pytest.mark.parametrize("lang", ["", "en/"], ids=["zh", "en"])
def test_the_version_shown_in_a_units_picture_is_never_cut_short(page, site_url, width, lang):
    """Review item V04: the select repeated the unit's name in every option and was capped (16rem on a wide screen,
    12rem on a phone), so on most unit pages the option shown was cut inside the encounter level. The name stands
    in the label now and the options say the number and the level only. Measured under the machine's font and under
    a wider one: the first push of 0.8.0 passed here and failed on the Linux runner, whose font asked 260.78px for
    "#100 (Encounter level 1-45)" under a cap of 256px."""
    page.set_viewport_size({"width": width, "height": 900})
    for unit in (506, 100, WIDEST):
        for wide in (False, True):
            page.goto(f"{site_url}{lang}units/{unit}/")
            page.wait_for_function("document.querySelector('.battle-lab.js') !== null")
            if wide:
                page.add_style_tag(content=WIDE_FONT)
            state = page.evaluate(VERSION)
            assert state["natural"] <= state["box"] + 0.5, (unit, wide, state)  # the widest option fits the box: nothing is cut
            if width <= 600:
                assert state["share"] >= 0.95, (unit, wide, state)  # on a phone the select takes the whole width of its row
            if wide:
                continue
            # the unit's name stands in the label (before the select, on its own; the dot between is the stylesheet's)
            assert state["restored"] and state["name"] == state["expected"] and state["nameShown"] and state["caption"], state
            assert state["options"] and all(option.startswith("#") for option in state["options"]), state
