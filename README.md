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

## Run

```sh
newsbrief run \
  --topic "AI policy" \
  --feed "https://example.com/news/rss.xml" \
  --feed "https://example.org/feed/" \
  --output reports/ai-policy.md
```

The report includes an AI-generated Korean briefing, an ASCII chart of article
counts by source, and links to the collected articles. Feed failures are shown
as warnings; if every feed fails, the command exits with an error.

Options are also available through `python -m newsbrief.cli run --help`.

## Test

```sh
python -m unittest discover -s tests
```
