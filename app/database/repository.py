"""Database operations used by the scraping pipeline."""

from collections.abc import Iterable
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app.database.connection import get_session
from app.database.models import AnthropicArticle, Digest, OpenAIArticle, YouTubeVideo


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

    def get_articles_without_digest(self, limit: int | None = None) -> list[dict[str, Any]]:
        """Return source articles that do not already have a generated digest."""
        existing = {
            (digest.article_type, digest.article_id)
            for digest in self.session.scalars(select(Digest))
        }
        articles: list[dict[str, Any]] = []

        for video in self.session.scalars(
            select(YouTubeVideo).where(
                YouTubeVideo.transcript.is_not(None),
                YouTubeVideo.transcript != "__UNAVAILABLE__",
            )
        ):
            if ("youtube", video.video_id) not in existing and video.transcript.strip():
                articles.append(
                    {
                        "type": "youtube",
                        "id": video.video_id,
                        "title": video.title,
                        "url": video.url,
                        "content": video.transcript,
                        "published_at": video.published_at,
                    }
                )

        for article in self.session.scalars(select(OpenAIArticle)):
            if ("openai", article.guid) not in existing and (article.description or "").strip():
                articles.append(
                    {
                        "type": "openai",
                        "id": article.guid,
                        "title": article.title,
                        "url": article.url,
                        "content": article.description,
                        "published_at": article.published_at,
                    }
                )

        for article in self.session.scalars(select(AnthropicArticle)):
            content = article.markdown or article.description or ""
            if ("anthropic", article.guid) not in existing and content.strip():
                articles.append(
                    {
                        "type": "anthropic",
                        "id": article.guid,
                        "title": article.title,
                        "url": article.url,
                        "content": content,
                        "published_at": article.published_at,
                    }
                )

        articles.sort(
            key=lambda article: article["published_at"] or datetime.min.replace(tzinfo=timezone.utc),
            reverse=True,
        )
        return articles if limit is None else articles[:limit]

    def create_digest(
        self,
        article_type: str,
        article_id: str,
        url: str,
        title: str,
        summary: str,
        published_at: datetime | None = None,
    ) -> Digest | None:
        """Save one generated digest, linked by source type and source ID."""
        digest_id = f"{article_type}:{article_id}"
        try:
            if self.session.get(Digest, digest_id) is not None:
                return None
            digest = Digest(
                id=digest_id,
                article_type=article_type,
                article_id=article_id,
                url=url,
                title=title,
                summary=summary,
                published_at=published_at,
            )
            self.session.add(digest)
            self.session.commit()
            return digest
        except Exception:
            self.session.rollback()
            raise

    def get_recent_digests(self, hours: int = 24) -> list[dict[str, Any]]:
        """Get digests generated in the last ``hours`` for ranking."""
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        digests = self.session.scalars(
            select(Digest)
            .where(Digest.created_at >= cutoff)
            .order_by(Digest.created_at.desc())
        )
        return [
            {
                "id": digest.id,
                "article_type": digest.article_type,
                "article_id": digest.article_id,
                "url": digest.url,
                "title": digest.title,
                "summary": digest.summary,
                "published_at": digest.published_at,
                "created_at": digest.created_at,
            }
            for digest in digests
        ]
