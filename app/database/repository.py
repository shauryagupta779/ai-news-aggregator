"""Database operations used by the scraping pipeline."""

from collections.abc import Iterable
from typing import Any

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app.database.connection import get_session
from app.database.models import AnthropicArticle, OpenAIArticle, YouTubeVideo


class Repository:
    def __init__(self, session: Session | None = None) -> None:
        self.session = session or get_session()
        self._owns_session = session is None

    def close(self) -> None:
        if self._owns_session:
            self.session.close()

    def check_connection(self) -> None:
        """Raise an error immediately if the database is not reachable."""
        self.session.execute(text("SELECT 1"))

    def _insert_missing(self, model: type, rows: Iterable[dict[str, Any]], key: str) -> int:
        """Insert rows whose primary key is not already stored; return insert count."""
        try:
            inserted = 0
            seen_keys = set()
            for row in rows:
                item_key = row[key]
                if item_key in seen_keys:
                    continue
                seen_keys.add(item_key)
                exists = self.session.scalar(select(model).where(getattr(model, key) == item_key))
                if exists is None:
                    self.session.add(model(**row))
                    inserted += 1
            self.session.commit()
            return inserted
        except Exception:
            self.session.rollback()
            raise

    def bulk_create_youtube_videos(self, videos: Iterable[dict[str, Any]]) -> int:
        return self._insert_missing(YouTubeVideo, videos, "video_id")

    def bulk_create_openai_articles(self, articles: Iterable[dict[str, Any]]) -> int:
        return self._insert_missing(OpenAIArticle, articles, "guid")

    def bulk_create_anthropic_articles(self, articles: Iterable[dict[str, Any]]) -> int:
        return self._insert_missing(AnthropicArticle, articles, "guid")

    def delete_youtube_shorts(self) -> int:
        """Remove any saved rows whose stored URL uses a Shorts path."""
        try:
            result = self.session.execute(
                delete(YouTubeVideo).where(YouTubeVideo.url.ilike("%/shorts/%"))
            )
            self.session.commit()
            return result.rowcount or 0
        except Exception:
            self.session.rollback()
            raise

    def get_youtube_videos_without_transcript(self, limit: int | None = None) -> list[YouTubeVideo]:
        query = select(YouTubeVideo).where(YouTubeVideo.transcript.is_(None))
        if limit is not None:
            query = query.limit(limit)
        return list(self.session.scalars(query))

    def update_youtube_video_transcript(self, video_id: str, transcript: str) -> bool:
        video = self.session.get(YouTubeVideo, video_id)
        if video is None:
            return False
        try:
            video.transcript = transcript
            self.session.commit()
            return True
        except Exception:
            self.session.rollback()
            raise

    def get_anthropic_articles_without_markdown(self, limit: int | None = None) -> list[AnthropicArticle]:
        query = select(AnthropicArticle).where(AnthropicArticle.markdown.is_(None))
        if limit is not None:
            query = query.limit(limit)
        return list(self.session.scalars(query))

    def update_anthropic_article_markdown(self, guid: str, markdown: str) -> bool:
        article = self.session.get(AnthropicArticle, guid)
        if article is None:
            return False
        try:
            article.markdown = markdown
            self.session.commit()
            return True
        except Exception:
            self.session.rollback()
            raise
