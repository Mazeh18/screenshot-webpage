from __future__ import annotations
import sys
import datetime as dt
from pathlib import Path
from typing import Callable

from playwright.sync_api import sync_playwright, Browser, BrowserContext
from screenshot_webpage.links import parse_links
from screenshot_webpage.naming import make_filename
from screenshot_webpage.config import load_config, Config
from screenshot_webpage.capture import capture_url, auto_scroll, take_snapshot, wait_for_assets, Status
from screenshot_webpage.detect import detect_block


# Indirections so tests can monkeypatch.
_capture_url: Callable = capture_url
def _launch_browser() -> Browser:
    pw = sync_playwright().start()
    browser = pw.chromium.launch(headless=True)
    browser._pw = pw  # keep playwright alive on the browser object
    return browser


def _config_path_for(exe_dir: Path) -> Path:
    return exe_dir / "config.json"


def _exe_dir() -> Path:
    # When frozen by PyInstaller, sys.executable is the exe itself.
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


def _make_output_dir(input_path: Path) -> Path:
    stamp = dt.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    out = input_path.parent / f"screenshots-{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    return out


def _pick_file() -> Path | None:
    try:
        from tkinter import Tk, filedialog
    except Exception:
        return None
    root = Tk()
    root.withdraw()
    try:
        chosen = filedialog.askopenfilename(
            title="Select a links .txt file",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
    finally:
        root.destroy()
    return Path(chosen) if chosen else None


_STEALTH_ARGS = ["--disable-blink-features=AutomationControlled"]


def _best_effort_capture(page, output: Path, status: Status,
                         detail: str) -> tuple[Status, str | None]:
    """Try to screenshot whatever's currently on screen so the user has something
    on disk even when the page couldn't be 'solved'. Swallows failures."""
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(output), full_page=True)
    except Exception:
        pass
    return status, detail


def _ensure_headed_browser(state: dict, cfg: Config) -> tuple[BrowserContext | None, str | None]:
    """Make sure state has a live headed browser + context. Returns (context, error_detail)."""
    # If we already have a context, check it's still alive.
    ctx = state.get("context")
    if ctx is not None:
        try:
            _ = ctx.pages  # raises if context/browser is closed
            return ctx, None
        except Exception:
            state.pop("context", None)
            state.pop("browser", None)

    pw = state.get("pw")
    if pw is None:
        return None, "no playwright handle available for headed fallback"

    # Prefer the user's installed Chrome — bundled Chromium is easily fingerprinted by
    # anti-bot scripts (Walmart's PerimeterX, etc). Fall back to bundled if not available.
    browser = None
    for kwargs in (
        {"channel": "chrome", "headless": False, "slow_mo": 50, "args": _STEALTH_ARGS},
        {"headless": False, "slow_mo": 50, "args": _STEALTH_ARGS},
    ):
        try:
            browser = pw.chromium.launch(**kwargs)
            break
        except Exception:
            browser = None
    if browser is None:
        return None, "could not launch headed chromium"

    try:
        context = browser.new_context(viewport=cfg.viewport)
    except Exception as e:
        try:
            browser.close()
        except Exception:
            pass
        return None, f"could not open headed context: {e}"

    state.update(browser=browser, context=context)
    return context, None


