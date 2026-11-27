from fastapi import APIRouter, HTTPException, status
from typing import List, Dict, Any
from app.core.database import get_db

router = APIRouter(prefix="/api", tags=["Plans"])

@router.get("/learning-plans/{plan_id}")
async def get_learning_plan(plan_id: str):
    db = get_db()
    if db is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not ready")

    plan = await db.learning_plans.find_one({"plan_id": plan_id}, {"_id": 0})
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Learning plan not found")

    return plan

@router.get("/learning-plans/{plan_id}/days")
async def get_plan_days(plan_id: str):
    db = get_db()
    if db is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not ready")

    days_cursor = db.study_days.find({"plan_id": plan_id}, {"_id": 0}).sort("day_number", 1)
    days = await days_cursor.to_list(length=100)
    return {"plan_id": plan_id, "days": days}

@router.get("/study-days/{day_id}/lessons")
async def get_day_lessons(day_id: str):
    db = get_db()
    if db is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database not ready")

    lessons_cursor = db.video_segments.find({"day_id": day_id}, {"_id": 0}).sort("position", 1)
    lessons = await lessons_cursor.to_list(length=100)
    return {"day_id": day_id, "lessons": lessons}

