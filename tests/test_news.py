import http.client
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from radar.news import (
    MAX_PAGES,
    clean,
    collect_feed,
    collect_news,
    is_recent,
    merge_duplicates,
    newest_first,
    page_url,
    parse_date,
    parse_feed,
    reaches_back,
)

FIXTURES = Path(__file__).parent / "fixtures"
FRATELLO = (FIXTURES / "feed_fratello.xml").read_text(encoding="utf-8")
FRATELLO_PAGE2 = (FIXTURES / "feed_fratello_page2.xml").read_text(encoding="utf-8")
EMPTY = "<rss><channel></channel></rss>"
MONOCHROME = (FIXTURES / "feed_monochrome.xml").read_text(encoding="utf-8")
EDGE_CASES = (FIXTURES / "feed_edge_cases.xml").read_text(encoding="utf-8")
NOW = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
FEEDS = {
    "feeds": [
        {"name": "Fratello", "url": "https://www.fratellowatches.com/feed/"},
        {"name": "Monochrome", "url": "https://monochrome-watches.com/feed/"},
    ]
}


def make_item(title, hours_ago=1, source="Fratello"):
    """An article dict like parse_feed returns, published `hours_ago` before NOW."""
    return {
        "title": title,
        "link": f"https://example.com/{title}",
        "source": source,
        "published": NOW - timedelta(hours=hours_ago),
        "tags": [],
    }


def saved_feeds(url):
    """Answer each feed URL with its saved response; no network.

    Fratello has pages 1 and 2 saved; any later page, or Monochrome's page 2, is empty.
    """
    if url == "https://www.fratellowatches.com/feed/":
        return FRATELLO
    if url == "https://www.fratellowatches.com/feed/?paged=2":
        return FRATELLO_PAGE2
    if url == "https://monochrome-watches.com/feed/":
        return MONOCHROME
    return EMPTY


@pytest.mark.parametrize("text, expected", [("  a   b ", "a b"), (None, ""), ("", "")])
def test_clean(text, expected):
    assert clean(text) == expected


def test_parse_date_gmt():
    assert parse_date("Sun, 22 Nov 2026 09:30:00 GMT") == datetime(
        2026, 11, 22, 9, 30, tzinfo=timezone.utc
    )


def test_parse_date_minus_zero_is_utc():
    assert parse_date("Sat, 21 Nov 2026 14:05:00 -0000").tzinfo == timezone.utc


@pytest.mark.parametrize("text", [None, "", "not a date"])
def test_parse_date_invalid(text):
    assert parse_date(text) is None


def test_parse_feed_reads_real_fratello_feed():
    items = parse_feed(FRATELLO, "Fratello")
    assert len(items) == 10
    first = items[0]
    assert first["title"] == (
        "Introducing The Louis Vuitton Tambour Convergence Mirror Steel: U Can’t Touch This"
    )
    assert first["link"] == (
        "https://www.fratellowatches.com/introducing-the-louis-vuitton-tambour-convergence-mirror-steel/"
    )
    assert first["source"] == "Fratello"
    assert first["published"] == datetime(2026, 11, 30, 10, 0, 54, tzinfo=timezone.utc)
    assert first["tags"] == ["Watch Releases", "Watch Releases 2026"]


def test_parse_feed_decodes_html_entities_in_titles():
    titles = [item["title"] for item in parse_feed(MONOCHROME, "Monochrome")]
    assert "Introducing – Citizen Drops 4 Limited Editions of its Sharp Series 8 831 Automatic" in titles


def test_parse_feed_edge_cases():
    items = parse_feed(EDGE_CASES, "Edge")
    # The items without a link or a title are skipped; a broken date is kept as None
    assert [item["title"] for item in items] == [
        "Introducing the Example Diver",
        "A release with a broken date",
    ]
    assert items[0]["published"].tzinfo == timezone.utc
    assert items[1]["published"] is None
    assert items[0]["tags"] == []


