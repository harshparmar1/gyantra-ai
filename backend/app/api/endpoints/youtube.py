from fastapi import APIRouter, HTTPException, status
from app.models.schemas import (
    YouTubeValidateRequest, YouTubeValidateResponse,
    VideoInfoRequest, VideoInfoResponse,
    PlaylistInfoRequest, PlaylistInfoResponse
)
from app.services.youtube_service import YouTubeService

router = APIRouter(prefix="/api/youtube", tags=["YouTube"])

@router.post("/validate", response_model=YouTubeValidateResponse)
async def validate_youtube_url(payload: YouTubeValidateRequest):
    result = YouTubeService.validate_url(payload.url)
    return YouTubeValidateResponse(**result)

@router.post("/video-info", response_model=VideoInfoResponse)
async def get_video_information(payload: VideoInfoRequest):
    try:
        info = await YouTubeService.get_video_info(payload.url_or_id)
        return VideoInfoResponse(**info)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Failed to fetch video details: {str(e)}")

@router.post("/playlist-info", response_model=PlaylistInfoResponse)
async def get_playlist_information(payload: PlaylistInfoRequest):
    try:
        info = await YouTubeService.get_playlist_info(payload.url_or_id)
        return PlaylistInfoResponse(**info)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Failed to fetch playlist details: {str(e)}")

