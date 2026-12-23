"""Generate a daily email draft from the curator's ranked output.

Use ``--send`` to deliver it through Gmail SMTP after reviewing the draft flow.
"""

import argparse
import html
import logging
import os
import smtplib
from email.message import EmailMessage
from typing import Any

import markdown
from dotenv import load_dotenv

from app.agent.email_agent import EmailAgent, EmailDigestResponse
from app.profiles import USER_PROFILE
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
    """Send the generated digest through Gmail SMTP using local .env settings."""
    sender = os.getenv("EMAIL_ADDRESS", "").strip()
    app_password = os.getenv("EMAIL_APP_PASSWORD", "").strip()
    recipients = [address.strip() for address in os.getenv("EMAIL_TO", "").split(",") if address.strip()]
    if not sender or not app_password or not recipients:
        raise RuntimeError(
            "To send email, set EMAIL_ADDRESS, EMAIL_APP_PASSWORD, and EMAIL_TO in your local .env file."
        )

    text_body = digest.to_markdown()
    html_body = markdown.markdown(text_body, extensions=["extra", "nl2br"])
    safe_html = f"<!doctype html><html><body>{html_body}</body></html>"

    message = EmailMessage()
    message["Subject"] = digest.subject
    message["From"] = sender
    message["To"] = ", ".join(recipients)
    message.set_content(text_body)
    message.add_alternative(safe_html, subtype="html")

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(sender, app_password)
        smtp.send_message(message)


def process_email(
    hours: int = 24,
    top_n: int = 10,
    send: bool = False,
    curated_result: dict[str, Any] | None = None,
) -> EmailDigestResponse:
    digest = generate_email_digest(hours=hours, top_n=top_n, curated_result=curated_result)
    if send:
        send_email_digest(digest)
        logger.info("Daily digest email sent to %s", os.getenv("EMAIL_TO"))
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
