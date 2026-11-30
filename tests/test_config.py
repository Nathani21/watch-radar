import pytest

from radar.config import (
    CONFIG_PATH,
    ai_settings,
    load_config,
    parse_config,
)

DIGEST = """
[digest]
max_news = 5
"""

FEEDS = """
[[feeds]]
name = "Fratello"
url = "https://www.fratellowatches.com/feed/"

[[feeds]]
name = "Monochrome"
url = "https://monochrome-watches.com/feed/"
"""


def feed(name='"Fratello"', url='"https://www.fratellowatches.com/feed/"'):
    """One [[feeds]] entry as TOML text."""
    return f"[[feeds]]\nname = {name}\nurl = {url}\n"


def test_real_config_is_valid():
    config = load_config(CONFIG_PATH)
    names = [feed["name"] for feed in config["feeds"]]
    assert "Fratello" in names
    assert all(feed["url"].startswith("https://") for feed in config["feeds"])


def test_valid_config_parses():
    config = parse_config(DIGEST + FEEDS)
    assert config["digest"]["max_news"] == 5
    assert [feed["name"] for feed in config["feeds"]] == ["Fratello", "Monochrome"]


def test_zero_hides_a_section():
    config = parse_config(DIGEST.replace("max_news = 5", "max_news = 0") + FEEDS)
    assert config["digest"]["max_news"] == 0


def test_invalid_toml():
    with pytest.raises(ValueError, match="not valid TOML"):
        parse_config("[digest\n")


def test_missing_digest():
    with pytest.raises(ValueError, match="needs a \\[digest\\] section"):
        parse_config(FEEDS)


def test_missing_limit():
    with pytest.raises(ValueError, match="max_news must be a whole number"):
        parse_config(DIGEST.replace("max_news = 5", "") + FEEDS)


@pytest.mark.parametrize("value", ["-1", "11"])
def test_limit_out_of_range(value):
    text = DIGEST.replace("max_news = 5", f"max_news = {value}") + FEEDS
    with pytest.raises(ValueError, match="between 0 and 10"):
        parse_config(text)


@pytest.mark.parametrize("value", ['"5"', "2.5", "true"])
def test_limit_wrong_type(value):
    text = DIGEST.replace("max_news = 5", f"max_news = {value}") + FEEDS
    with pytest.raises(ValueError, match="max_news must be a whole number"):
        parse_config(text)


def test_no_feeds():
    with pytest.raises(ValueError, match="at least one \\[\\[feeds\\]\\] entry"):
        parse_config(DIGEST)


@pytest.mark.parametrize("name", ['"  "', "3"])
def test_feed_without_name(name):
    with pytest.raises(ValueError, match="Feed #1 needs a name"):
        parse_config(DIGEST + feed(name=name))


def test_feed_must_be_a_table():
    with pytest.raises(ValueError, match="Feed #1 needs a name"):
        # Top-level keys must come before [digest], or TOML puts them inside it
        parse_config('feeds = ["https://www.fratellowatches.com/feed/"]\n' + DIGEST)


def test_duplicate_feed_ignores_case():
    text = DIGEST + FEEDS + feed(name='"fratello"')
    with pytest.raises(ValueError, match="listed more than once"):
        parse_config(text)


@pytest.mark.parametrize(
    "url",
    ['"http://www.fratellowatches.com/feed/"', '"javascript:alert(1)"', '""', "5"],
)
def test_feed_url_must_be_https(url):
    with pytest.raises(ValueError, match="Fratello: url must start with https://"):
        parse_config(DIGEST + feed(url=url))


def test_feed_without_url():
    with pytest.raises(ValueError, match="url must start with https://"):
        parse_config(DIGEST + '[[feeds]]\nname = "Fratello"\n')


def test_ai_section_is_optional_with_defaults():
    config = parse_config(DIGEST + FEEDS)
    assert ai_settings(config) == {"model": "gemini-3.1-flash-lite", "max_candidates": 60}


def test_ai_section_overrides_defaults():
    text = DIGEST + '[ai]\nmodel = " other-model "\nmax_candidates = 10\n' + FEEDS
    assert ai_settings(parse_config(text)) == {"model": "other-model", "max_candidates": 10}


@pytest.mark.parametrize(
    "ai_section, message",
    [
        ('model = ""', "model must be non-empty text"),
        ("model = 3", "model must be non-empty text"),
        ("max_candidates = 0", "max_candidates must be a whole number from 1 to 100"),
        ("max_candidates = 101", "max_candidates must be a whole number from 1 to 100"),
        ("max_candidates = true", "max_candidates must be a whole number"),
    ],
)
def test_bad_ai_section(ai_section, message):
    with pytest.raises(ValueError, match=message):
        parse_config(DIGEST + f"[ai]\n{ai_section}\n" + FEEDS)
