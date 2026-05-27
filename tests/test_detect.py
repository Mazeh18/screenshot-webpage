from dataclasses import dataclass
from pathlib import Path
from screenshot_webpage.detect import detect_block, PageSnapshot


FIXTURES = Path(__file__).parent / "fixtures"


def _snapshot(title: str, body_text: str, status: int = 200, height: int = 2000) -> PageSnapshot:
    return PageSnapshot(title=title, body_text=body_text, status=status, height_px=height)


def test_ok_page_is_not_blocked():
    body = FIXTURES.joinpath("normal_results.html").read_text()
    snap = _snapshot("iphone 15 - Google Search", body, status=200, height=4000)
    assert detect_block(snap) is False


def test_captcha_title_is_blocked():
    snap = _snapshot("Please complete the captcha", "verify human", status=200, height=2000)
    assert detect_block(snap) is True


def test_unusual_traffic_title_is_blocked():
    snap = _snapshot("Our systems have detected unusual traffic", "blah" * 50, height=2000)
    assert detect_block(snap) is True


def test_access_denied_title_is_blocked():
    snap = _snapshot("Access Denied", "denied" * 50, height=2000)
    assert detect_block(snap) is True


def test_error_status_is_blocked():
    snap = _snapshot("Server Error", "x" * 500, status=503, height=2000)
    assert detect_block(snap) is True


def test_short_page_is_blocked():
    snap = _snapshot("Short", "x" * 500, height=400)
    assert detect_block(snap) is True


def test_low_body_text_is_blocked():
    snap = _snapshot("OK", "tiny", height=3000)
    assert detect_block(snap) is True


def test_title_match_is_case_insensitive():
    snap = _snapshot("CAPTCHA Required", "verify" * 50, height=2000)
    assert detect_block(snap) is True


def test_unusual_traffic_in_body_is_blocked():
    # Real Google captcha page: title is normal, "unusual traffic" appears in body.
    body = (
        "About this page Our systems have detected unusual traffic from your computer "
        "network. This page checks to see if it's really you sending the requests, and "
        "not a robot. Why did this happen? IP address: 99.186.86.45 Time: 2026-05-25"
    )
    snap = _snapshot("Google", body, height=2000)
    assert detect_block(snap) is True


def test_walmart_press_and_hold_in_body_is_blocked():
    body = (
        "Robot or human? Activate and hold the button to confirm that you're human. "
        "Thank You! PRESS & HOLD Terms of Use Privacy Policy Do Not Sell My Personal "
        "Information Request My Personal Information"
    )
    snap = _snapshot("", body, height=2000)
    assert detect_block(snap) is True


def test_recaptcha_widget_in_body_is_blocked():
    body = "I'm not a robot reCAPTCHA " + "padding text " * 30
    snap = _snapshot("Sign in", body, height=2000)
    assert detect_block(snap) is True


def test_cloudflare_challenge_in_body_is_blocked():
    body = "Just a moment... Checking your browser before accessing the site. " * 5
    snap = _snapshot("Just a moment...", body, height=2000)
    assert detect_block(snap) is True
