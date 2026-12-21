"""Generate and save digests for source articles without one."""

import argparse
import logging

from app.agent.digest_agent import DigestAgent
from app.database.repository import Repository

logger = logging.getLogger(__name__)


def process_digests(limit: int | None = None) -> dict[str, int]:
    repo = Repository()
    try:
        repo.check_connection()
        articles = repo.get_articles_without_digest(limit=limit)
        if not articles:
            return {"total": 0, "processed": 0, "failed": 0}

        # Only require/configure the Gemini client when there is work to do.
        agent = DigestAgent()
        processed = 0
        failed = 0
        logger.info("Generating digests for %d source articles", len(articles))

        for article in articles:
            article_type = article["type"]
            article_id = article["id"]
            try:
                digest = agent.generate_digest(
                    title=article["title"],
                    content=article["content"],
                    article_type=article_type,
                )
                saved = repo.create_digest(
                    article_type=article_type,
                    article_id=article_id,
                    url=article["url"],
                    title=digest.title,
                    summary=digest.summary,
                    published_at=article["published_at"],
                )
                processed += int(saved is not None)
            except Exception:
                failed += 1
                logger.exception("Failed to create digest for %s article %s", article_type, article_id)

        result = {"total": len(articles), "processed": processed, "failed": failed}
        logger.info("Digest processing complete: %s", result)
        return result
    finally:
        repo.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate summaries for stored source articles")
    parser.add_argument("--limit", type=int, default=10, help="Maximum digests to generate (default: 10)")
    parser.add_argument("--all", action="store_true", help="Process every stored article without a digest")
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    result = process_digests(limit=None if arguments.all else arguments.limit)
    print(result)
