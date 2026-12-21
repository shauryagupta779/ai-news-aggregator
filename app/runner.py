"""Collect recent items from all configured sources and save them."""

import logging
from typing import Any

from app.config import YOUTUBE_CHANNELS
from app.database.repository import Repository
from app.scrapers.anthropic import AnthropicScraper
from app.scrapers.openai import OpenAIScraper
from app.scrapers.youtube import YouTubeScraper

logger = logging.getLogger(__name__)


def run_scrapers(hours: int = 24) -> dict[str, Any]:
    """Fetch source items published in the previous ``hours`` and persist them."""
    repo = Repository()

    results: dict[str, Any] = {"youtube": [], "openai": [], "anthropic": [], "saved": {}}
    try:
        repo.check_connection()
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

    logger.info("Scraping complete; inserted counts: %s", results["saved"])
    return results
