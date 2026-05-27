from playwright.sync_api import Page
from screenshot_webpage.config import Config


def auto_scroll(page: Page, cfg: Config) -> int:
    """Scroll the page down by step_px until cap or no-progress.

    Returns final document scrollHeight.
    """
    step = cfg.scroll_step_px
    delay_ms = cfg.scroll_delay_ms
    cap = cfg.max_scroll_height_px

    cumulative = 0
    last_y = -1
    stalled = 0
    while cumulative < cap:
        page.evaluate(f"window.scrollBy(0, {step})")
        page.wait_for_timeout(delay_ms)
        y = page.evaluate("window.scrollY")
        if y == last_y:
            stalled += 1
            if stalled >= 2:
                break
        else:
            stalled = 0
        last_y = y
        cumulative += step

    page.evaluate("window.scrollTo(0, 0)")
    return page.evaluate("document.documentElement.scrollHeight")


def wait_for_assets(page: Page, timeout_ms: int = 15000) -> None:
    """Force lazy images to load eagerly and wait for network + images + DOM to settle.

    Best-effort: every step swallows its own errors so we always proceed to
    screenshot rather than abort over a slow third-party asset.
    """
    try:
        page.evaluate(
            """() => {
                document.querySelectorAll('img').forEach(img => {
                    if (img.loading === 'lazy') img.loading = 'eager';
                    if (img.dataset && img.dataset.src && !img.src) {
                        img.src = img.dataset.src;
                    }
                    if (img.dataset && img.dataset.srcset && !img.srcset) {
                        img.srcset = img.dataset.srcset;
                    }
                });
            }"""
        )
    except Exception:
        pass
    try:
        page.wait_for_load_state("networkidle", timeout=timeout_ms)
    except Exception:
        pass
    try:
        page.wait_for_function(
            """() => {
                const imgs = Array.from(document.querySelectorAll('img'));
                return imgs.every(img => !img.src || img.complete);
            }""",
            timeout=timeout_ms,
        )
    except Exception:
        pass
    # SPAs like Best Buy keep firing background analytics so networkidle never
    # triggers; wait until the DOM itself stops changing for ~2s instead.
    try:
        page.wait_for_function(
            """() => {
                const sig = () => JSON.stringify({
                    nodes: document.getElementsByTagName('*').length,
                    imgs: document.images.length,
                    height: document.documentElement.scrollHeight,
                    textLen: (document.body ? document.body.innerText.length : 0),
                });
                if (!window.__sw_stable) {
                    window.__sw_stable = { last: sig(), stableCount: 0 };
                    return false;
                }
                const cur = sig();
                if (cur === window.__sw_stable.last) {
                    window.__sw_stable.stableCount += 1;
                } else {
                    window.__sw_stable.last = cur;
                    window.__sw_stable.stableCount = 0;
                }
                return window.__sw_stable.stableCount >= 4;
            }""",
            timeout=timeout_ms,
            polling=500,
        )
    except Exception:
        pass
    # Reset the stability marker so the next URL on the same page object
    # (only relevant in the headed-fallback path) starts fresh.
    try:
        page.evaluate("() => { window.__sw_stable = undefined; }")
    except Exception:
        pass


from enum import Enum
from pathlib import Path
from playwright.sync_api import Browser, Error as PWError, TimeoutError as PWTimeout
from screenshot_webpage.detect import PageSnapshot, detect_block


class Status(str, Enum):
    OK = "ok"
    BLOCKED = "blocked"
    TIMEOUT = "timeout"
    ERROR = "error"


def take_snapshot(page, response_status: int) -> PageSnapshot:
    body_text = page.evaluate("document.body ? document.body.innerText : ''") or ""
    title = page.title() or ""
    height = page.evaluate("document.documentElement.scrollHeight") or 0
    return PageSnapshot(title=title, body_text=body_text, status=response_status, height_px=int(height))


def capture_url(browser: Browser, url: str, output: Path, cfg: Config) -> tuple[Status, str | None]:
    ctx = browser.new_context(viewport=cfg.viewport)
    page = ctx.new_page()
    try:
        try:
            response = page.goto(url, wait_until="domcontentloaded",
                                 timeout=cfg.navigation_timeout_s * 1000)
        except PWTimeout as e:
            return Status.TIMEOUT, f"navigation timeout: {e}"
        except PWError as e:
            return Status.ERROR, f"navigation error: {e}"

        status_code = response.status if response else 0
        try:
            auto_scroll(page, cfg)
        except PWError as e:
            return Status.ERROR, f"scroll error: {e}"

        wait_for_assets(page, timeout_ms=15000)

        snap = take_snapshot(page, status_code)
        if detect_block(snap):
            return Status.BLOCKED, f"title={snap.title!r} status={snap.status} height={snap.height_px}"

        try:
            output.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(output), full_page=True)
        except (PWError, OSError) as e:
            return Status.ERROR, f"screenshot failed: {e}"
        return Status.OK, None
    finally:
        ctx.close()
