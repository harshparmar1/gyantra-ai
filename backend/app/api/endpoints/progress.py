from fastapi import APIRouter, HTTPException, Query, status
from app.models.schemas import (
    ProgressUpdateRequest,
    ProgressUpdateResponse,
    ProgressDashboardResponse,
    UserCoursesResponse,
)
from app.services.progress_service import ProgressService

router = APIRouter(prefix="/api/progress", tags=["Progress"])

@router.post("/update", response_model=ProgressUpdateResponse)
async def update_student_progress(payload: ProgressUpdateRequest):
    result = await ProgressService.update_progress(payload)
    if not result.get("success"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=result.get("message", "Update failed"))

    return ProgressUpdateResponse(**result)

@router.get("/dashboard", response_model=ProgressDashboardResponse)
async def get_student_dashboard(
    plan_id: str = Query(..., description="ID of the learning plan"),
    user_id: str = Query("student_default", description="User ID")
):
    dashboard = await ProgressService.get_dashboard(user_id=user_id, plan_id=plan_id)
    if not dashboard:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Progress record or plan not found")

    return ProgressDashboardResponse(**dashboard)

@router.get("/courses", response_model=UserCoursesResponse)
async def list_user_courses(
    user_id: str = Query("student_default", description="User ID")
):
    courses = await ProgressService.get_user_courses(user_id=user_id)
    return UserCoursesResponse(user_id=user_id, courses=courses)

