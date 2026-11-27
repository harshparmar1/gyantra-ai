import re
import logging
from typing import Dict, Any, Optional, Tuple, List
import httpx
import yt_dlp
from app.core.config import settings

logger = logging.getLogger(__name__)

# Regex patterns for YouTube video and playlist IDs
VIDEO_ID_REGEX = re.compile(
    r'(?:https?:\/\/)?(?:www\.|m\.)?(?:youtube\.com\/(?:watch\?.*?v=|embed\/|v\/|shorts\/)|youtu\.be\/)([a-zA-Z0-9_-]{11})'
)
PLAYLIST_ID_REGEX = re.compile(
    r'[?&]list=([a-zA-Z0-9_-]+)'
)

class YouTubeService:
    @staticmethod
    def extract_ids_from_url(url: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Extracts (video_id, playlist_id) from any valid YouTube URL.
        """
        url = url.strip()
        video_id = None
        playlist_id = None

        vid_match = VIDEO_ID_REGEX.search(url)
        if vid_match:
            video_id = vid_match.group(1)

        plist_match = PLAYLIST_ID_REGEX.search(url)
        if plist_match:
            playlist_id = plist_match.group(1)

        # Standalone 11-char string check
        if not video_id and not playlist_id and re.fullmatch(r'[a-zA-Z0-9_-]{11}', url):
            video_id = url

        return video_id, playlist_id

    @staticmethod
    def validate_url(url: str) -> Dict[str, Any]:
        video_id, playlist_id = YouTubeService.extract_ids_from_url(url)
        if not video_id and not playlist_id:
            return {
                "valid": False,
                "url_type": "invalid",
                "video_id": None,
                "playlist_id": None,
                "error": "The provided URL is not a recognized YouTube video or playlist link."
            }

        url_type = "both" if (video_id and playlist_id) else ("video" if video_id else "playlist")
        canonical_url = f"https://www.youtube.com/watch?v={video_id}" if video_id else f"https://www.youtube.com/playlist?list={playlist_id}"

        return {
            "valid": True,
            "url_type": url_type,
            "video_id": video_id,
            "playlist_id": playlist_id,
            "canonical_url": canonical_url,
            "error": None
        }

    @staticmethod
    def extract_chapters_from_info(info: Dict[str, Any], duration: float) -> List[Dict[str, Any]]:
        """
        Extracts native YouTube creator chapters or parses timestamps from description.
        Returns list of { 'title': str, 'start_time': float, 'end_time': float, 'duration': float }.
        """
        # 1. Native yt-dlp chapters
        raw_chapters = info.get("chapters")
        if raw_chapters and isinstance(raw_chapters, list):
            chapters = []
            for c in raw_chapters:
                st = float(c.get("start_time", 0.0))
                et = float(c.get("end_time", st + 60.0))
                title = c.get("title", "").strip()
                if title and et > st:
                    chapters.append({
                        "title": title,
                        "start_time": round(st, 2),
                        "end_time": round(et, 2),
                        "duration": round(et - st, 2)
                    })
            if len(chapters) >= 2:
                return chapters

        # 2. Regex from description
        desc = info.get("description", "")
        if desc:
            pattern = re.compile(r'(?:^|\n)\s*(?:\[|\()?(\d{1,2}:(?:\d{2}:)?\d{2})(?:\]|\))?\s*[-–—:]?\s*([^\n\r]+)')
            matches = pattern.findall(desc)
            if len(matches) >= 2:
                items = []
                for ts_str, title_str in matches:
                    parts = [int(p) for p in ts_str.split(':')]
                    sec = parts[0]*3600 + parts[1]*60 + parts[2] if len(parts) == 3 else parts[0]*60 + parts[1]
                    title_clean = title_str.strip()
                    if title_clean:
                        items.append((float(sec), title_clean))
                items.sort(key=lambda x: x[0])
                chapters = []
                for idx in range(len(items)):
                    st = items[idx][0]
                    et = items[idx + 1][0] if idx + 1 < len(items) else (duration if duration > st else st + 180.0)
                    if et > st:
                        chapters.append({
                            "title": items[idx][1],
                            "start_time": round(st, 2),
                            "end_time": round(et, 2),
                            "duration": round(et - st, 2)
                        })
                if len(chapters) >= 2:
                    return chapters

        return []

    @staticmethod
    def _parse_iso8601_duration(iso_dur: str) -> int:
        """Parses YouTube ISO-8601 duration (e.g. PT10H15M30S) into total seconds."""
        if not iso_dur:
            return 0
        m = re.match(r'^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$', iso_dur)
        if not m:
            return 0
        h = int(m.group(1) or 0)
        mins = int(m.group(2) or 0)
        s = int(m.group(3) or 0)
        return h * 3600 + mins * 60 + s

    @staticmethod
    async def get_video_info(url_or_id: str) -> Dict[str, Any]:
        video_id, _ = YouTubeService.extract_ids_from_url(url_or_id)
        if not video_id:
            raise ValueError(f"Invalid video URL or ID: {url_or_id}")

        canonical_url = f"https://www.youtube.com/watch?v={video_id}"

        # 1. Try YouTube Data API v3 first when configured (fast, never cloud-IP blocked)
        if settings.YOUTUBE_API_KEY:
            try:
                api_url = (
                    f"https://www.googleapis.com/youtube/v3/videos"
                    f"?part=snippet,contentDetails,statistics&id={video_id}&key={settings.YOUTUBE_API_KEY}"
                )
                async with httpx.AsyncClient(timeout=8.0) as client:
                    res = await client.get(api_url)
                    if res.status_code == 200:
                        items = res.json().get("items", [])
                        if items:
                            item = items[0]
                            snippet = item.get("snippet", {})
                            content_details = item.get("contentDetails", {})
                            stats = item.get("statistics", {})
                            dur = YouTubeService._parse_iso8601_duration(content_details.get("duration", ""))
                            desc = snippet.get("description", "") or ""
                            thumbs = snippet.get("thumbnails", {})
                            thumb_url = (
                                thumbs.get("maxres", {}).get("url")
                                or thumbs.get("high", {}).get("url")
                                or thumbs.get("medium", {}).get("url")
                                or f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg"
                            )
                            chapters = YouTubeService.extract_chapters_from_info({"description": desc}, float(dur))
                            return {
                                "video_id": video_id,
                                "title": snippet.get("title", f"YouTube Video ({video_id})"),
                                "thumbnail": thumb_url,
                                "channel_name": snippet.get("channelTitle", "YouTube Creator"),
                                "duration": dur,
                                "description": desc[:3000],
                                "view_count": int(stats.get("viewCount", 0) or 0),
                                "chapters": chapters
                            }
            except Exception as e:
                logger.warning(f"YouTube Data API v3 failed for {video_id}: {e}. Trying yt-dlp.")

        # 2. Try yt-dlp with strict socket timeout so serverless never hangs
        try:
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'skip_download': True,
                'extract_flat': False,
                'socket_timeout': 5,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(canonical_url, download=False)
                if info:
                    dur = int(info.get("duration", 0))
                    desc = info.get("description", "") or ""
                    chapters = YouTubeService.extract_chapters_from_info(info, float(dur))
                    return {
                        "video_id": video_id,
                        "title": info.get("title", f"YouTube Video ({video_id})"),
                        "thumbnail": info.get("thumbnail") or f"https://img.youtube.com/vi/{video_id}/maxresdefault.jpg",
                        "channel_name": info.get("uploader") or info.get("channel", "YouTube Creator"),
                        "duration": dur,
                        "description": desc[:3000],
                        "view_count": info.get("view_count", 0),
                        "chapters": chapters
                    }
        except Exception as e:
            logger.warning(f"yt-dlp extract failed for {video_id}: {e}. Falling back to oEmbed.")

        # 2. Fallback to oEmbed + default thumbnails
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(f"https://www.youtube.com/oembed?url={canonical_url}&format=json")
                if res.status_code == 200:
                    data = res.json()
                    return {
                        "video_id": video_id,
                        "title": data.get("title", f"Video {video_id}"),
                        "thumbnail": data.get("thumbnail_url") or f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg",
                        "channel_name": data.get("author_name", "YouTube Creator"),
                        "duration": 0,  # oEmbed does not provide duration
                        "description": "",
                        "view_count": 0,
                        "chapters": []
                    }
        except Exception as e:
            logger.error(f"oEmbed fallback also failed: {e}")

        # Basic fallback with standard YouTube thumbnail
        return {
            "video_id": video_id,
            "title": f"YouTube Video ({video_id})",
            "thumbnail": f"https://img.youtube.com/vi/{video_id}/hqdefault.jpg",
            "channel_name": "YouTube Creator",
            "duration": 0,
            "description": "",
            "view_count": 0,
            "chapters": []
        }

    @staticmethod
    async def get_playlist_info(url_or_id: str) -> Dict[str, Any]:
        _, playlist_id = YouTubeService.extract_ids_from_url(url_or_id)
        if not playlist_id and url_or_id.startswith("PL"):
            playlist_id = url_or_id

        if not playlist_id:
            raise ValueError(f"Invalid playlist URL or ID: {url_or_id}")

        canonical_url = f"https://www.youtube.com/playlist?list={playlist_id}"

        try:
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'extract_flat': 'in_playlist',
                'skip_download': True,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(canonical_url, download=False)
                if not info:
                    raise ValueError("Could not extract playlist information.")

                entries = info.get("entries", [])
                items: List[Dict[str, Any]] = []

                for idx, entry in enumerate(entries):
                    v_id = entry.get("id") or entry.get("url")
                    if not v_id:
                        continue
                    # Clean video ID if it's a full URL
                    if "watch?v=" in str(v_id):
                        v_id = v_id.split("watch?v=")[-1].split("&")[0]

                    items.append({
                        "video_id": v_id,
                        "title": entry.get("title", f"Lesson {idx + 1}"),
                        "thumbnail": entry.get("thumbnail") or f"https://img.youtube.com/vi/{v_id}/hqdefault.jpg",
                        "duration": int(entry.get("duration") or 0),
                        "position": idx + 1
                    })

                return {
                    "playlist_id": playlist_id,
                    "title": info.get("title", "YouTube Playlist Course"),
                    "channel_name": info.get("uploader") or info.get("channel", "YouTube Creator"),
                    "item_count": len(items),
                    "items": items
                }
        except Exception as e:
            logger.error(f"Error fetching playlist info for {playlist_id}: {e}")
            raise ValueError(f"Failed to fetch playlist info: {str(e)}")