def test_parse_feed_rejects_a_blocked_page():
    blocked = "<!DOCTYPE html><html><head><title>Attention Required! | Cloudflare</title>"
    with pytest.raises(ValueError, match="not valid XML"):
        parse_feed(blocked, "WatchTime")


@pytest.mark.parametrize(
    "text, shown",
    [
        ("<html><body>Blocked</body></html>", "<html>"),
        ("<rss></rss>", "<rss>"),
        ('<feed xmlns="http://www.w3.org/2005/Atom"></feed>', "Atom}feed>"),
    ],
)
def test_parse_feed_rejects_valid_xml_that_is_not_rss(text, shown):
    with pytest.raises(ValueError, match="not an RSS feed") as error:
        parse_feed(text, "Fratello")
    assert shown in str(error.value)


def test_collect_news_reports_a_tidy_blocked_page():
    config = {"feeds": [FEEDS["feeds"][0]]}
    blocked = "<html><body>Blocked</body></html>"
    items, errors = collect_news(config, NOW, fetch=lambda url: blocked)
    assert items == []
    assert errors == ["Fratello: not an RSS feed (got <html>)"]


def test_parse_feed_empty_channel():
    assert parse_feed("<rss><channel></channel></rss>", "Fratello") == []


def test_is_recent_boundaries():
    assert is_recent(make_item("a", hours_ago=7 * 24), NOW)
    assert not is_recent(make_item("a", hours_ago=7 * 24 + 0.01), NOW)
    assert not is_recent({**make_item("a"), "published": None}, NOW)


def test_merge_duplicates_ignores_case_and_punctuation():
    first = make_item("New Release: MING 51.01 Halo!", source="aBlogtoWatch")
    second = make_item("new release ming 51 01 halo", source="Fratello")
    assert merge_duplicates([first, second]) == [first]


def test_merge_duplicates_keeps_different_stories():
    assert len(merge_duplicates([make_item("One"), make_item("Two")])) == 2


def test_newest_first():
    items = [make_item("old", hours_ago=5), make_item("new", hours_ago=1)]
    assert [item["title"] for item in newest_first(items)] == ["new", "old"]


def test_collect_news_offline_mixes_sites_newest_first():
    items, errors = collect_news(FEEDS, NOW, fetch=saved_feeds)
    assert errors == []
    assert len(items) == 30  # Fratello pages 1 and 2 plus Monochrome: all from the last 7 days
    assert [(item["source"], item["title"][:30]) for item in items[:3]] == [
        ("Fratello", "Introducing The Louis Vuitton "),
        ("Monochrome", "Introducing – Formex x Scottis"),
        ("Monochrome", "Introducing – Discovering Ukiy"),
    ]


def test_collect_news_keeps_only_the_last_week():
    later = NOW + timedelta(days=4)  # 4 Dec 12:00: only articles from 27 Nov 12:00 count
    items, _ = collect_news(FEEDS, later, fetch=saved_feeds)
    assert all(item["published"] >= later - timedelta(days=7) for item in items)
    assert len(items) == 15  # 8 from Fratello (page 2 is all older), 7 from Monochrome


def test_collect_news_reports_a_blocked_site_and_keeps_the_rest():
    config = {"feeds": [{"name": "WatchTime", "url": "https://www.watchtime.com/feed/"}, *FEEDS["feeds"]]}

    def fetch(url):
        if "watchtime" in url:
            return "<!DOCTYPE html><html>Sorry, you have been blocked"
        return saved_feeds(url)

    items, errors = collect_news(config, NOW, fetch=fetch)
    assert len(items) == 30
    assert len(errors) == 1 and errors[0].startswith("WatchTime: feed is not valid XML")


