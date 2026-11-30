![Tests](https://github.com/Nathani21/watch-radar/actions/workflows/tests.yml/badge.svg)

# watch-radar

A weekly email of the newest watch releases, ranked by AI, with a line on why each one matters.

**Status:** work in progress. This first version is the news, AI ranking and email code from [fintech-radar](https://github.com/Nathani21/fintech-radar) (v1.2), with its jobs feature removed. It still searches fintech news; the next pull requests switch it to watches.

## Run locally

```
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m radar
```

This writes `preview.html` and sends nothing. Tests: `python -m pytest`.

## License

MIT
