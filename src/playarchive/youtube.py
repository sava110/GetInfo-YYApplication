from __future__ import annotations

import re
from datetime import datetime
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from playarchive.diff import Snapshot
from playarchive.fetch import FetchError

CHANNEL_ID = "UCUO0QNAilxu52Csw2Bl_EYg"
CHANNEL_ID_PATTERN = re.compile(r"UC[A-Za-z0-9_-]{22}")
_VIDEO_ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{11}")
_XML = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
}


def video_url(video_id: str) -> str:
    if not _VIDEO_ID_PATTERN.fullmatch(video_id):
        return ""
    return f"https://www.youtube.com/watch?v={video_id}"


def parse_latest_video(xml: bytes, channel_id: str) -> Snapshot:
    try:
        feed = ElementTree.fromstring(xml)
    except ElementTree.ParseError as exc:
        raise FetchError("YouTube feed parse failed") from exc

    feed_id = feed.findtext("yt:channelId", namespaces=_XML)
    # YouTube omits the UC prefix at feed level for some channels.
    if feed_id not in (channel_id, channel_id.removeprefix("UC")):
        raise FetchError("unexpected YouTube channel")
    channel_title = feed.findtext("atom:title", default=channel_id, namespaces=_XML)
    latest = None
    for entry in feed.findall("atom:entry", _XML):
        video_id = entry.findtext("yt:videoId", default="", namespaces=_XML)
        title = entry.findtext("atom:title", default="", namespaces=_XML).strip()
        published = entry.findtext("atom:published", default="", namespaces=_XML)
        url = video_url(video_id)
        try:
            release_at = datetime.fromisoformat(published)
        except ValueError:
            continue
        if not url or not title or release_at.tzinfo is None:
            continue
        timestamp = int(release_at.timestamp())
        if latest is None or timestamp > latest[0]:
            latest = (timestamp, video_id, title, url)
    if latest is None:
        raise FetchError("no public videos in YouTube feed")
    timestamp, video_id, title, url = latest
    return Snapshot(
        package_id=channel_id,
        title=channel_title,
        version=video_id,
        updated=timestamp,
        recent_changes=title,
        url=url,
        developer=channel_title,
    )


def fetch_latest_video(channel_id: str) -> Snapshot:
    request = Request(
        f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}",
        headers={"User-Agent": "playarchive"},
    )
    try:
        with urlopen(request, timeout=30) as response:
            xml = response.read()
    except HTTPError as exc:
        raise FetchError(f"YouTube feed status {exc.code}") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise FetchError(str(exc) or exc.__class__.__name__) from exc
    return parse_latest_video(xml, channel_id)
