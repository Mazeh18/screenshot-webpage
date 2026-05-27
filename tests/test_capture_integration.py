import pytest
from playwright.sync_api import sync_playwright
from screenshot_webpage.capture import auto_scroll
from screenshot_webpage.config import Config


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        yield b
        b.close()


def test_auto_scroll_triggers_lazy_load(browser, serve_fixture):
    url = serve_fixture("tall_lazy.html")
    cfg = Config(scroll_step_px=400, scroll_delay_ms=50, max_scroll_height_px=10000)
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page()
    page.goto(url, wait_until="domcontentloaded")
    auto_scroll(page, cfg)
    assert page.locator("#marker").count() == 1
    ctx.close()


def test_auto_scroll_respects_max_height_cap(browser, serve_fixture):
    url = serve_fixture("tall_lazy.html")
    cfg = Config(scroll_step_px=200, scroll_delay_ms=10, max_scroll_height_px=400)
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page()
    page.goto(url, wait_until="domcontentloaded")
    auto_scroll(page, cfg)
    scroll_y = page.evaluate("window.scrollY")
    # cap is 400; should not have scrolled meaningfully past it
    assert scroll_y <= 600
    ctx.close()


from screenshot_webpage.capture import capture_url, Status


def test_capture_url_writes_png_for_normal_page(browser, serve_fixture, tmp_path):
    url = serve_fixture("normal_results.html")
    out = tmp_path / "001-normal.png"
    cfg = Config(scroll_step_px=200, scroll_delay_ms=10, max_scroll_height_px=2000,
                 navigation_timeout_s=10, per_url_timeout_s=20)
    status, detail = capture_url(browser, url, out, cfg)
    assert status is Status.OK
    assert detail is None
    assert out.exists()
    assert out.stat().st_size > 1000  # non-trivial PNG


def test_capture_url_reports_blocked_for_captcha_page(browser, serve_fixture, tmp_path):
    url = serve_fixture("captcha.html")
    out = tmp_path / "002-blocked.png"
    cfg = Config(scroll_step_px=200, scroll_delay_ms=10, max_scroll_height_px=2000,
                 navigation_timeout_s=10, per_url_timeout_s=20)
    status, detail = capture_url(browser, url, out, cfg)
    assert status is Status.BLOCKED
    assert not out.exists()


def test_capture_url_reports_error_for_unreachable(browser, tmp_path):
    cfg = Config(navigation_timeout_s=3, per_url_timeout_s=10)
    out = tmp_path / "003-err.png"
    status, detail = capture_url(browser, "http://127.0.0.1:1/never", out, cfg)
    assert status in (Status.ERROR, Status.TIMEOUT)
    assert detail  # has a message
    assert not out.exists()


def test_capture_url_reports_error_when_screenshot_path_unwritable(browser, serve_fixture, tmp_path):
    url = serve_fixture("normal_results.html")
    # Use a path inside a regular file (not a directory) - mkdir will refuse,
    # but capture_url uses parents=True, exist_ok=True; the screenshot itself
    # will fail because the parent isn't a directory.
    blocker = tmp_path / "blocker"
    blocker.write_text("not a directory")
    out = blocker / "shot.png"  # parent is a file, not a dir
    cfg = Config(scroll_step_px=200, scroll_delay_ms=10, max_scroll_height_px=2000,
                 navigation_timeout_s=10, per_url_timeout_s=20)
    status, detail = capture_url(browser, url, out, cfg)
    assert status is Status.ERROR
    assert detail and ("screenshot" in detail.lower() or "directory" in detail.lower() or "exists" in detail.lower())
    assert not out.exists()
