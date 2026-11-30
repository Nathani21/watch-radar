![Tests](https://github.com/Nathani21/watch-radar/actions/workflows/tests.yml/badge.svg)

# watch-radar

A weekly email of the newest watch releases, ranked by AI, with a line on why each one matters.

![A watch-radar email: five new releases, each with a line on why it matters](screenshot.png)

**Status:** work in progress. Started from the news, AI ranking and email code of [fintech-radar](https://github.com/Nathani21/fintech-radar) (v1.2), with its jobs feature removed.

It reads the RSS feeds of four watch news sites (Fratello, Monochrome, aBlogtoWatch, Worn & Wound) and keeps the last 7 days of articles. A feed lists only its latest posts (often 10, which is 3 or 4 days on a busy site), so it also reads older pages (`?paged=2`, up to 3 pages) until the week is covered. The sites are listed in `config.toml`. WatchTime blocks scripts and Time+Tide's feed didn't answer, so they're left out.

With a Gemini API key, Gemini (free tier) picks the week's best **new releases**, skipping podcasts, giveaways, buying guides and history pieces, and writes one line on why each one matters, using only facts from the headline. Without a key, or if Gemini is down, the email shows the newest articles and says so.

## Run locally

```
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m radar
```

This writes `preview.html` and sends nothing. Tests: `python -m pytest`.

For AI ranking, create a `.env` file (it's in `.gitignore`, so it never gets committed) with:

```
GEMINI_API_KEY=your-key-from-google-ai-studio
```

## Weekly email

`.github/workflows/digest.yml` runs every Monday at 11:40 UTC (12:40 in Lagos) on GitHub Actions and emails the digest through Gmail. There is no server and no database. To set it up in your own copy:

1. Create a Gmail app password (Google Account → Security → 2-Step Verification → App passwords).
2. **Settings → Secrets and variables → Actions → New repository secret**: add `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` and `GEMINI_API_KEY`.
3. **Actions** tab. In a fork, GitHub turns workflows off: click **I understand my workflows, go ahead and enable them**, then **Weekly digest** → **Enable workflow**. Without this the Monday schedule never runs, even with the secrets set.
4. **Weekly digest** → **Run workflow** to send one now.

The email goes to `GMAIL_ADDRESS` (you send it to yourself). Public repos: GitHub pauses scheduled workflows after 60 days without commits; re-enable it on the Actions tab.

## License

MIT
