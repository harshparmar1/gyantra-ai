from fastapi import APIRouter, HTTPException, status
from app.models.schemas import (
    AIAnalyzeRequest, AIAnalyzeResponse,
    GeneratePlanRequest, GeneratePlanResponse
)
from app.services.transcript_service import TranscriptService
from app.services.ai_service import AIService
from app.services.planner_service import PlannerService
from app.core.database import get_db

router = APIRouter(prefix="/api/ai", tags=["AI Engine"])

@router.post("/analyze", response_model=AIAnalyzeResponse)
async def analyze_video_topics(payload: AIAnalyzeRequest):
    # Retrieve transcript from database or directly extract
    segments = []
    db = get_db()
    if db is not None:
        trans_doc = await db.transcripts.find_one({"video_id": payload.video_id})
        if trans_doc and "segments" in trans_doc:
            from app.models.schemas import TranscriptSegment
            segments = [TranscriptSegment(**s) for s in trans_doc["segments"]]

    if not segments:
        extract_res = await TranscriptService.extract_transcript(payload.video_id)
        segments = extract_res.get("segments", [])

    duration = payload.video_duration or (max((s.start + s.duration for s in segments), default=0.0) if segments else 0.0)
    chunks = TranscriptService.chunk_transcript(segments)

    # Check for creator chapters from video info
    chapters = []
    try:
        from app.services.youtube_service import YouTubeService
        v_info = await YouTubeService.get_video_info(payload.video_id)
        chapters = v_info.get("chapters", [])
        if duration <= 0 and v_info.get("duration"):
            duration = float(v_info["duration"])
    except Exception:
        chapters = []

    result = await AIService.analyze_topics(
        video_id=payload.video_id,
        video_title=payload.video_title or payload.video_id,
        transcript_chunks=chunks,
        video_duration=duration,
        chapters=chapters
    )
    return result

@router.post("/generate-plan", response_model=GeneratePlanResponse)
async def generate_day_wise_plan(payload: GeneratePlanRequest):
    topics = payload.topics
    course_title = payload.playlist_title or payload.video_title or "Gyantra Learning Course"
    total_duration = payload.video_duration

    # Feature 5: Multi-Video Playlist Support
    if not topics and payload.playlist_id:
        try:
            from app.services.youtube_service import YouTubeService
            playlist_data = await YouTubeService.get_playlist_info(payload.playlist_id)
            items = playlist_data.get("items", [])
            course_title = playlist_data.get("title", course_title)
            
            all_playlist_topics = []
            accumulated_duration = 0.0

            # Process playlist items (up to 20 videos)
            for item in items[:20]:
                vid = item["video_id"]
                v_title = item.get("title", f"Video {vid}")
                v_dur = float(item.get("duration", 0))

                # Retrieve or extract transcript for this video
                segments = []
                db = get_db()
                if db is not None:
                    trans_doc = await db.transcripts.find_one({"video_id": vid})
                    if trans_doc and "segments" in trans_doc:
                        from app.models.schemas import TranscriptSegment
                        segments = [TranscriptSegment(**s) for s in trans_doc["segments"]]

                if not segments:
                    extract_res = await TranscriptService.extract_transcript(vid)
                    segments = extract_res.get("segments", [])

                if v_dur <= 0 and segments:
                    v_dur = max((s.start + s.duration for s in segments), default=0.0)

                chunks = TranscriptService.chunk_transcript(segments)
                
                # Fetch video info & chapters
                chapters = []
                try:
                    v_info = await YouTubeService.get_video_info(vid)
                    chapters = v_info.get("chapters", [])
                    if v_dur <= 0 and v_info.get("duration"):
                        v_dur = float(v_info["duration"])
                except Exception:
                    chapters = []

                ai_res = await AIService.analyze_topics(
                    video_id=vid,
                    video_title=v_title,
                    transcript_chunks=chunks,
                    video_duration=v_dur,
                    chapters=chapters
                )

                for t in ai_res.topics:
                    t.video_id = vid
                    all_playlist_topics.append(t)

                accumulated_duration += v_dur

            if all_playlist_topics:
                topics = all_playlist_topics
                total_duration = accumulated_duration
        except Exception as e:
            # Fallback to single video processing if playlist fetching encounters issue
            pass

    if not topics:
        # Run analysis for single video
        segments = []
        db = get_db()
        if db is not None:
            trans_doc = await db.transcripts.find_one({"video_id": payload.video_id})
            if trans_doc and "segments" in trans_doc:
                from app.models.schemas import TranscriptSegment
                segments = [TranscriptSegment(**s) for s in trans_doc["segments"]]

        if not segments:
            extract_res = await TranscriptService.extract_transcript(payload.video_id)
            segments = extract_res.get("segments", [])

        duration = total_duration or (max((s.start + s.duration for s in segments), default=0.0) if segments else 0.0)
        chunks = TranscriptService.chunk_transcript(segments)

        chapters = []
        try:
            from app.services.youtube_service import YouTubeService
            v_info = await YouTubeService.get_video_info(payload.video_id)
            chapters = v_info.get("chapters", [])
            if duration <= 0 and v_info.get("duration"):
                duration = float(v_info["duration"])
        except Exception:
            chapters = []

        ai_analysis = await AIService.analyze_topics(
            video_id=payload.video_id,
            video_title=payload.video_title,
            transcript_chunks=chunks,
            video_duration=duration,
            chapters=chapters
        )
        topics = ai_analysis.topics

    if not topics:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Unable to determine topics for this video. Please upload or specify transcript content."
        )

    plan = await PlannerService.create_and_persist_plan(
        video_id=payload.video_id,
        video_title=course_title,
        video_duration=total_duration or 1800.0,
        topics=topics,
        daily_study_time_minutes=payload.daily_study_time_minutes,
        study_days=payload.study_days,
        learning_level=payload.learning_level,
        pace=payload.pace,
        user_id=payload.user_id or "student_default"
    )

    return plan

