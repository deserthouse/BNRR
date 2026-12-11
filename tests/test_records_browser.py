"""0.8.0 under a real browser: on a phone every list is a stack of records that still filters, and no table of any
kind of page squeezes a chip to one character a line.

Needs pytest-playwright and its engine (requirements-ci.txt); skipped where neither is installed.
"""
from __future__ import annotations

import re

import pytest

pytest.importorskip("playwright.sync_api", reason="pytest-playwright is not installed here (see requirements-ci.txt)")

from browser_support import site_url  # noqa: E402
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