def test_collect_news_survives_broken_http_response():
    fetched = []

    def fetch(url):
        fetched.append(url)
        if "fratellowatches" in url:
            raise http.client.IncompleteRead(b"partial")
        return saved_feeds(url)

    items, errors = collect_news(FEEDS, NOW, fetch=fetch)
    # The feed after the broken one is still fetched (Monochrome page 1, then its empty page 2)
    assert fetched[1:] == [
        "https://monochrome-watches.com/feed/",
        "https://monochrome-watches.com/feed/?paged=2",
    ]
    assert {item["source"] for item in items} == {"Monochrome"}
    assert len(errors) == 1 and errors[0].startswith("Fratello: ")


# --- older pages


@pytest.mark.parametrize(
    "url, page, expected",
    [
        ("https://example.com/feed/", 1, "https://example.com/feed/"),
        ("https://example.com/feed/", 2, "https://example.com/feed/?paged=2"),
        ("https://example.com/feed/?paged=2", 3, "https://example.com/feed/?paged=3"),
        ("https://example.com/feed/?cat=5", 2, "https://example.com/feed/?cat=5&paged=2"),
    ],
)
def test_page_url(url, page, expected):
    assert page_url(url, page) == expected


def test_reaches_back():
    assert reaches_back([make_item("a", hours_ago=24), make_item("b", hours_ago=2)], NOW)
    assert not reaches_back([make_item("a", hours_ago=8 * 24)], NOW)
    assert not reaches_back([{**make_item("a"), "published": None}], NOW)
    assert not reaches_back([], NOW)


def test_collect_feed_reads_page_2_when_page_1_is_all_this_week():
    fetched = []

    def fetch(url):
        fetched.append(url)
        return saved_feeds(url)

    articles, error = collect_feed("Fratello", "https://www.fratellowatches.com/feed/", NOW, fetch)
    assert error is None
    assert len(articles) == 20
    assert articles[-1]["title"].startswith("After Hours In Glashütte")  # 24 Nov, from page 2
    # Page 2 still reached back into the week, so page 3 was tried (empty) and stopped it
    assert fetched == [
        "https://www.fratellowatches.com/feed/",
        "https://www.fratellowatches.com/feed/?paged=2",
        "https://www.fratellowatches.com/feed/?paged=3",
    ]


def test_collect_feed_stops_when_a_page_reaches_past_the_week():
    later = NOW + timedelta(days=4)  # page 1's oldest (27 Nov 06:00) is before the cut-off
    fetched = []

    def fetch(url):
        fetched.append(url)
        return saved_feeds(url)

    collect_feed("Fratello", "https://www.fratellowatches.com/feed/", later, fetch)
    assert fetched == ["https://www.fratellowatches.com/feed/"]


def test_collect_feed_stops_if_a_feed_ignores_paging():
    fetched = []

    def same_page_every_time(url):
        fetched.append(url)
        return FRATELLO

    url = "https://example.com/feed/"
    articles, error = collect_feed("Fratello", url, NOW, same_page_every_time)
    assert (len(articles), error) == (10, None)
    assert len(fetched) == 2  # page 2 brought nothing new, so it stopped


def test_collect_feed_never_reads_more_than_max_pages():
    fetched = []

    def endless(url):
        fetched.append(url)
        page = len(fetched)
        return (
            '<rss><channel><item><title>Post {0}</title><link>https://example.com/{0}</link>'
            "<pubDate>Mon, 30 Nov 2026 09:00:00 +0000</pubDate></item></channel></rss>"
        ).format(page)

    articles, _ = collect_feed("Busy", "https://example.com/feed/", NOW, endless)
    assert len(fetched) == MAX_PAGES
    assert len(articles) == MAX_PAGES


def test_collect_feed_keeps_page_1_when_page_2_fails():
    def fetch(url):
        if "paged=2" in url:
            raise TimeoutError("timed out")
        return saved_feeds(url)

    articles, error = collect_feed("Fratello", "https://www.fratellowatches.com/feed/", NOW, fetch)
    assert len(articles) == 10
    assert error == "Fratello page 2: timed out"
