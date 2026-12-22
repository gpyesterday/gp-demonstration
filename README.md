# NewsBrief

A Python CLI that collects RSS/Atom news, asks an OpenAI-compatible API to
summarize and analyze it, then exports a Markdown briefing.

## Requirements

- Python 3.10+
- An OpenAI-compatible API key and model
- The default Yonhap News and Sports RSS feeds, or custom RSS/Atom feed URLs

## Install

```sh
python -m pip install -e .
```

Set the API configuration in your shell. `OPENAI_BASE_URL` is optional and
defaults to the OpenAI API URL.

```sh
export OPENAI_API_KEY="your-api-key"
export OPENAI_MODEL="your-model"
# Optional, for a different OpenAI-compatible service:
export OPENAI_BASE_URL="https://api.example.com/v1"
```

## CLI workflow

```sh
newsbrief fetch
# Or specify custom feed URLs:
newsbrief fetch --feed "https://example.com/news/rss.xml" --feed "https://example.org/feed/"
newsbrief clean --category Technology --date 2026-12-22
newsbrief summarize --topic "AI policy"
newsbrief analyze --topic "AI policy"
newsbrief report --topic "AI policy" --analysis news-analysis.txt
newsbrief export --format csv --output reports/articles.csv
```

The commands share JSON article files: `fetch` writes `news-articles.json` and
`clean` writes `clean/news-articles-clean.json` by default. Cleaning drops
articles without a non-empty title, a parseable publication date, or an
absolute HTTP(S) article URL. It collapses whitespace in text fields, stores
dates as `YYYY-MM-DD`, and fills missing optional text with an empty string.
Duplicate URLs are skipped by default; `newsbrief clean --duplicate-policy
upsert` instead keeps the latest version of each URL. The cleaned JSON is
stored separately from the fetched input. `summarize` and `analyze` read that
cleaned file by default and write separate AI-generated text files; `report`
combines an article file with an analysis file into a Markdown report.
`export --format` supports `json`, `csv`, and `markdown`. `--category` and
`--date YYYY-MM-DD` filter articles; `--limit` caps the number processed.
Input/output paths and AI settings can be overridden on each command. By
default, `fetch` and `run` collect the Yonhap News and Sports feeds with a
15-second HTTP timeout. Each successful response is also archived under
`raw/` with its collection timestamp, source, HTTP GET method, and original
response bytes (base64 encoded). Use `--raw-dir` to change the raw archive
directory; `--timeout` controls the feed request timeout.

For a single-step fetch, analysis, and report workflow, use `newsbrief run`
with `--topic`, one or more `--feed` options, and optional `--output`.
Run `newsbrief <command> --help` for command-specific options.

## Test

```sh
python -m unittest discover -s tests
```
