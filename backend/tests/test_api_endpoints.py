import pytest
import asyncio
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.core.database import connect_to_mongo, close_mongo_connection, get_db

@pytest.mark.asyncio
async def test_full_api_workflow_stages():
    await connect_to_mongo()
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # Test 1: Valid YouTube URL
            val_res = await client.post("/api/youtube/validate", json={
                "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
            })
            assert val_res.status_code == 200
            val_data = val_res.json()
            assert val_data["valid"] is True
            assert val_data["video_id"] == "dQw4w9WgXcQ"

            # Test 2: Invalid YouTube URL
            inv_res = await client.post("/api/youtube/validate", json={
                "url": "https://notyoutube.org/random"
            })
            assert inv_res.status_code == 200
            assert inv_res.json()["valid"] is False

            # Test 3 & 4: Captions handling (Video with / without captions)
            trans_res = await client.post("/api/transcripts/extract", json={
                "video_id": "dQw4w9WgXcQ"
            })
            assert trans_res.status_code == 200
            trans_data = trans_res.json()
            assert "available" in trans_data

            # Test 5: Long Transcript Upload & parsing
            long_transcript = """
00:00:00 --> 00:05:00 Introduction to Machine Learning and Python Environment setup
00:05:00 --> 00:15:00 Core Data Structures: Lists, Tuples, Dictionaries and Sets
00:15:00 --> 00:25:00 Control Flow: Conditionals, Loops and List Comprehensions
00:25:00 --> 00:40:00 Object Oriented Programming: Classes, Methods and Inheritance
00:40:00 --> 00:55:00 Working with NumPy Arrays and Matrix Operations
00:55:00 --> 01:10:00 Data Analysis with Pandas DataFrames and Series
01:10:00 --> 01:30:00 Data Visualization with Matplotlib and Seaborn
"""
            up_res = await client.post("/api/transcripts/upload", json={
                "video_id": "test_ml_course_video",
                "raw_text": long_transcript
            })
            assert up_res.status_code == 200
            assert up_res.json()["segment_count"] == 7

            # Test 6: AI Topic Analysis
            ai_res = await client.post("/api/ai/analyze", json={
                "video_id": "test_ml_course_video",
                "video_title": "Complete Python for Data Science and Machine Learning",
                "video_duration": 5400.0
            })
            assert ai_res.status_code == 200
            ai_data = ai_res.json()
            assert len(ai_data["topics"]) >= 5
            assert ai_data["video_id"] == "test_ml_course_video"

            # Test 7 & 8: Day-wise plan generation & Timestamp validation
            plan_res = await client.post("/api/ai/generate-plan", json={
                "video_id": "test_ml_course_video",
                "video_title": "Complete Python for Data Science and Machine Learning",
                "video_duration": 5400.0,
                "daily_study_time_minutes": 30,
                "study_days": 3,
                "learning_level": "Beginner",
                "pace": "Moderate",
                "user_id": "student_qa"
            })
            assert plan_res.status_code == 200
            plan_data = plan_res.json()
            plan_id = plan_data["plan_id"]
            assert plan_data["total_days"] == 3
            assert len(plan_data["days"]) == 3

            # Validate timestamps within total duration (5400s)
            for day in plan_data["days"]:
                for lesson in day["lessons"]:
                    assert lesson["start_time"] >= 0.0
                    assert lesson["end_time"] <= 5400.0
                    assert lesson["end_time"] > lesson["start_time"]
                    assert lesson["video_id"] == "test_ml_course_video"

            # Test 9: Switching between days (Fetch days via GET API)
            days_res = await client.get(f"/api/learning-plans/{plan_id}/days")
            assert days_res.status_code == 200
            days_data = days_res.json()
            assert len(days_data["days"]) == 3

            first_day_id = days_data["days"][0]["day_id"]

            # Test 10: Fetch day lessons
            lessons_res = await client.get(f"/api/study-days/{first_day_id}/lessons")
            assert lessons_res.status_code == 200
            assert len(lessons_res.json()["lessons"]) > 0

            first_seg = lessons_res.json()["lessons"][0]["segment_id"]

            # Test 11: Lesson completion
            prog_res = await client.post("/api/progress/update", json={
                "user_id": "student_qa",
                "plan_id": plan_id,
                "day_number": 1,
                "lesson_index": 0,
                "segment_id": first_seg,
                "video_id": "test_ml_course_video",
                "watched_seconds": 300.0,
                "completed": True,
                "last_playback_position": 300.0
            })
            assert prog_res.status_code == 200
            assert prog_res.json()["completed_lessons"] >= 1
            assert prog_res.json()["overall_progress"] > 0

            # Test 12: Saving and restoring progress via dashboard
            dash_res = await client.get(f"/api/progress/dashboard?plan_id={plan_id}&user_id=student_qa")
            assert dash_res.status_code == 200
            dash_data = dash_res.json()
            assert dash_data["plan_id"] == plan_id
            assert dash_data["completed_lessons"] >= 1
            assert dash_data["days"][0]["lessons"][0]["completed"] is True
    finally:
        await close_mongo_connection()
