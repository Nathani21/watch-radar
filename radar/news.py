"""Collect recent articles from watch news sites' RSS feeds.

Parsing, filtering and merging are pure functions. Only fetch_url touches the network.
"""

import http.client
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import timedelta, timezone
from email.utils import parsedate_to_datetime

WINDOW_DAYS = 7  # a weekly email looks back one week
# Feeds list only their latest posts (often 10), which on a busy site is 3 or 4 days.
# WordPress serves older posts at ?paged=2, ?paged=3, ...; read at most this many pages.
MAX_PAGES = 3
USER_AGENT = "watch-radar/0.1 (weekly watch release digest)"


def clean(text):
    """Collapse whitespace; missing text becomes ''."""
    return " ".join((text or "").split())


def parse_date(text):
    """Turn an RSS pubDate into a timezone-aware datetime, or None if missing or invalid."""
    if not text:
        return None
    try:
        date = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        return None
    if date.tzinfo is None:  # "-0000" means UTC but parses without a timezone
        date = date.replace(tzinfo=timezone.utc)
    return date


def parse_feed(xml_text, source):
    """Parse RSS text into a list of article dicts, each labelled with the site's name.

    Items without a title or link are skipped. Raises ValueError if the text is not an RSS
    feed (for example an HTML "you have been blocked" page), even if it is valid XML.
    """
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as error:
        raise ValueError(f"feed is not valid XML ({error})") from error
    # A tidy HTML page (for example "<html><body>Blocked</body></html>") is valid XML too.
    # Without this check it would look like a feed with no articles.
    if root.tag != "rss" or root.find("channel") is None:
        raise ValueError(f"not an RSS feed (got <{root.tag}>)")
    items = []
    for item in root.iter("item"):
        title, link = clean(item.findtext("title")), clean(item.findtext("link"))
        if not title or not link:
            continue
        tags = [clean(tag.text) for tag in item.findall("category") if clean(tag.text)]
        items.append(
            {
                "title": title,
                "link": link,
                "source": source,
                "published": parse_date(item.findtext("pubDate")),
                "tags": tags,
            }
        )
    return items


def page_url(url, page):
    """The feed address for a page: page 1 is the address as given, later pages add ?paged=N."""
    if page == 1:
        return url
    parts = urllib.parse.urlsplit(url)
    query = [
        (key, value)
        for key, value in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
        if key != "paged"
    ]
    query.append(("paged", str(page)))
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(query)))


def reaches_back(articles, now, days=WINDOW_DAYS):
    """True if even the oldest dated article is inside the window, so older ones may be too."""
    dates = [item["published"] for item in articles if item["published"] is not None]
    return bool(dates) and min(dates) >= now - timedelta(days=days)


def is_recent(item, now, days=WINDOW_DAYS):
    """Return True if the item has a publish time no older than `days` before `now`."""
    published = item["published"]
    return published is not None and published >= now - timedelta(days=days)


def title_key(title):
    """Normalise a headline so the same story with different punctuation or case compares equal."""
    return re.sub(r"\W+", " ", title.casefold()).strip()


def merge_duplicates(items):
    """Keep the first of any items with the same headline (feeds sometimes repeat a post)."""
    merged = {}
    for item in items:
        merged.setdefault(title_key(item["title"]), item)
    return list(merged.values())


def newest_first(items):
    """Return the items sorted by publish time, newest first."""
    return sorted(items, key=lambda item: item["published"], reverse=True)


def fetch_url(url, timeout=20):
    """Download a URL and return its text. The only function in this module that uses the network."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", errors="replace")


def collect_news(config, now, fetch=fetch_url):
    """Fetch, filter and merge the last week's articles from every feed in the config.

    Returns (items, errors). A feed that fails is reported in errors and skipped, so one bad
    site never stops the digest. `fetch` is swappable so tests stay offline.
    """
    items, errors = [], []
    for feed in config["feeds"]:
        found, problem = collect_feed(feed["name"].strip(), feed["url"].strip(), now, fetch)
        items.extend(found)
        if problem:
            errors.append(problem)
    return newest_first(merge_duplicates(items)), errors


def collect_feed(name, url, now, fetch):
    """The last week's articles from one site, reading older pages while they're needed.

    Returns (articles, error or None). The next page is read only if every dated article so
    far is inside the window. A page with nothing new (a feed that ignores ?paged=) stops it.
    If a later page fails, the earlier pages' articles are kept and the error names the page.
    """
    articles, seen = [], set()
    for page in range(1, MAX_PAGES + 1):
        try:
            found = parse_feed(fetch(page_url(url, page)), name)
        # http.client errors such as IncompleteRead are not OSErrors, so catch them too
        except (OSError, ValueError, http.client.HTTPException) as error:
            label = name if page == 1 else f"{name} page {page}"
            return articles, f"{label}: {error}"
        new = [item for item in found if item["link"] not in seen]
        seen.update(item["link"] for item in new)
        articles.extend(item for item in new if is_recent(item, now))
        if not new or not reaches_back(new, now):
            break
    return articles, None
