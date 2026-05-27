import json
from pathlib import Path
from screenshot_webpage.config import Config, load_config, DEFAULTS


def test_returns_defaults_when_file_missing(tmp_path):
    cfg = load_config(tmp_path / "config.json")
    assert cfg == Config(**DEFAULTS)


def test_overrides_top_level_keys(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({
        "max_scroll_height_px": 5000,
        "navigation_timeout_s": 10
    }))
    cfg = load_config(p)
    assert cfg.max_scroll_height_px == 5000
    assert cfg.navigation_timeout_s == 10
    # untouched keys retain defaults
    assert cfg.scroll_step_px == DEFAULTS["scroll_step_px"]


def test_overrides_viewport_partial(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"viewport": {"width": 1920}}))
    cfg = load_config(p)
    assert cfg.viewport == {"width": 1920, "height": DEFAULTS["viewport"]["height"]}


def test_ignores_unknown_keys(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"max_scroll_height_px": 1000, "garbage": 42}))
    cfg = load_config(p)
    assert cfg.max_scroll_height_px == 1000


def test_invalid_json_falls_back_to_defaults(tmp_path):
    p = tmp_path / "config.json"
    p.write_text("{not json}")
    cfg = load_config(p)
    assert cfg == Config(**DEFAULTS)
