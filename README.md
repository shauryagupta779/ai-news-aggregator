# AI News Aggregator

A step-by-step learning project for collecting AI news and YouTube transcripts.

## Project layout

- `app/scrapers/` contains source-specific scrapers.
- `app/agent/`, `app/database/`, `app/profiles/`, and `app/services/` are setup folders for later steps.
- `docker/` is reserved for local infrastructure configuration.
- `src/ai_news_aggregator/` contains the package entry point used by the project configuration.

## Learning log

1. Set up the project with `uv`, a `src` package, and a virtual environment. Added SQLAlchemy, PostgreSQL, HTTP/feed parsing, OpenAI, and `ipykernel` dependencies.
2. Created the `app/` and `docker/` folder structure.
3. Added `youtube-transcript-api`, `docling`, `markdown`, `markdownify`, and `pydantic`.
4. Added Pydantic transcript/article models and scrapers for YouTube, OpenAI's RSS feed, and Anthropic RSS feeds. The YouTube scraper accepts video IDs and common YouTube URL formats.

## Run the environment

```bash
uv sync
```

The OpenAI scraper reads the RSS feed linked from [OpenAI News](https://openai.com/news/). The Anthropic scraper uses three RSS feeds from the reference project. YouTube transcripts may be unavailable for some videos; in that case the scraper returns `None`.
