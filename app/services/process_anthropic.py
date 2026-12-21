"""Convert saved Anthropic articles to Markdown and store the result."""

from app.database.repository import Repository
from app.scrapers.anthropic import AnthropicScraper


def process_anthropic_markdown(limit: int | None = None) -> dict[str, int]:
    scraper = AnthropicScraper()
    repo = Repository()
    processed = 0
    failed = 0
    try:
        articles = repo.get_anthropic_articles_without_markdown(limit=limit)
        for article in articles:
            try:
                markdown = scraper.url_to_markdown(article.url)
                if markdown and markdown.strip():
                    repo.update_anthropic_article_markdown(article.guid, markdown)
                    processed += 1
                else:
                    failed += 1
                    print(f"Could not convert Anthropic article to Markdown: {article.url}")
            except Exception as error:
                failed += 1
                print(f"Could not process Anthropic article {article.guid}: {error}")
        return {"total": len(articles), "processed": processed, "failed": failed}
    finally:
        repo.close()
