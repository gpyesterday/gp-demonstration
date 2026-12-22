# NewsBrief

A Python CLI that collects RSS/Atom news, asks an OpenAI-compatible API to
summarize and analyze it, then exports a Markdown briefing.

## Requirements

- Python 3.10+
- An OpenAI-compatible API key and model
- One or more RSS/Atom feed URLs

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
newsbrief fetch --feed "https://example.com/news/rss.xml" --feed "https://example.org/feed/"
newsbrief clean --category Technology --date 2026-12-22
newsbrief summarize --topic "AI policy"
newsbrief analyze --topic "AI policy"
newsbrief report --topic "AI policy" --analysis news-analysis.txt
newsbrief export --format csv --output reports/articles.csv
```

The commands share JSON article files: `fetch` writes `news-articles.json` and
`clean` writes `news-articles-clean.json` by default. `summarize` and `analyze`
write separate AI-generated text files; `report` combines an article file with
an analysis file into a Markdown report. `export --format` supports `json`,
`csv`, and `markdown`. `--category` and `--date YYYY-MM-DD` filter articles;
`--limit` caps the number processed. Input/output paths and AI settings can be
overridden on each command.

For a single-step fetch, analysis, and report workflow, use `newsbrief run`
with `--topic`, one or more `--feed` options, and optional `--output`.
Run `newsbrief <command> --help` for command-specific options.

## Test

```sh
python -m unittest discover -s tests
```
