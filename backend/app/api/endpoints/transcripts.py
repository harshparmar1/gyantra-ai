from fastapi import APIRouter, HTTPException, status
from app.models.schemas import (
    TranscriptExtractRequest, TranscriptExtractResponse,
    TranscriptUploadRequest, TranscriptUploadResponse
)
from app.services.transcript_service import TranscriptService
from app.core.database import get_db

router = APIRouter(prefix="/api/transcripts", tags=["Transcripts"])

@router.post("/extract", response_model=TranscriptExtractResponse)
async def extract_transcript(payload: TranscriptExtractRequest):
    result = await TranscriptService.extract_transcript(payload.video_id, payload.language or "en")
    
    # Save transcript into MongoDB if available
    if result.get("available") and result.get("segments"):
        db = get_db()
        if db is not None:
            try:
                await db.transcripts.update_one(
                    {"video_id": payload.video_id},
                    {
                        "$set": {
                            "video_id": payload.video_id,
                            "language": result["language"],
                            "is_generated": result["is_generated"],
                            "source": result["source"],
                            "total_duration": result["total_duration"],
                            "segments": [s.model_dump() for s in result["segments"]]
                        }
                    },
                    upsert=True
                )
            except Exception:
                pass

    return TranscriptExtractResponse(**result)

@router.post("/upload", response_model=TranscriptUploadResponse)
async def upload_transcript(payload: TranscriptUploadRequest):
    segments = []
    if payload.segments:
        segments = payload.segments
    elif payload.raw_text:
        segments = TranscriptService.parse_manual_transcript(payload.video_id, payload.raw_text)

    if not segments:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not extract any transcript segments from the provided content."
        )

    db = get_db()
    if db is not None:
        try:
            total_duration = max((s.start + s.duration for s in segments), default=0.0)
            await db.transcripts.update_one(
                {"video_id": payload.video_id},
                {
                    "$set": {
                        "video_id": payload.video_id,
                        "language": payload.language or "en",
                        "is_generated": False,
                        "source": "manual_upload",
                        "total_duration": total_duration,
                        "segments": [s.model_dump() for s in segments]
                    }
                },
                upsert=True
            )
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Database write error: {str(e)}")

    return TranscriptUploadResponse(
        video_id=payload.video_id,
        success=True,
        segment_count=len(segments),
        message=f"Successfully uploaded and parsed {len(segments)} transcript segments."
    )
