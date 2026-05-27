from screenshot_webpage.naming import make_filename


def test_google_query():
    out = make_filename(1, "https://www.google.com/search?q=iphone+15+pro")
    assert out == "001-google.com-iphone-15-pro.png"


def test_amazon_query():
    out = make_filename(7, "https://www.amazon.com/s?k=coffee%20grinder")
    assert out == "007-amazon.com-coffee-grinder.png"


def test_youtube_query():
    out = make_filename(2, "https://www.youtube.com/results?search_query=lo-fi+beats")
    assert out == "002-youtube.com-lo-fi-beats.png"


def test_falls_back_to_path_slug():
    out = make_filename(3, "https://example.com/products/red-shoes/")
    assert out == "003-example.com-products-red-shoes.png"


def test_empty_path_uses_none():
    out = make_filename(4, "https://example.com/")
    assert out == "004-example.com-none.png"


def test_non_ascii_query_is_transliterated_or_dropped():
    out = make_filename(5, "https://www.google.com/search?q=café")
    # 'café' → 'caf' after non-ascii drop; either 'caf' or 'cafe' acceptable, but must be ASCII
    assert out.startswith("005-google.com-")
    assert out.endswith(".png")
    name = out[len("005-google.com-"):-len(".png")]
    assert all(c.isascii() for c in name)
    assert name  # not empty


def test_truncates_long_slug_to_40_chars():
    long_q = "a" * 200
    out = make_filename(6, f"https://example.com/search?q={long_q}")
    name = out[len("006-example.com-"):-len(".png")]
    assert len(name) == 40
    assert name == "a" * 40


def test_strips_leading_www():
    out = make_filename(8, "https://www.example.com/search?q=hi")
    assert out.startswith("008-example.com-")


def test_collapses_repeated_dashes():
    out = make_filename(9, "https://example.com/search?q=hello!!!world")
    name = out[len("009-example.com-"):-len(".png")]
    assert "--" not in name
    assert name == "hello-world"


def test_sequence_zero_pads_to_three_digits():
    assert make_filename(42, "https://example.com/").startswith("042-")
    assert make_filename(123, "https://example.com/").startswith("123-")
    assert make_filename(1234, "https://example.com/").startswith("1234-")  # no truncation, just no extra padding
