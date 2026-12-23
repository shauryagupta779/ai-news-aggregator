"""Generate a daily email draft from the curator's ranked output.

Use ``--send`` to deliver it through Gmail SMTP after reviewing the draft flow.
"""

import argparse
import logging
from typing import Any

from dotenv import load_dotenv

from app.agent.email_agent import EmailAgent, EmailDigestResponse
from app.profiles import USER_PROFILE
from app.services.email import digest_to_html, send_email_to_self
from app.services.process_curator import curate_digests

load_dotenv()
logger = logging.getLogger(__name__)


def generate_email_digest(
    hours: int = 24,
    top_n: int = 10,
    curated_result: dict[str, Any] | None = None,
) -> EmailDigestResponse:
    """Build an email draft from curator output, curating first if needed."""
    curation = curated_result if curated_result is not None else curate_digests(hours=hours)
    ranked_articles = curation.get("articles", [])
    email_agent = EmailAgent(USER_PROFILE)
    return email_agent.create_email_digest(
        ranked_articles=ranked_articles,
        total_ranked=curation.get("ranked", len(ranked_articles)),
        top_n=top_n,
    )


def send_email_digest(digest: EmailDigestResponse) -> None:
    """Send the generated email to the user's own Gmail address."""
    send_email_to_self(
        subject=digest.subject,
        body_text=digest.to_markdown(),
        body_html=digest_to_html(digest),
    )


def process_email(
    hours: int = 24,
    top_n: int = 10,
    send: bool = False,
    curated_result: dict[str, Any] | None = None,
) -> EmailDigestResponse:
    digest = generate_email_digest(hours=hours, top_n=top_n, curated_result=curated_result)
    if send:
        if not digest.articles:
            raise ValueError(
                f"No ranked digest articles were created in the last {hours} hours; refusing to send an empty email."
            )
        send_email_digest(digest)
        logger.info("Daily digest email sent to your configured address")
    return digest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate a personalized AI news email")
    parser.add_argument("--hours", type=int, default=24, help="Curate digests created in this window")
    parser.add_argument("--top-n", type=int, default=10, help="Include this many ranked articles")
    parser.add_argument("--send", action="store_true", help="Send the email using Gmail SMTP")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    email_digest = process_email(hours=args.hours, top_n=args.top_n, send=args.send)
    print(f"Subject: {email_digest.subject}")
    print(f"Articles: {len(email_digest.articles)} of {email_digest.total_ranked} ranked")
    if not args.send:
        print("\n" + email_digest.to_markdown())
