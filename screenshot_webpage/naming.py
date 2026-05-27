import re
from urllib.parse import urlparse, parse_qs, unquote


_QUERY_KEYS = ("q", "k", "query", "search_query")
_SLUG_MAX = 40


def _slugify(text: str) -> str:
    ascii_only = text.encode("ascii", "ignore").decode("ascii")
    lowered = ascii_only.lower()
    dashed = re.sub(r"[^a-z0-9]+", "-", lowered)
    trimmed = dashed.strip("-")
    return trimmed[:_SLUG_MAX]


def _host(netloc: str) -> str:
    host = netloc.lower().split(":", 1)[0]
    if host.startswith("www."):
        host = host[len("www."):]
    return host


def _slug_from_url(parsed) -> str:
    qs = parse_qs(parsed.query, keep_blank_values=False)
    for key in _QUERY_KEYS:
        if key in qs and qs[key]:
            return _slugify(unquote(qs[key][0]))
    path = unquote(parsed.path or "")
    slug = _slugify(path)
    return slug or "none"


def make_filename(seq: int, url: str) -> str:
    parsed = urlparse(url)
    host = _host(parsed.netloc)
    slug = _slug_from_url(parsed)
    return f"{seq:03d}-{host}-{slug}.png"
