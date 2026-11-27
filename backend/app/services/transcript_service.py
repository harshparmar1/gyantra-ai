import re
import logging
from typing import List, Dict, Any, Optional
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound, VideoUnavailable
from app.models.schemas import TranscriptSegment

logger = logging.getLogger(__name__)

class TranscriptService:
    @staticmethod
    async def extract_transcript(video_id: str, language: str = "en") -> Dict[str, Any]:
        """
        Extract transcript for a YouTube video using youtube-transcript-api.
        Preserves exact timestamps. Never generates fake timestamps or fake transcripts.
        """
        video_id = video_id.strip()
        try:
            # 1. Fetch transcript list (support both 0.x and 1.x API versions)
            if hasattr(YouTubeTranscriptApi, 'list_transcripts'):
                transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
            elif hasattr(YouTubeTranscriptApi, 'list'):
                transcript_list = YouTubeTranscriptApi().list(video_id)
            else:
                transcript_list = YouTubeTranscriptApi().fetch(video_id, languages=[language])
            
            # Find requested language or fallback to any available language (auto-generated or manual)
            transcript = None
            try:
                transcript = transcript_list.find_transcript([language])
            except Exception:
                try:
                    # Find manually created transcript first
                    transcript = transcript_list.find_manually_created_transcript(
                        [t.language_code for t in transcript_list]
                    )
                except Exception:
                    try:
                        # Find auto-generated transcript
                        transcript = transcript_list.find_generated_transcript(
                            [t.language_code for t in transcript_list]
                        )
                    except Exception:
                        # Pick the first available
                        for t in transcript_list:
                            transcript = t
                            break

            if not transcript:
                return {
                    "video_id": video_id,
                    "available": False,
                    "segments": [],
                    "language": language,
                    "is_generated": False,
                    "source": "youtube",
                    "total_duration": 0.0,
                    "message": "No transcript available for this video. You can upload or paste a manual transcript."
                }

            raw_segments = transcript.fetch()
            parsed_segments: List[TranscriptSegment] = []
            total_duration = 0.0

            for seg in raw_segments:
                if isinstance(seg, dict):
                    start = float(seg.get('start', 0.0))
                    duration = float(seg.get('duration', 0.0))
                    text = str(seg.get('text', '')).strip()
                else:
                    start = float(getattr(seg, 'start', 0.0))
                    duration = float(getattr(seg, 'duration', 0.0))
                    text = str(getattr(seg, 'text', '')).strip()
                if text:
                    parsed_segments.append(TranscriptSegment(
                        text=text,
                        start=round(start, 2),
                        duration=round(duration, 2)
                    ))
                    if (start + duration) > total_duration:
                        total_duration = start + duration

            # Sort chronologically by start time
            parsed_segments.sort(key=lambda x: x.start)

            return {
                "video_id": video_id,
                "available": True,
                "segments": parsed_segments,
                "language": transcript.language_code,
                "is_generated": transcript.is_generated,
                "source": "youtube",
                "total_duration": round(total_duration, 2),
                "message": f"Successfully retrieved {len(parsed_segments)} transcript segments."
            }

        except (TranscriptsDisabled, NoTranscriptFound) as e:
            logger.info(f"Captions disabled/not found for video {video_id}: {e}")
            return {
                "video_id": video_id,
                "available": False,
                "segments": [],
                "language": language,
                "is_generated": False,
                "source": "youtube",
                "total_duration": 0.0,
                "message": "Captions are disabled or unavailable for this video. Please upload a manual transcript."
            }
        except VideoUnavailable:
            return {
                "video_id": video_id,
                "available": False,
                "segments": [],
                "language": language,
                "is_generated": False,
                "source": "youtube",
                "total_duration": 0.0,
                "message": "This YouTube video is unavailable or private."
            }
        except Exception as e:
            err_str = str(e)
            logger.error(f"Unexpected error extracting transcript for {video_id}: {err_str}")
            if "blocking requests from your IP" in err_str or "IpBlocked" in err_str or "RequestBlocked" in err_str:
                clean_msg = (
                    "YouTube blocked automatic caption extraction from the cloud server IP. "
                    "If content chapters are detected, you can generate your plan directly—or paste a manual transcript."
                )
            else:
                clean_msg = "Captions unavailable for this video. You can generate using chapters/duration or paste a manual transcript."
            return {
                "video_id": video_id,
                "available": False,
                "segments": [],
                "language": language,
                "is_generated": False,
                "source": "youtube",
                "total_duration": 0.0,
                "message": clean_msg
            }

    @staticmethod
    def parse_manual_transcript(video_id: str, raw_text: str, total_video_duration: float = 0.0) -> List[TranscriptSegment]:
        """
        Parses manual text. Supports:
        - SRT formatted text (00:01:20,000 --> 00:01:25,000)
        - VTT formatted text (00:01:20.000 --> 00:01:25.000)
        - Timestamped lines (e.g. "01:20 Introduction", "[02:30] Next topic")
        - Plain text (splits into numbered chronological chunks over duration or standard time gaps)
        """
        segments: List[TranscriptSegment] = []
        raw_text = raw_text.strip()
        if not raw_text:
            return segments

        # 1. Check for SRT / VTT timestamp arrow: "00:00:10,000 --> 00:00:15,000"
        arrow_pattern = re.compile(
            r'(\d{1,2}:(?:\d{2}:)?\d{2}[,\.]\d{1,3})\s*-->\s*(\d{1,2}:(?:\d{2}:)?\d{2}[,\.]\d{1,3})'
        )
        if arrow_pattern.search(raw_text):
            lines = raw_text.splitlines()
            current_start = None
            current_end = None
            current_text_lines = []

            def timestamp_to_seconds(ts: str) -> float:
                ts = ts.replace(',', '.')
                parts = ts.split(':')
                if len(parts) == 3:
                    return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
                elif len(parts) == 2:
                    return float(parts[0]) * 60 + float(parts[1])
                return 0.0

            for line in lines:
                line_str = line.strip()
                match = arrow_pattern.search(line_str)
                if match:
                    if current_start is not None and current_text_lines:
                        txt = " ".join(current_text_lines).strip()
                        dur = max(1.0, (current_end or current_start + 5.0) - current_start)
                        segments.append(TranscriptSegment(text=txt, start=round(current_start, 2), duration=round(dur, 2)))
                        current_text_lines = []
                    current_start = timestamp_to_seconds(match.group(1))
                    current_end = timestamp_to_seconds(match.group(2))
                elif current_start is not None and line_str and not line_str.isdigit():
                    current_text_lines.append(line_str)

            if current_start is not None and current_text_lines:
                txt = " ".join(current_text_lines).strip()
                dur = max(1.0, (current_end or current_start + 5.0) - current_start)
                segments.append(TranscriptSegment(text=txt, start=round(current_start, 2), duration=round(dur, 2)))

            if segments:
                segments.sort(key=lambda s: s.start)
                return segments

        # 2. Check for YouTube timestamp markers: "[01:30] text" or "01:30 text"
        marker_pattern = re.compile(r'\[?(\d{1,2}:(?:\d{2}:)?\d{2})\]?\s*(.+)')
        lines = raw_text.splitlines()
        found_markers = []
        for line in lines:
            line = line.strip()
            m = marker_pattern.match(line)
            if m:
                ts_str, content = m.group(1), m.group(2).strip()
                parts = [float(p) for p in ts_str.split(':')]
                sec = parts[0]*3600 + parts[1]*60 + parts[2] if len(parts) == 3 else parts[0]*60 + parts[1]
                found_markers.append((sec, content))

        if len(found_markers) >= 2:
            found_markers.sort(key=lambda x: x[0])
            for i in range(len(found_markers)):
                curr_time, text = found_markers[i]
                next_time = found_markers[i+1][0] if i+1 < len(found_markers) else (curr_time + 60.0)
                dur = max(1.0, next_time - curr_time)
                segments.append(TranscriptSegment(text=text, start=round(curr_time, 2), duration=round(dur, 2)))
            return segments

        # 3. Plain text paragraphs: split into numbered paragraphs
        paragraphs = [p.strip() for p in raw_text.split("\n\n") if p.strip()]
        if not paragraphs:
            paragraphs = [line.strip() for line in raw_text.splitlines() if line.strip()]

        if paragraphs:
            num = len(paragraphs)
            avg_duration = max(30.0, total_video_duration / num) if total_video_duration > 0 else 60.0
            for idx, p in enumerate(paragraphs):
                start = idx * avg_duration
                segments.append(TranscriptSegment(
                    text=p,
                    start=round(start, 2),
                    duration=round(avg_duration, 2)
                ))

        return segments

    @staticmethod
    def chunk_transcript(segments: List[TranscriptSegment], max_chunk_duration: float = 300.0, max_words: int = 1200) -> List[Dict[str, Any]]:
        """
        Splits long transcripts into manageable chronological chunks
        while strictly preserving timestamps and order.
        """
        if not segments:
            return []

        chunks: List[Dict[str, Any]] = []
        current_chunk_segments: List[TranscriptSegment] = []
        current_chunk_words = 0
        current_chunk_start = segments[0].start

        for seg in segments:
            words = len(seg.text.split())
            duration_span = (seg.start + seg.duration) - current_chunk_start

            if current_chunk_segments and (duration_span > max_chunk_duration or current_chunk_words + words > max_words):
                end_time = current_chunk_segments[-1].start + current_chunk_segments[-1].duration
                chunk_text = " ".join([s.text for s in current_chunk_segments])
                chunks.append({
                    "start_time": current_chunk_start,
                    "end_time": end_time,
                    "duration": end_time - current_chunk_start,
                    "text": chunk_text,
                    "segment_count": len(current_chunk_segments)
                })
                current_chunk_segments = [seg]
                current_chunk_words = words
                current_chunk_start = seg.start
            else:
                current_chunk_segments.append(seg)
                current_chunk_words += words

        if current_chunk_segments:
            end_time = current_chunk_segments[-1].start + current_chunk_segments[-1].duration
            chunk_text = " ".join([s.text for s in current_chunk_segments])
            chunks.append({
                "start_time": current_chunk_start,
                "end_time": end_time,
                "duration": end_time - current_chunk_start,
                "text": chunk_text,
                "segment_count": len(current_chunk_segments)
            })

        return chunks
