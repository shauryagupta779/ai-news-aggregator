# Testing the AI News Aggregator

Run these steps from the `ai-news-aggregator` project directory. The commands use `uv run`, so activating `.venv` first is optional.

## 1. Check the local setup

```bash
uv sync
docker compose -f docker/docker-compose.yml up -d --wait
uv run python -m app.database.create_tables
```

`uv sync` installs the locked dependencies. Compose starts the local PostgreSQL container, and the table command creates any missing tables. It is safe to rerun after model changes that only add tables; it does not migrate existing columns.

Check the database container:

```bash
docker compose -f docker/docker-compose.yml ps
```

Expected: the `ai-news-aggregator-db` service is running and healthy.

## 2. Check credentials and source configuration

Copy `.env.example` to `.env` if you have not already. Keep the real `.env` out of Git. Set `GEMINI_API_KEY` to use digest, curator, and email generation. Gmail values are only needed for the send step below. `APP_PASSWORD` may be entered with or without Google's display spaces; the sender removes spaces.

Add YouTube **channel IDs** to `YOUTUBE_CHANNELS` in `app/config.py`. These are channel IDs, not video IDs. A scraper run with no recent feed items can correctly return zero.

## 3. Run the collection and processing pipeline

Start with a small window and a small Gemini batch:

```bash
uv run python main.py --hours 24 --digest-limit 2
```

This fetches recent YouTube, OpenAI, and Anthropic items; saves new records; attempts missing YouTube transcripts and Anthropic Markdown conversions; creates up to two new digests; and ranks recent digests. Expected output reports fetched counts, inserted row counts, processing counts, and the curation count. A zero count is valid when no new items exist in the selected time window.

To backfill digests for stored articles that do not have one, increase the limit gradually. `--all-digests` can make many Gemini requests and may use substantial quota:

```bash
uv run python main.py --hours 24 --digest-limit 10
```

The `--hours` option controls source-feed and curation windows. Transcript/Markdown processing retries stored rows that are still unprocessed.

## 4. Inspect saved records

Open PostgreSQL:

```bash
docker compose -f docker/docker-compose.yml exec postgres psql -U postgres -d ai_news_aggregator
```

Then run:

```sql
\dt
SELECT COUNT(*) FROM youtube_videos;
SELECT video_id, title, transcript IS NOT NULL AS transcript_attempted
FROM youtube_videos ORDER BY published_at DESC LIMIT 10;
SELECT COUNT(*) FROM youtube_videos WHERE url LIKE '%/shorts/%';
SELECT COUNT(*) FROM openai_articles;
SELECT COUNT(*) AS anthropic_rows,
       COUNT(markdown) AS rows_with_markdown
FROM anthropic_articles;
SELECT article_type, COUNT(*) FROM digests GROUP BY article_type;
```

The Shorts count should be zero. A transcript can be unavailable; those rows use the `__UNAVAILABLE__` marker after a failed attempt. Anthropic rows whose Markdown conversion failed remain NULL and are retried on later processing runs. Exit with `\q`.

## 5. Preview the email without sending it

First ensure there are recent digests. Then run the email stage by itself:

```bash
uv run python -m app.services.process_email --hours 24 --top-n 10
```

This calls Gemini for a short introduction and prints the generated email. It does not contact Gmail SMTP. If there are no recent ranked digests, try a larger lookback such as `--hours 72`, or run the pipeline to create digests first.

You can also run the whole pipeline and print the email draft at the end:

```bash
uv run python main.py --hours 24 --digest-limit 2 --email-draft
```

## 6. Send a test email to yourself

In `.env`, set `MY_EMAIL` to your Gmail address and `APP_PASSWORD` to the 16-character Google App Password. Create the App Password in your Google Account after enabling 2-Step Verification. This is not your normal Google password. The email is sent from and to `MY_EMAIL` through Gmail SMTP SSL on port 465.

Send a message using already-created recent digests:

```bash
uv run python -m app.services.process_email --hours 24 --top-n 10 --send
```

Or run collection and send at the end (this can make Gemini calls for new digests, ranking, and the email introduction):

```bash
uv run python main.py --hours 24 --digest-limit 2 --send-email
```

The pipeline refuses to send an email with no ranked articles. Check your inbox and spam folder. Never paste or commit your App Password.

## 7. Troubleshooting

- **No items fetched:** increase `--hours`, verify `YOUTUBE_CHANNELS`, and remember that RSS feeds only expose their recent entries.
- **No digests or ranked articles:** confirm `GEMINI_API_KEY`, inspect source rows, and create digests with `--digest-limit` or `app.services.process_digest --limit N`.
- **Gemini authentication/quota errors:** check the key and model in `.env` and review the error; each digest, curator call, and email introduction can consume API quota.
- **Database connection refused:** confirm the Compose service is healthy and the `POSTGRES_*` values in `.env` match `docker/docker-compose.yml`.
- **Gmail authentication failed:** verify 2-Step Verification and the App Password, use the Gmail address as `MY_EMAIL`, and remove any accidental leading/trailing characters. Spaces in the displayed App Password are accepted.
- **Transcript missing:** some videos do not expose captions or may block transcript access. The pipeline records an unavailable marker rather than treating it as a successful transcript.

To stop the local database container after testing:

```bash
docker compose -f docker/docker-compose.yml down
```

The database files are kept in the Compose volume, so stopping the container does not remove the data. `docker compose down -v` removes that volume and deletes the local database data.
