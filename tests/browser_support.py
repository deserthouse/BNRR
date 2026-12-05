"""What the browser test modules share: the built site served from a local port, the engine check, a guard against
page errors, and helpers that open the two interactive views.

Needs pytest-playwright and its engine (requirements-ci.txt); a test module that uses these skips where neither is
installed (see the top of tests/test_browser.py for the two lines that do it).
"""
from __future__ import annotations

import functools
import http.server
import threading

import pytest

PHONE = pytest.mark.browser_context_args(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
SMALL_PHONE = pytest.mark.browser_context_args(viewport={"width": 320, "height": 640}, has_touch=True, is_mobile=True)
NO_SCRIPT_PHONE = pytest.mark.browser_context_args(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True,
                                                   java_script_enabled=False)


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


def _listen(directory):
    """A local port for the site, tried from a fixed base upwards. Left to the system, the port comes out of its
    ephemeral range, which includes ports Chromium refuses as unsafe (1720 did: net::ERR_UNSAFE_PORT)."""
    for port in range(18080, 18180):
        try:
            return _Server(("127.0.0.1", port), functools.partial(_Quiet, directory=directory))
        except OSError:
            continue
    raise RuntimeError("no free port between 18080 and 18179 for the site under test")


@pytest.fixture(scope="module")
def site_url(site):
    """The site built once per session, served from a local port."""
    server = _listen(str(site))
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