def _solve_with_headed(url: str, output: Path, cfg: Config,
                       state: dict) -> tuple[Status, str | None]:
    """Open a persistent headed context (shared across all blocked URLs in the run) and capture.

    `state` is a dict carrying the live Browser/Context handles across calls, plus the
    shared Playwright handle (key "pw") owned by run(). A second sync_playwright instance
    cannot be started in the same thread, so we reuse the existing one.
    """
    context, ctx_err = _ensure_headed_browser(state, cfg)
    if context is None:
        return Status.ERROR, ctx_err

    try:
        page = context.new_page()
    except Exception as e:
        return Status.BLOCKED, f"headed context unavailable: {e}"

    try:
        try:
            response = page.goto(url, wait_until="domcontentloaded",
                                 timeout=cfg.navigation_timeout_s * 1000)
        except Exception as e:
            return Status.ERROR, f"headed navigation error: {e}"

        # Wait up to 120 s for the user to solve. Require a few consecutive
        # 'looks solved' snapshots before declaring done, so that a single
        # mid-redirect snapshot (e.g. Google after reCAPTCHA) doesn't trip us.
        deadline_ms = 120_000
        elapsed = 0
        poll = 1500
        stable_needed = 2
        stable = 0
        last_status_code = response.status if response else 0
        solved = False
        while elapsed < deadline_ms:
            try:
                page.wait_for_timeout(poll)
                elapsed += poll
                snap = take_snapshot(page, last_status_code)
            except Exception as e:
                msg = str(e).lower()
                # "Execution context was destroyed" means the page just navigated
                # (typically: user just solved the challenge). Wait for the new
                # context to be ready, reset stability, and keep polling.
                if "execution context was destroyed" in msg or "frame was detached" in msg:
                    try:
                        page.wait_for_load_state("load", timeout=10000)
                    except Exception:
                        pass
                    stable = 0
                    continue
                return _best_effort_capture(
                    page, output, Status.BLOCKED,
                    f"headed window closed or page errored: {e}",
                )
            if snap.height_px >= 1000 and not detect_block(snap):
                stable += 1
                if stable >= stable_needed:
                    solved = True
                    break
            else:
                stable = 0
        if not solved:
            return _best_effort_capture(
                page, output, Status.BLOCKED, "headed timeout (saved best-effort)",
            )

        # Page looks stable. Let any final navigation settle before scrolling.
        try:
            page.wait_for_load_state("load", timeout=10000)
        except Exception:
            pass
        try:
            page.wait_for_load_state("networkidle", timeout=5000)
        except Exception:
            pass

        # auto_scroll runs JS in the page; if the page navigated again at the
        # last moment, retry once after waiting for the next load to settle.
        try:
            auto_scroll(page, cfg)
        except Exception:
            try:
                page.wait_for_load_state("load", timeout=10000)
                auto_scroll(page, cfg)
            except Exception:
                pass  # proceed to screenshot anyway; partial scroll is fine
        wait_for_assets(page, timeout_ms=15000)
        try:
            output.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(output), full_page=True)
        except Exception as e:
            return Status.ERROR, f"headed capture error: {e}"
        print(f"  captured {output.name}")
        return Status.OK, None
    finally:
        try:
            page.close()
        except Exception:
            pass


def _close_headed(state: dict) -> None:
    # pw is owned by run(); only close resources _solve_with_headed created.
    for key, method in (("context", "close"), ("browser", "close")):
        if key in state:
            try:
                getattr(state[key], method)()
            except Exception:
                pass


def _resolve_input(argv: list[str]) -> Path | None:
    if len(argv) >= 2 and argv[1]:
        return Path(argv[1])
    return _pick_file()


def run(input_path: Path | None) -> int:
    if input_path is None:
        return 0
    input_path = Path(input_path)
    if not input_path.exists() or not input_path.is_file():
        print(f"error: cannot read {input_path}", file=sys.stderr)
        return 2

    try:
        urls, parse_errors = parse_links(input_path)
    except (OSError, UnicodeDecodeError) as e:
        print(f"error: cannot read {input_path}: {e}", file=sys.stderr)
        return 2

    if not urls:
        print("warning: no valid URLs in input file", file=sys.stderr)
        return 1

    cfg = load_config(_config_path_for(_exe_dir()))
    out_dir = _make_output_dir(input_path)
    log_path = out_dir / "run.log"
    log_lines: list[str] = []
    for lineno, raw, reason in parse_errors:
        log_lines.append(f"- skip line:{lineno} {reason}: {raw!r}")

    browser = _launch_browser()
    # Seed the headed fallback state with the existing playwright handle so it
    # never tries to start a second sync_playwright (Playwright forbids that).
    headed_state: dict = {"pw": getattr(browser, "_pw", None)}
    try:
        for seq, url in enumerate(urls, start=1):
            filename = make_filename(seq, url)
            output = out_dir / filename
            print(f"[{seq}/{len(urls)}] {url}")
            status, detail = _capture_url(browser, url, output, cfg)
            if status is Status.BLOCKED:
                print(f"  blocked - opening visible browser for manual solve")
                status, detail = _solve_with_headed(url, output, cfg, headed_state)
            line = f"{seq:03d} {status.value} {url}"
            if detail:
                line += f" [{detail}]"
            log_lines.append(line)
            log_path.write_text("\n".join(log_lines) + "\n", encoding="utf-8")
    finally:
        try:
            browser.close()
        except Exception:
            pass
        if hasattr(browser, "_pw"):
            try:
                browser._pw.stop()
            except Exception:
                pass
        _close_headed(headed_state)

    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    return run(_resolve_input(argv))


if __name__ == "__main__":
    sys.exit(main())
