"""The lists' filters under a real browser: every option of every select gets chosen once.

Until 0.6.0 three of them (side, damage type, promotion) could not match a row, and no test had ever chosen
anything.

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
                assert select_["options"], (path, select_["key"])
                for number, option in enumerate(select_["options"], 1):
                    shown = select(page, bar, select_["key"], number)
                    assert option["matches"] > 0, (path, select_["key"], option)
                    assert shown == {"label": label_of(option["matches"], info["total"]), "rows": option["matches"]}, (path, select_["key"], option, shown)
                assert select(page, bar, select_["key"], 0) == {"label": label_of(info["total"], info["total"]), "rows": info["total"]}, path
