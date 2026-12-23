"""Collect recent items from all configured sources and save them."""

import logging
from typing import Any

from app.config import YOUTUBE_CHANNELS
from app.database.repository import Repository
from app.scrapers.anthropic import AnthropicScraper
from app.scrapers.openai import OpenAIScraper
from app.scrapers.youtube import YouTubeScraper
from app.services.process_anthropic import process_anthropic_markdown
from app.services.process_curator import curate_digests
from app.services.process_digest import process_digests
from app.services.process_youtube import process_youtube_transcripts
from app.services.process_email import process_email

logger = logging.getLogger(__name__)


def run_scrapers(
    hours: int = 24,
    digest_limit: int | None = None,
    email_mode: str | None = None,
) -> dict[str, Any]:
    """Fetch source items published in the previous ``hours`` and persist them."""
    repo = Repository()

    results: dict[str, Any] = {
        "youtube": [],
        "openai": [],
        "anthropic": [],
        "saved": {},
        "processing": {},
    }
    try:
        repo.check_connection()
        results["shorts_removed"] = repo.delete_youtube_shorts()
        youtube_scraper = YouTubeScraper()
        openai_scraper = OpenAIScraper()
        anthropic_scraper = AnthropicScraper()

        youtube_rows = []
        for channel_id in YOUTUBE_CHANNELS:
            videos = youtube_scraper.get_latest_videos(channel_id, hours=hours)
            results["youtube"].extend(videos)
            youtube_rows.extend(
                {
                    "video_id": video.video_id,
                    "title": video.title,
                    "url": video.url,
                    "channel_id": channel_id,
                    "published_at": video.published_at,
                    "description": video.description,
                    "transcript": video.transcript,
                }
                for video in videos
            )

        results["openai"] = openai_scraper.get_articles(hours=hours)
        results["anthropic"] = anthropic_scraper.get_articles(hours=hours)
        results["saved"] = {
            "youtube": repo.bulk_create_youtube_videos(youtube_rows),
            "openai": repo.bulk_create_openai_articles(
                [article.model_dump() for article in results["openai"]]
            ),
            "anthropic": repo.bulk_create_anthropic_articles(
                [article.model_dump() for article in results["anthropic"]]
            ),
        }
    finally:
        repo.close()

    # Process records after saving them so new and previously unprocessed rows
    # both receive a transcript/Markdown attempt during this run.
    results["processing"]["youtube"] = process_youtube_transcripts()
    results["processing"]["anthropic"] = process_anthropic_markdown()
    results["processing"]["digests"] = process_digests(limit=digest_limit)
    results["processing"]["curation"] = curate_digests(hours=hours)
    if email_mode is not None:
        if email_mode not in {"draft", "send"}:
            raise ValueError("email_mode must be 'draft', 'send', or None")
        results["processing"]["email"] = process_email(
            hours=hours,
            top_n=10,
            send=email_mode == "send",
            curated_result=results["processing"]["curation"],
        )
    logger.info("Scraping complete; inserted counts: %s", results["saved"])
    logger.info("Content processing complete: %s", results["processing"])
    return results
