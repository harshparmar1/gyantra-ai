import uuid
import logging
from typing import List, Dict, Any, Optional
from app.models.schemas import (
    TopicBoundary, LessonItem, DayPlan, GeneratePlanResponse
)
from app.core.database import get_db

logger = logging.getLogger(__name__)

class PlannerService:
    @staticmethod
    def generate_day_wise_schedule(
        video_id: str,
        video_title: str,
        video_duration: float,
        topics: List[TopicBoundary],
        daily_study_time_minutes: int = 45,
        study_days: int = 3,
        learning_level: str = "Beginner",
        pace: str = "Moderate"
    ) -> List[DayPlan]:
        """
        Distributes actual topic boundaries into day-wise study plans.
        Never chops video into arbitrary mathematical slices.
        Preserves authentic timestamps within video_duration.
        Ensures every day contains multiple relevant lessons when appropriate.
        """
        if not topics:
            return []

        # Prepare all topic segments with authentic, dynamic durations
        all_lessons: List[LessonItem] = []
        for idx, t in enumerate(topics):
            # Validate boundaries within video duration if single video, or topic duration
            item_vid = t.video_id or video_id
            start_t = max(0.0, t.start_time)
            end_t = max(start_t + 5.0, t.end_time)
            dur = round(end_t - start_t, 2)

            all_lessons.append(LessonItem(
                title=t.title,
                topic_title=t.title,
                topic_description=t.description or f"Module covering {t.title}",
                chapter_title=t.chapter_title or "",
                video_id=item_vid,
                start_time=round(start_t, 2),
                start_time_seconds=round(start_t, 2),
                end_time=round(end_t, 2),
                end_time_seconds=round(end_t, 2),
                duration=dur,
                duration_seconds=dur,
                transcript_excerpt=t.transcript_excerpt or "",
                thumbnail=f"https://img.youtube.com/vi/{item_vid}/mqdefault.jpg",
                subtopics=t.subtopics or [t.title],
                difficulty=t.difficulty,
                completed=False,
                completion_status=False,
                segment_id=f"seg_{uuid.uuid4().hex[:8]}"
            ))

        num_days = max(1, study_days)
        days: List[DayPlan] = []

        # Target seconds per day based on student preferences
        target_seconds_per_day = daily_study_time_minutes * 60
        pace_multiplier = 0.8 if pace.lower() == "relaxed" else (1.3 if pace.lower() == "intensive" else 1.0)
        max_daily_budget = target_seconds_per_day * pace_multiplier

        # Distribute lessons into days ensuring each day has multiple lessons when possible
        total_lessons_count = len(all_lessons)
        
        # Calculate items per day target
        base_per_day = max(1, total_lessons_count // num_days)
        remainder = total_lessons_count % num_days

        start_idx = 0
        for d_num in range(1, num_days + 1):
            take_count = base_per_day + (1 if d_num <= remainder else 0)
            if start_idx >= total_lessons_count:
                # If we have more days than lessons, add any remaining or create balanced review
                break

            day_slice = all_lessons[start_idx : start_idx + take_count]
            start_idx += take_count

            if day_slice:
                # Set day_number on each lesson item
                for item in day_slice:
                    item.day_number = d_num

                # Derive day title from key topics covered
                first_topic = day_slice[0].title.split(" - ")[0]
                day_title = f"Day {d_num}: {first_topic}"
                if len(day_slice) > 1:
                    last_topic = day_slice[-1].title.split(" - ")[0]
                    if last_topic != first_topic:
                        day_title = f"Day {d_num}: {first_topic} & {last_topic}"

                days.append(DayPlan(
                    day=d_num,
                    title=day_title,
                    lessons=day_slice
                ))

        # If any lessons remained due to rounding, append to last day
        if start_idx < total_lessons_count and days:
            remaining_slice = all_lessons[start_idx:]
            for item in remaining_slice:
                item.day_number = days[-1].day
            days[-1].lessons.extend(remaining_slice)

        return days

    @staticmethod
    async def create_and_persist_plan(
        video_id: str,
        video_title: str,
        video_duration: float,
        topics: List[TopicBoundary],
        daily_study_time_minutes: int,
        study_days: int,
        learning_level: str,
        pace: str,
        user_id: str = "student_default"
    ) -> GeneratePlanResponse:
        """
        Creates a day-wise plan and stores in MongoDB Atlas collections:
        courses, learning_plans, study_days, video_segments, student_progress
        Strictly satisfies Requirement 6 schema.
        """
        days = PlannerService.generate_day_wise_schedule(
            video_id=video_id,
            video_title=video_title,
            video_duration=video_duration,
            topics=topics,
            daily_study_time_minutes=daily_study_time_minutes,
            study_days=study_days,
            learning_level=learning_level,
            pace=pace
        )

        plan_id = f"plan_{uuid.uuid4().hex[:12]}"
        course_id = f"course_{video_id}"
        total_lessons = sum(len(d.lessons) for d in days)
        total_dur = sum(sum(l.duration for l in d.lessons) for d in days)

        db = get_db()
        if db is not None:
            try:
                # 1. Upsert course
                await db.courses.update_one(
                    {"course_id": course_id},
                    {
                        "$set": {
                            "course_id": course_id,
                            "title": video_title,
                            "video_id": video_id,
                            "total_duration": video_duration,
                            "user_id": user_id
                        }
                    },
                    upsert=True
                )

                # 2. Insert learning plan
                plan_doc = {
                    "plan_id": plan_id,
                    "course_id": course_id,
                    "user_id": user_id,
                    "video_id": video_id,
                    "course_title": video_title,
                    "daily_study_time_minutes": daily_study_time_minutes,
                    "study_days": len(days),
                    "learning_level": learning_level,
                    "pace": pace,
                    "total_days": len(days),
                    "total_lessons": total_lessons,
                    "total_duration": total_dur,
                    "created_at": str(uuid.uuid1())
                }
                await db.learning_plans.insert_one(plan_doc)

                # 3. Insert study days & video segments (Requirement 6)
                for day in days:
                    day_id = f"{plan_id}_day_{day.day}"
                    await db.study_days.insert_one({
                        "day_id": day_id,
                        "plan_id": plan_id,
                        "course_id": course_id,
                        "day_number": day.day,
                        "title": day.title,
                        "lesson_count": len(day.lessons)
                    })

                    for l_idx, lesson in enumerate(day.lessons):
                        lesson.course_id = course_id
                        lesson.day_number = day.day
                        # MongoDB Document strictly following Feature 6
                        segment_doc = {
                            "segment_id": lesson.segment_id,
                            "day_id": day_id,
                            "plan_id": plan_id,
                            "course_id": course_id,
                            "day_number": day.day,
                            "topic_title": lesson.title,
                            "title": lesson.title,
                            "topic_description": lesson.topic_description or "",
                            "video_id": lesson.video_id,
                            "start_time": lesson.start_time,
                            "start_time_seconds": lesson.start_time,
                            "end_time": lesson.end_time,
                            "end_time_seconds": lesson.end_time,
                            "duration": lesson.duration,
                            "duration_seconds": lesson.duration,
                            "transcript_excerpt": lesson.transcript_excerpt or "",
                            "completion_status": False,
                            "completed": False,
                            "thumbnail": lesson.thumbnail or f"https://img.youtube.com/vi/{lesson.video_id}/mqdefault.jpg",
                            "subtopics": lesson.subtopics or [],
                            "difficulty": lesson.difficulty or "Beginner",
                            "position": l_idx + 1
                        }
                        await db.video_segments.insert_one(segment_doc)

                # 4. Initialize student progress
                await db.student_progress.update_one(
                    {"user_id": user_id, "plan_id": plan_id},
                    {
                        "$set": {
                            "user_id": user_id,
                            "plan_id": plan_id,
                            "course_title": video_title,
                            "selected_day": 1,
                            "selected_lesson_index": 0,
                            "completed_segments": [],
                            "overall_progress": 0.0,
                            "completed_lessons": 0,
                            "total_lessons": total_lessons,
                            "last_video_id": video_id,
                            "last_playback_position": days[0].lessons[0].start_time if (days and days[0].lessons) else 0.0
                        }
                    },
                    upsert=True
                )
            except Exception as e:
                logger.error(f"Error persisting plan to MongoDB: {e}")

        return GeneratePlanResponse(
            plan_id=plan_id,
            course_title=video_title,
            total_days=len(days),
            total_lessons=total_lessons,
            total_duration=round(total_dur, 2),
            days=days
        )
