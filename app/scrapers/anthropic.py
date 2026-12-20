"""Read recent Anthropic news and research articles."""

from datetime import datetime, timedelta, timezone
from typing import Optional

import feedparser
from docling.document_converter import DocumentConverter
from pydantic import BaseModel


class AnthropicArticle(BaseModel):
    title: str
    description: str
    url: str
    guid: str
    published_at: datetime
    category: Optional[str] = None


class AnthropicScraper:
    def __init__(self) -> None:
        self.rss_urls = [
            "https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_anthropic_news.xml",
            "https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_anthropic_research.xml",
            "https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_anthropic_engineering.xml",
        ]
        self.converter = DocumentConverter()

    def get_articles(self, hours: int = 24) -> list[AnthropicArticle]:
        cutoff_time = datetime.now(timezone.utc) - timedelta(hours=hours)
        articles = []
        seen_guids = set()
        for rss_url in self.rss_urls:
            feed = feedparser.parse(rss_url)
            for entry in feed.entries:
                published_parsed = entry.get("published_parsed")
                if not published_parsed:
                    continue
                published_time = datetime(*published_parsed[:6], tzinfo=timezone.utc)
                guid = entry.get("id", entry.get("link", ""))
                if published_time < cutoff_time or not guid or guid in seen_guids:
                    continue
                seen_guids.add(guid)
                tags = entry.get("tags", [])
                articles.append(
                    AnthropicArticle(
                        title=entry.get("title", ""),
                        description=entry.get("description", entry.get("summary", "")),
                        url=entry.get("link", ""),
                        guid=guid,
                        published_at=published_time,
                        category=tags[0].get("term") if tags else None,
                    )
                )
        return articles

    def url_to_markdown(self, url: str) -> Optional[str]:
        try:
            result = self.converter.convert(url)
            return result.document.export_to_markdown()
        except Exception:
            return None
