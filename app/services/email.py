"""Send an email to the configured Gmail account using SMTP over SSL."""

import os
import smtplib
from email.message import EmailMessage
from html import escape

from dotenv import load_dotenv

from app.agent.email_agent import EmailDigestResponse

load_dotenv()


def digest_to_html(digest: EmailDigestResponse) -> str:
    """Render an EmailDigestResponse using escaped text and safe links."""
    greeting = escape(digest.greeting)
    introduction = escape(digest.introduction)
    article_html = []
    for article in digest.articles:
        url = escape(article.url, quote=True)
        article_html.append(
            "<section style='margin:24px 0'>"
            f"<h2>{article.rank}. {escape(article.title)}</h2>"
            f"<p>{escape(article.summary).replace(chr(10), '<br>')}</p>"
            f"<p><a href='{url}'>Read more</a></p>"
            "</section>"
        )
    return (
        "<!doctype html><html><body style='font-family:Arial,sans-serif;line-height:1.6'>"
        f"<p>{greeting}</p><p>{introduction}</p>{''.join(article_html)}"
        "</body></html>"
    )


def send_email_to_self(subject: str, body_text: str, body_html: str | None = None) -> None:
    """Send to MY_EMAIL using its Gmail app password from the local environment."""
    email_address = os.getenv("MY_EMAIL", "").strip()
    app_password = os.getenv("APP_PASSWORD", "").replace(" ", "").strip()
    if not email_address or not app_password:
        raise RuntimeError("Set MY_EMAIL and APP_PASSWORD in your local .env file before sending.")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = email_address
    message["To"] = email_address
    message.set_content(body_text)
    if body_html:
        message.add_alternative(body_html, subtype="html")

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
        smtp.login(email_address, app_password)
        smtp.send_message(message)
