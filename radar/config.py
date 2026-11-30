"""Load and check watch-radar's settings from config.toml.

Pure logic: no network calls, no email, no secrets.
"""

import tomllib
from pathlib import Path

CONFIG_PATH = Path(__file__).parent.parent / "config.toml"
LIMIT_KEYS = ("max_news",)
MAX_LIMIT = 10
AI_DEFAULTS = {"model": "gemini-3.1-flash-lite", "max_candidates": 60}
MAX_CANDIDATES = 100


def parse_config(text):
    """Parse TOML text into a checked settings dict.

    Raises ValueError with a message that says what to fix.
    """
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f"config.toml is not valid TOML: {error}") from error
    check_digest(data.get("digest"))
    check_feeds(data.get("feeds"))
    check_ai(data.get("ai"))
    return data


def load_config(path=CONFIG_PATH):
    """Read a config file from disk and return the checked settings."""
    return parse_config(Path(path).read_text(encoding="utf-8"))


def check_digest(digest):
    """Check that [digest] has every limit as a whole number from 0 to MAX_LIMIT."""
    if not isinstance(digest, dict):
        raise ValueError("config.toml needs a [digest] section.")
    for key in LIMIT_KEYS:
        value = digest.get(key)
        # bool is a subclass of int in Python, so rule it out explicitly
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"[digest] {key} must be a whole number.")
        if not 0 <= value <= MAX_LIMIT:
            raise ValueError(f"[digest] {key} must be between 0 and {MAX_LIMIT}.")


def check_feeds(feeds):
    """Check each feed: a unique name and an https address."""
    if not isinstance(feeds, list) or not feeds:
        raise ValueError("config.toml needs at least one [[feeds]] entry.")
    seen = set()
    for number, feed in enumerate(feeds, start=1):
        name = feed.get("name") if isinstance(feed, dict) else None
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"Feed #{number} needs a name.")
        key = name.strip().casefold()
        if key in seen:
            raise ValueError(f"{name.strip()} is listed more than once.")
        seen.add(key)
        url = feed.get("url")
        if not isinstance(url, str) or not url.strip().lower().startswith("https://"):
            raise ValueError(f"{name.strip()}: url must start with https://")


def check_ai(ai):
    """Check the optional [ai] section: a model ID and how many headlines the AI chooses from."""
    if ai is None:
        return
    if not isinstance(ai, dict):
        raise ValueError("[ai] must be a section.")
    model = ai.get("model", AI_DEFAULTS["model"])
    if not isinstance(model, str) or not model.strip():
        raise ValueError("[ai] model must be non-empty text.")
    count = ai.get("max_candidates", AI_DEFAULTS["max_candidates"])
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= MAX_CANDIDATES:
        raise ValueError(f"[ai] max_candidates must be a whole number from 1 to {MAX_CANDIDATES}.")


def ai_settings(config):
    """The [ai] settings with defaults filled in."""
    settings = {**AI_DEFAULTS, **config.get("ai", {})}
    settings["model"] = settings["model"].strip()
    return settings
