"""Fetch transcripts for saved YouTube videos that have no transcript yet."""

from app.database.repository import Repository
from app.scrapers.youtube import YouTubeScraper

TRANSCRIPT_UNAVAILABLE_MARKER = "__UNAVAILABLE__"


def process_youtube_transcripts(limit: int | None = None) -> dict[str, int]:
    scraper = YouTubeScraper()
    repo = Repository()
    processed = 0
    unavailable = 0
    failed = 0
    try:
        videos = repo.get_youtube_videos_without_transcript(limit=limit)
        for video in videos:
            try:
                transcript = scraper.get_transcript(video.video_id)
                if transcript is None or not transcript.text.strip():
                    repo.update_youtube_video_transcript(video.video_id, TRANSCRIPT_UNAVAILABLE_MARKER)
                    unavailable += 1
                else:
                    repo.update_youtube_video_transcript(video.video_id, transcript.text)
                    processed += 1
            except Exception as error:
                # Mark once so a video that cannot be reached doesn't block future runs.
                repo.update_youtube_video_transcript(video.video_id, TRANSCRIPT_UNAVAILABLE_MARKER)
                unavailable += 1
                failed += 1
                print(f"Could not fetch transcript for {video.video_id}: {error}")
        return {
            "total": len(videos),
            "processed": processed,
            "unavailable": unavailable,
            "failed": failed,
        }
    finally:
        repo.close()
