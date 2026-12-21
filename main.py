"""Command-line entry point for the source collection pipeline."""

import argparse
import logging

from app.runner import run_scrapers


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch recent AI news and YouTube videos")
    parser.add_argument("--hours", type=int, default=24, help="Look back this many hours (default: 24)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    results = run_scrapers(hours=args.hours)
    print(f"Fetched YouTube videos: {len(results['youtube'])}")
    print(f"Fetched OpenAI articles: {len(results['openai'])}")
    print(f"Fetched Anthropic articles: {len(results['anthropic'])}")
    print(f"New database rows: {results['saved']}")
    print(f"Old YouTube Shorts rows removed: {results['shorts_removed']}")
    print(f"Transcript/Markdown processing: {results['processing']}")


if __name__ == "__main__":
    main()
