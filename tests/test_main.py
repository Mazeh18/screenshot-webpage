from pathlib import Path
import pytest
from screenshot_webpage import main as main_mod
from screenshot_webpage.capture import Status


def write_links(tmp_path: Path, lines: list[str]) -> Path:
    p = tmp_path / "links.txt"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def test_run_writes_run_log_with_ok_statuses(tmp_path, monkeypatch):
    links = write_links(tmp_path, ["https://a.com/?q=x", "https://b.com/?q=y"])
    calls = []

    def fake_capture(browser, url, output, cfg):
        calls.append(url)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(b"\x89PNG\r\n\x1a\nfake")
        return Status.OK, None

    monkeypatch.setattr(main_mod, "_capture_url", fake_capture)
    monkeypatch.setattr(main_mod, "_launch_browser", lambda: _FakeBrowser())
    monkeypatch.setattr(main_mod, "_solve_with_headed", lambda *a, **k: (Status.ERROR, "not called"))

    code = main_mod.run(links)
    assert code == 0
    assert len(calls) == 2

    out_dirs = [p for p in links.parent.iterdir() if p.is_dir() and p.name.startswith("screenshots-")]
    assert len(out_dirs) == 1
    out = out_dirs[0]
    log = (out / "run.log").read_text()
    assert "ok" in log
    assert "https://a.com/?q=x" in log
    assert (out / "001-a.com-x.png").exists()
    assert (out / "002-b.com-y.png").exists()


def test_run_falls_back_to_headed_on_block(tmp_path, monkeypatch):
    links = write_links(tmp_path, ["https://blocked.com/?q=z"])

    def fake_capture(browser, url, output, cfg):
        return Status.BLOCKED, "captcha"

    headed_calls = []

    def fake_solve(url, output, cfg, state):
        headed_calls.append(url)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(b"\x89PNG fake")
        return Status.OK, None

    monkeypatch.setattr(main_mod, "_capture_url", fake_capture)
    monkeypatch.setattr(main_mod, "_launch_browser", lambda: _FakeBrowser())
    monkeypatch.setattr(main_mod, "_solve_with_headed", fake_solve)

    code = main_mod.run(links)
    assert code == 0
    assert headed_calls == ["https://blocked.com/?q=z"]
    out = next(p for p in links.parent.iterdir() if p.name.startswith("screenshots-"))
    assert (out / "001-blocked.com-z.png").exists()


def test_run_returns_1_for_empty_links_file(tmp_path, monkeypatch):
    links = write_links(tmp_path, ["# comment only", ""])
    monkeypatch.setattr(main_mod, "_capture_url", lambda *a, **k: (Status.OK, None))
    monkeypatch.setattr(main_mod, "_launch_browser", lambda: _FakeBrowser())
    code = main_mod.run(links)
    assert code == 1


def test_run_returns_2_for_missing_file(tmp_path):
    code = main_mod.run(tmp_path / "nope.txt")
    assert code == 2


class _FakeBrowser:
    def close(self):
        pass
