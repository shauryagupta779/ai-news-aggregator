"""Rank recent digests for the configured reader profile."""

import argparse
import logging
from typing import Any

from app.agent.curator_agent import CuratorAgent
from app.database.repository import Repository
from app.profiles import USER_PROFILE

logger = logging.getLogger(__name__)


def curate_digests(hours: int = 24) -> dict[str, Any]:
    repo = Repository()
    try:
        repo.check_connection()
        digests = repo.get_recent_digests(hours=hours)
        if not digests:
            logger.info("No digests were created in the last %d hours", hours)
            return {"total": 0, "ranked": 0, "articles": []}

        curator = CuratorAgent(USER_PROFILE)
        ranked_articles = curator.rank_digests(digests)
        by_id = {digest["id"]: digest for digest in digests}
        result_articles = []
        for ranked in ranked_articles:
            digest = by_id[ranked.digest_id]
            result_articles.append(
                {
                    "digest_id": ranked.digest_id,
                    "article_type": digest["article_type"],
                    "title": digest["title"],
                    "summary": digest["summary"],
                    "url": digest["url"],
                    "rank": ranked.rank,
                    "relevance_score": ranked.relevance_score,
                    "reasoning": ranked.reasoning,
                }
            )

        logger.info("Ranked %d digests from the last %d hours", len(result_articles), hours)
        for article in result_articles[:10]:
            logger.info(
                "Rank %d | %.1f/10 | %s | %s | %s",
                article["rank"],
                article["relevance_score"],
                article["article_type"],
                article["title"],
                article["reasoning"],
            )
        return {"total": len(digests), "ranked": len(result_articles), "articles": result_articles}
    finally:
        repo.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rank recent digests using the user profile")
    parser.add_argument("--hours", type=int, default=24, help="Include digests created in this window")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    result = curate_digests(hours=args.hours)
    print(f"Digests found: {result['total']}; ranked: {result['ranked']}")
