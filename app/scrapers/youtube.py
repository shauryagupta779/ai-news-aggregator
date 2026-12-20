"""Fetch YouTube channel updates and video transcripts."""

from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import parse_qs, urlparse
import os

import feedparser
from pydantic import BaseModel
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import NoTranscriptFound, TranscriptsDisabled
from youtube_transcript_api.proxies import WebshareProxyConfig


class Transcript(BaseModel):
    text: str


class ChannelVideo(BaseModel):
    title: str
    url: str
    video_id: str
    published_at: datetime
    description: str = ""
    transcript: Optional[str] = None


class YouTubeScraper:
    """Read channel RSS feeds and fetch transcripts for their videos."""

    def __init__(self) -> None:
        proxy_config = None
        proxy_username = os.getenv("PROXY_USERNAME")
        proxy_password = os.getenv("PROXY_PASSWORD")
        if proxy_username and proxy_password:
            proxy_config = WebshareProxyConfig(
                proxy_username=proxy_username,
                proxy_password=proxy_password,
            )
        self.transcript_api = YouTubeTranscriptApi(proxy_config=proxy_config)

    @staticmethod
    def _get_rss_url(channel_id: str) -> str:
        return f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"

    @staticmethod
    def extract_video_id(video_id_or_url: str) -> str:
        """Accept a YouTube ID or watch, short, embed, or live URL."""
        value = video_id_or_url.strip()
        if not value:
            raise ValueError("A YouTube video ID or URL is required")
        if "://" not in value:
            value = f"https://{value}"
        parsed = urlparse(value)
        host = parsed.netloc.lower().removeprefix("www.")

        if host == "youtu.be":
            video_id = parsed.path.strip("/").split("/")[0]
        elif host in {"youtube.com", "m.youtube.com", "music.youtube.com"}:
            if parsed.path == "/watch":
                video_id = parse_qs(parsed.query).get("v", [""])[0]
            else:
                parts = parsed.path.strip("/").split("/")
                video_id = parts[1] if len(parts) > 1 and parts[0] in {"shorts", "embed", "live"} else ""
        else:
            # An ID is not a URL. Let the transcript API validate it on fetch.
            if "." not in host and not parsed.path.startswith("/"):
                return video_id_or_url
            raise ValueError(f"Unsupported YouTube URL: {video_id_or_url}")

        if not video_id:
            raise ValueError(f"Could not find a video ID in: {video_id_or_url}")
        return video_id

    def get_transcript(self, video_id_or_url: str) -> Optional[Transcript]:
        video_id = self.extract_video_id(video_id_or_url)
        try:
            fetched = self.transcript_api.fetch(video_id)
            return Transcript(text=" ".join(snippet.text for snippet in fetched.snippets))
        except (TranscriptsDisabled, NoTranscriptFound):
            return None

    def get_latest_videos(self, channel_id: str, hours: int = 24) -> list[ChannelVideo]:
        feed = feedparser.parse(self._get_rss_url(channel_id))
        cutoff_time = datetime.now(timezone.utc) - timedelta(hours=hours)
        videos = []
        for entry in feed.entries:
            link = entry.get("link", "")
            published_parsed = entry.get("published_parsed")
            if not link or "/shorts/" in link or not published_parsed:
                continue
            published_time = datetime(*published_parsed[:6], tzinfo=timezone.utc)
            if published_time >= cutoff_time:
                videos.append(
                    ChannelVideo(
                        title=entry.get("title", ""),
                        url=link,
                        video_id=self.extract_video_id(link),
                        published_at=published_time,
                        description=entry.get("summary", ""),
                    )
                )
        return videos

    def scrape_channel(self, channel_id: str, hours: int = 150) -> list[ChannelVideo]:
        videos = self.get_latest_videos(channel_id, hours)
        results = []
        for video in videos:
            transcript = self.get_transcript(video.video_id)
            results.append(video.model_copy(update={"transcript": transcript.text if transcript else None}))
        return results
