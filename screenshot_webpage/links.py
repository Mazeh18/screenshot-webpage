from pathlib import Path
from urllib.parse import urlparse


def parse_links(path: Path) -> tuple[list[str], list[tuple[int, str, str]]]:
    """Read a UTF-8 text file and return (urls, errors).

    urls preserves source order. errors is a list of (line_number, raw, reason).
    """
    text = Path(path).read_text(encoding="utf-8-sig")
    urls: list[str] = []
    errors: list[tuple[int, str, str]] = []
    for lineno, raw in enumerate(text.splitlines(), start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parsed = urlparse(stripped)
        if parsed.scheme.lower() not in {"http", "https"}:
            errors.append((lineno, raw, f"unsupported scheme: {parsed.scheme!r}"))
            continue
        if not parsed.netloc:
            errors.append((lineno, raw, "missing host"))
            continue
        urls.append(stripped)
    return urls, errors
