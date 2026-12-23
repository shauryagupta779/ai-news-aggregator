"""Command-line entry point for the source collection pipeline."""

import argparse
import logging

from app.runner import run_scrapers


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch recent AI news and YouTube videos")
    parser.add_argument("--hours", type=int, default=24, help="Look back this many hours (default: 24)")
    parser.add_argument(
        "--digest-limit",
        type=int,
        default=10,
        help="Maximum new digests to generate in this run (default: 10)",
    )
    parser.add_argument(
        "--all-digests",
        action="store_true",
        help="Generate digests for every stored article that does not have one",
    )
    email_group = parser.add_mutually_exclusive_group()
    email_group.add_argument(
        "--email-draft",
        action="store_true",
        help="Generate and print a personalized email draft after curation",
    )
    email_group.add_argument(
        "--send-email",
        action="store_true",
        help="Generate and send the personalized email through Gmail SMTP",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    digest_limit = None if args.all_digests else args.digest_limit
    email_mode = "send" if args.send_email else "draft" if args.email_draft else None
    results = run_scrapers(hours=args.hours, digest_limit=digest_limit, email_mode=email_mode)
    print(f"Fetched YouTube videos: {len(results['youtube'])}")
    print(f"Fetched OpenAI articles: {len(results['openai'])}")
    print(f"Fetched Anthropic articles: {len(results['anthropic'])}")
    print(f"New database rows: {results['saved']}")
    print(f"Old YouTube Shorts rows removed: {results['shorts_removed']}")
    print(f"Transcript/Markdown processing: {results['processing']}")
    print(f"Recent digest curation: {results['processing']['curation']['ranked']} ranked")
    if email_mode:
        email = results["processing"]["email"]
        print(f"Email {'sent' if args.send_email else 'draft generated'}: {email.subject}")
        if not args.send_email:
            print("\n" + email.to_markdown())


if __name__ == "__main__":
    main()
