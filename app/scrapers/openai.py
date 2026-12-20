"""Read recent articles from OpenAI's news RSS feed."""

from datetime import datetime, timedelta, timezone
from typing import Optional

import feedparser
from pydantic import BaseModel


class OpenAIArticle(BaseModel):
    title: str
    description: str
    url: str
    guid: str
    published_at: datetime
    category: Optional[str] = None


class OpenAIScraper:
    def __init__(self) -> None:
        # OpenAI links this feed from its news page.
        self.rss_url = "https://openai.com/news/rss.xml"

    def get_articles(self, hours: int = 24) -> list[OpenAIArticle]:
        feed = feedparser.parse(self.rss_url)
        cutoff_time = datetime.now(timezone.utc) - timedelta(hours=hours)
        articles = []
        for entry in feed.entries:
            published_parsed = entry.get("published_parsed")
            if not published_parsed:
                continue
            published_time = datetime(*published_parsed[:6], tzinfo=timezone.utc)
            if published_time < cutoff_time:
                continue
            tags = entry.get("tags", [])
            articles.append(
                OpenAIArticle(
                    title=entry.get("title", ""),
                    description=entry.get("description", entry.get("summary", "")),
                    url=entry.get("link", ""),
                    guid=entry.get("id", entry.get("link", "")),
                    published_at=published_time,
                    category=tags[0].get("term") if tags else None,
                )
            )
        return articles
