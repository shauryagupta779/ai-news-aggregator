# AI News Aggregator

A step-by-step learning project for collecting AI news and YouTube transcripts.

## Project layout

- `app/scrapers/` contains source-specific scrapers.
- `app/agent/` contains the digest, curator, and email agents; `app/services/` runs their pipeline stages.
- `app/database/` contains the SQLAlchemy models, connection, repository, and table setup command.
- `app/profiles/` stores the editable reader profile; `docker/` contains the local PostgreSQL setup.
- `src/ai_news_aggregator/` contains the package entry point used by the project configuration.

## Learning log

1. Set up the project with `uv`, a `src` package, and a virtual environment. Added SQLAlchemy, PostgreSQL, HTTP/feed parsing, OpenAI, and `ipykernel` dependencies.
2. Created the `app/` and `docker/` folder structure.
3. Added `youtube-transcript-api`, `docling`, `markdown`, `markdownify`, and `pydantic`.
4. Added Pydantic transcript/article models and scrapers for YouTube, OpenAI's RSS feed, and Anthropic RSS feeds. The YouTube scraper accepts video IDs and common YouTube URL formats.
5. Added `app/config.py` for monitored YouTube channel IDs, SQLAlchemy models and repository methods, a Postgres Compose service, and a table initialization command.
6. Added `app/runner.py` and `main.py` to fetch recent items from each scraper and save new rows to Postgres. Re-running the pipeline skips records whose IDs are already stored.
7. The runner processes missing YouTube transcripts and Anthropic Markdown after collection. Unavailable YouTube transcripts are stored as `__UNAVAILABLE__`; source URLs containing a `/shorts/` path are filtered and matching existing rows are deleted.
8. Verified the pipeline against local Postgres with a one-year feed window: 4 YouTube videos and transcripts saved, 675 OpenAI articles saved, and 254 of 255 Anthropic articles converted to Markdown. One Anthropic source returned HTTP 404.
9. Added a digest table and a Gemini structured-output agent. Each digest is linked to its source by `article_type` and `article_id`; the command processes up to 10 per run by default to keep the first batch small.
10. Added a Gemini curator that ranks digests created in the previous 24 hours against the editable profile in `app/profiles/user_profile.py`.
11. Added an email agent that turns the top ranked digests into a personalized message. Gmail delivery uses `smtplib` and is opt-in; the app password is read from `.env`.

## Run the environment

```bash
uv sync
```

The OpenAI scraper reads the RSS feed linked from [OpenAI News](https://openai.com/news/). The Anthropic scraper uses three RSS feeds from the reference project. YouTube transcripts may be unavailable for some videos; in that case the scraper returns `None`.

## Start the database and run the collection step

```bash
cp .env.example .env
docker compose -f docker/docker-compose.yml up -d --wait
uv run python -m app.database.create_tables
uv run python main.py --hours 24
```

Add or remove monitored channel IDs in `app/config.py`. The runner only looks at entries in each feed's recent window, so `--hours 24` can legitimately return zero when no source posted recently. On the first run, older saved videos with a NULL transcript are also processed; videos that remain unavailable are marked `__UNAVAILABLE__` and skipped in later runs.

## Gemini digest setup

Create a Gemini API key in [Google AI Studio](https://aistudio.google.com/app/apikey), then add it to the local `.env` file (do not put the real key in `.env.example` or commit it):

```env
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
```

`uv sync` installs the `google-genai` SDK. `create_all` adds the new `digests` table to an existing local database; rerun it once after this change:

```bash
uv sync
uv run python -m app.database.create_tables
uv run python main.py --hours 24 --digest-limit 10
```

To process every stored source article that does not yet have a digest, use `uv run python main.py --hours 24 --all-digests`. Or process only digests with `uv run python -m app.services.process_digest --limit 10`. Gemini structured output is parsed into a Pydantic `DigestOutput` model before it is saved.

## Curate recent digests

Edit `app/profiles/user_profile.py` to change the reader interests and preferences. Run the curator independently with:

```bash
uv run python -m app.services.process_curator --hours 24
```

The main pipeline also runs curation after digest generation. Rankings are returned and printed; they are not written to another table. The `digests` table already records each source article's generated title, summary, and source link.

To generate the email as part of the collection pipeline, use `--email-draft`. To send it, use `--send-email` after setting the Gmail values below. The pipeline only runs the email stage when one of these flags is present. The curation window follows `--hours`.

## Generate and optionally send the email

The email agent takes the curator output, includes up to the top 10 ranked articles, and asks Gemini for a short introduction. The greeting uses the profile name and current local date. Generate and inspect a draft without sending:

```bash
uv run python -m app.services.process_email --hours 24 --top-n 10
```

To send the email to yourself through Gmail SMTP:

1. Turn on 2-Step Verification for your Google account. Google only offers App Passwords when 2-Step Verification is enabled; some managed or protected accounts may not offer them. See [Google's App Password help](https://support.google.com/accounts/answer/185833).
2. Create an App Password from your Google Account's [App Passwords page](https://myaccount.google.com/apppasswords).
3. Add your Gmail address and that 16-character App Password to the local `.env` file:

   ```env
   MY_EMAIL=your_gmail_address
   APP_PASSWORD=your_16_character_app_password
   ```

4. Run the command with `--send`:

   ```bash
   uv run python -m app.services.process_email --hours 24 --top-n 10 --send
   ```

The app password is not your normal Google password. `.env` is ignored by Git. The sender uses `smtp.gmail.com` with SSL on port 465. Without `--send`, the service only prints the draft.

Google may display the 16-character App Password with spaces for readability. Either form works: the sender removes spaces before authenticating. Keep the password in `.env` only.

## Testing guide

See [READMEtest.md](READMEtest.md) for a staged checklist, database checks, email preview/send steps, expected results, and troubleshooting.

## Render deployment branch

Render configuration is maintained on the `deployment` branch in `render.yaml` and `Dockerfile`. The Blueprint creates a daily Cron Job and managed PostgreSQL database; the schedule is 6:00 PM India Standard Time. The job creates missing tables, runs the pipeline, and sends the email. Set `GEMINI_API_KEY`, `MY_EMAIL`, and `APP_PASSWORD` when Render prompts for secrets. `DATABASE_URL` is linked automatically to the managed database.

The Blueprint uses a 1 CPU / 2 GB Cron plan because the Anthropic scraper runs Docling, and the smallest listed paid PostgreSQL plan for persistent data. These plans incur Render charges. The container uses CPU-only PyTorch wheels because the job does not have a GPU; the deployment dependency set also drops unused OpenAI client and Markdown packages. To deploy, push the `deployment` branch and create a Blueprint from this repository in the Render dashboard.

## Inspect the database

Open a PostgreSQL prompt in the running container:

```bash
docker compose -f docker/docker-compose.yml exec postgres \
  psql -U postgres -d ai_news_aggregator
```

At the `psql` prompt, list tables and check stored rows:

```sql
\dt
SELECT video_id, title, url, transcript FROM youtube_videos ORDER BY published_at DESC LIMIT 10;
SELECT guid, title, markdown IS NOT NULL AS has_markdown FROM anthropic_articles ORDER BY published_at DESC LIMIT 10;
SELECT COUNT(*) FROM openai_articles;
```

Exit `psql` with `\q`. To retry a YouTube transcript later, reset its marker with `UPDATE youtube_videos SET transcript = NULL WHERE video_id = 'VIDEO_ID';`. To retry failed Anthropic conversions, their Markdown stays NULL and the next run attempts them again.
