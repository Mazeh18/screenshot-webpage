from pathlib import Path
import pytest
from screenshot_webpage import main as main_mod


def test_e2e_against_local_fixtures(tmp_path, serve_fixture):
    url1 = serve_fixture("normal_results.html")
    url2 = serve_fixture("tall_lazy.html")
    links = tmp_path / "links.txt"
    links.write_text(f"{url1}\n{url2}\n", encoding="utf-8")

    code = main_mod.run(links)
    assert code == 0

    out_dirs = [p for p in tmp_path.iterdir() if p.is_dir() and p.name.startswith("screenshots-")]
    assert len(out_dirs) == 1
    out = out_dirs[0]
    pngs = sorted(out.glob("*.png"))
    assert len(pngs) == 2
    for png in pngs:
        assert png.stat().st_size > 1000
    log_content = (out / "run.log").read_text()
    assert log_content.count(" ok ") == 2
