import logging
from typing import Dict, Any, Optional
from app.core.database import get_db
from app.models.schemas import ProgressUpdateRequest, ProgressDashboardResponse, DayPlan, LessonItem

logger = logging.getLogger(__name__)

class ProgressService:
    @staticmethod
    async def update_progress(data: ProgressUpdateRequest) -> Dict[str, Any]:
        db = get_db()
        if db is None:
            return {"success": False, "message": "Database not available"}

        try:
            # 1. Fetch current progress
            current = await db.student_progress.find_one({"user_id": data.user_id, "plan_id": data.plan_id})
            
            # Fetch total lessons from learning_plans
            plan = await db.learning_plans.find_one({"plan_id": data.plan_id})
            total_lessons = plan.get("total_lessons", 1) if plan else 1

            completed_segments = set(current.get("completed_segments", [])) if current else set()
            
            if data.segment_id:
                if data.completed:
                    completed_segments.add(data.segment_id)
                elif data.segment_id in completed_segments and not data.completed:
                    completed_segments.remove(data.segment_id)

            completed_count = len(completed_segments)
            overall_progress = round(min(100.0, (completed_count / total_lessons) * 100), 1)

            # Update student_progress
            await db.student_progress.update_one(
                {"user_id": data.user_id, "plan_id": data.plan_id},
                {
                    "$set": {
                        "selected_day": data.day_number,
                        "selected_lesson_index": data.lesson_index,
                        "last_video_id": data.video_id,
                        "last_playback_position": data.last_playback_position,
                        "completed_segments": list(completed_segments),
                        "completed_lessons": completed_count,
                        "overall_progress": overall_progress
                    }
                },
                upsert=True
            )

            # Record watch history
            await db.watch_history.insert_one({
                "user_id": data.user_id,
                "plan_id": data.plan_id,
                "video_id": data.video_id,
                "segment_id": data.segment_id,
                "day_number": data.day_number,
                "watched_seconds": data.watched_seconds,
                "playback_position": data.last_playback_position
            })

            return {
                "success": True,
                "overall_progress": overall_progress,
                "completed_lessons": completed_count,
                "total_lessons": total_lessons,
                "message": "Progress recorded successfully"
            }
        except Exception as e:
            logger.error(f"Error updating progress: {e}")
            return {"success": False, "message": str(e)}

    @staticmethod
    async def get_dashboard(user_id: str, plan_id: str) -> Optional[Dict[str, Any]]:
        db = get_db()
        if db is None:
            return None

        try:
            plan = await db.learning_plans.find_one({"plan_id": plan_id})
            if not plan:
                return None

            progress = await db.student_progress.find_one({"user_id": user_id, "plan_id": plan_id})
            completed_segments = set(progress.get("completed_segments", [])) if progress else set()

            # Retrieve all study days and video segments
            study_days_cursor = db.study_days.find({"plan_id": plan_id}).sort("day_number", 1)
            study_days = await study_days_cursor.to_list(length=100)

            days_list: list[DayPlan] = []
            for day in study_days:
                segments_cursor = db.video_segments.find({"day_id": day["day_id"]}).sort("position", 1)
                segments = await segments_cursor.to_list(length=100)

                lesson_items = [
                    LessonItem(
                        title=s.get("title") or s.get("topic_title", "Lesson"),
                        topic_title=s.get("topic_title") or s.get("title", "Lesson"),
                        topic_description=s.get("topic_description", ""),
                        video_id=s["video_id"],
                        start_time=float(s.get("start_time", s.get("start_time_seconds", 0.0))),
                        start_time_seconds=float(s.get("start_time_seconds", s.get("start_time", 0.0))),
                        end_time=float(s.get("end_time", s.get("end_time_seconds", 0.0))),
                        end_time_seconds=float(s.get("end_time_seconds", s.get("end_time", 0.0))),
                        duration=float(s.get("duration", s.get("duration_seconds", 0.0))),
                        duration_seconds=float(s.get("duration_seconds", s.get("duration", 0.0))),
                        transcript_excerpt=s.get("transcript_excerpt", ""),
                        thumbnail=s.get("thumbnail") or f"https://img.youtube.com/vi/{s['video_id']}/mqdefault.jpg",
                        subtopics=s.get("subtopics", []),
                        difficulty=s.get("difficulty", "Beginner"),
                        course_id=s.get("course_id", plan.get("course_id", "")),
                        day_number=s.get("day_number", day["day_number"]),
                        completed=(s["segment_id"] in completed_segments),
                        completion_status=(s["segment_id"] in completed_segments),
                        segment_id=s["segment_id"]
                    )
                    for s in segments
                ]

                days_list.append(DayPlan(
                    day=day["day_number"],
                    title=day["title"],
                    lessons=lesson_items
                ))

            total_lessons = sum(len(d.lessons) for d in days_list)
            completed_count = len(completed_segments)
            overall_progress = round(min(100.0, (completed_count / total_lessons) * 100), 1) if total_lessons > 0 else 0.0

            return {
                "plan_id": plan_id,
                "course_title": plan.get("course_title", "Course"),
                "user_id": user_id,
                "overall_progress": overall_progress,
                "completed_lessons": completed_count,
                "total_lessons": total_lessons,
                "selected_day": progress.get("selected_day", 1) if progress else 1,
                "selected_lesson_index": progress.get("selected_lesson_index", 0) if progress else 0,
                "last_video_id": progress.get("last_video_id", plan.get("video_id")) if progress else plan.get("video_id"),
                "last_playback_position": progress.get("last_playback_position", 0.0) if progress else 0.0,
                "days": [d.model_dump() for d in days_list]
            }
        except Exception as e:
            logger.error(f"Error fetching dashboard: {e}")
            return None

    @staticmethod
    async def get_user_courses(user_id: str) -> list[Dict[str, Any]]:
        db = get_db()
        if db is None:
            return []

        try:
            plans_cursor = db.learning_plans.find({"user_id": user_id}, {"_id": 0}).sort("_id", -1)
            plans = await plans_cursor.to_list(length=100)

            courses = []
            for p in plans:
                plan_id = p.get("plan_id")
                video_id = p.get("video_id", "")
                total_lessons = int(p.get("total_lessons", 0) or 0)
                progress = await db.student_progress.find_one({"user_id": user_id, "plan_id": plan_id})

                completed_lessons = int(progress.get("completed_lessons", 0) or 0) if progress else 0
                overall_progress = float(progress.get("overall_progress", 0.0) or 0.0) if progress else 0.0
                if total_lessons > 0 and completed_lessons >= total_lessons:
                    overall_progress = 100.0
                    course_status = "Completed"
                elif overall_progress >= 100.0 and total_lessons > 0:
                    course_status = "Completed"
                else:
                    course_status = "In Progress"

                courses.append({
                    "plan_id": plan_id,
                    "course_title": p.get("course_title", "Course"),
                    "video_id": video_id,
                    "thumbnail": f"https://img.youtube.com/vi/{video_id}/mqdefault.jpg" if video_id else "",
                    "total_days": int(p.get("total_days", 1) or 1),
                    "total_lessons": total_lessons,
                    "completed_lessons": completed_lessons,
                    "overall_progress": round(overall_progress, 1),
                    "status": course_status,
                    "selected_day": int(progress.get("selected_day", 1) or 1) if progress else 1,
                    "selected_lesson_index": int(progress.get("selected_lesson_index", 0) or 0) if progress else 0,
                    "last_playback_position": float(progress.get("last_playback_position", 0.0) or 0.0) if progress else 0.0,
                    "total_duration": float(p.get("total_duration", 0.0) or 0.0),
                    "created_at": str(p.get("created_at", "")),
                })

            return courses
        except Exception as e:
            logger.error(f"Error fetching user courses: {e}")
            return []
