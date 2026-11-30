![Tests](https://github.com/Nathani21/watch-radar/actions/workflows/tests.yml/badge.svg)

# watch-radar

A weekly email of the newest watch releases, ranked by AI, with a line on why each one matters.

**Status:** work in progress. Started from the news, AI ranking and email code of [fintech-radar](https://github.com/Nathani21/fintech-radar) (v1.2), with its jobs feature removed.

It reads the RSS feeds of four watch news sites (Fratello, Monochrome, aBlogtoWatch, Worn & Wound) and keeps the last 7 days of articles. The sites are listed in `config.toml`. WatchTime blocks scripts and Time+Tide's feed didn't answer, so they're left out.

## Run locally

```
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m radar
```

This writes `preview.html` and sends nothing. Tests: `python -m pytest`.

## License

MIT
