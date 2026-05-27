from pathlib import Path
import pytest
from screenshot_webpage.links import parse_links


def write(tmp_path: Path, content: str) -> Path:
    p = tmp_path / "links.txt"
    p.write_text(content, encoding="utf-8")
    return p


def test_parses_one_url_per_line(tmp_path):
    p = write(tmp_path, "https://example.com\nhttps://google.com/search?q=hi\n")
    urls, errors = parse_links(p)
    assert urls == ["https://example.com", "https://google.com/search?q=hi"]
    assert errors == []


def test_ignores_blank_lines_and_comments(tmp_path):
    p = write(tmp_path, "\n# a comment\nhttps://example.com\n   # indented comment\n\n")
    urls, errors = parse_links(p)
    assert urls == ["https://example.com"]
    assert errors == []


def test_strips_surrounding_whitespace(tmp_path):
    p = write(tmp_path, "   https://example.com   \n")
    urls, _ = parse_links(p)
    assert urls == ["https://example.com"]


def test_rejects_non_http_schemes(tmp_path):
    p = write(tmp_path, "ftp://example.com\nfile:///tmp/x\nhttps://ok.com\n")
    urls, errors = parse_links(p)
    assert urls == ["https://ok.com"]
    assert [e[0] for e in errors] == [1, 2]
    assert "scheme" in errors[0][2].lower()


def test_rejects_garbage_lines(tmp_path):
    p = write(tmp_path, "not a url\nhttps://ok.com\n")
    urls, errors = parse_links(p)
    assert urls == ["https://ok.com"]
    assert errors[0][0] == 1


def test_handles_crlf(tmp_path):
    p = tmp_path / "links.txt"
    p.write_bytes(b"https://example.com\r\nhttps://b.com\r\n")
    urls, _ = parse_links(p)
    assert urls == ["https://example.com", "https://b.com"]


def test_handles_utf8_bom(tmp_path):
    p = tmp_path / "links.txt"
    p.write_bytes(b"\xef\xbb\xbfhttps://example.com\n")
    urls, errors = parse_links(p)
    assert urls == ["https://example.com"]
    assert errors == []


def test_accepts_uppercase_scheme(tmp_path):
    p = write(tmp_path, "HTTPS://Example.com/Path\n")
    urls, _ = parse_links(p)
    assert urls == ["HTTPS://Example.com/Path"]


def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        parse_links(tmp_path / "nope.txt")
