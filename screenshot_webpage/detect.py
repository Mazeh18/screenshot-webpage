from dataclasses import dataclass


_BLOCK_FRAGMENTS = (
    "captcha",
    "recaptcha",
    "unusual traffic",
    "are you a robot",
    "robot or human",
    "verify you are human",
    "verify you are not a robot",
    "i'm not a robot",
    "im not a robot",
    "press and hold",
    "press & hold",
    "pardon our interruption",
    "checking your browser",
    "just a moment",
    "access denied",
    "before you continue",
)


@dataclass(frozen=True)
class PageSnapshot:
    title: str
    body_text: str
    status: int
    height_px: int


def detect_block(snap: PageSnapshot) -> bool:
    if snap.status >= 400:
        return True
    haystack = f"{snap.title}\n{snap.body_text}".lower()
    if any(fragment in haystack for fragment in _BLOCK_FRAGMENTS):
        return True
    if snap.height_px < 600:
        return True
    if len(snap.body_text) < 200:
        return True
    return False
