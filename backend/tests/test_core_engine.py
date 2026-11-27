import pytest
import asyncio
from app.services.youtube_service import YouTubeService
from app.services.transcript_service import TranscriptService
from app.services.planner_service import PlannerService
from app.services.progress_service import ProgressService
from app.models.schemas import TopicBoundary, TranscriptSegment, ProgressUpdateRequest
from app.core.database import connect_to_mongo, close_mongo_connection, get_db

@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()

# ----------------- TEST STAGE 1: YouTube Validation -----------------
def test_youtube_url_validation():
    # 1. Valid standard URL
    res1 = YouTubeService.validate_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert res1["valid"] is True
    assert res1["video_id"] == "dQw4w9WgXcQ"
    assert res1["url_type"] == "video"

    # 2. Valid short URL
    res2 = YouTubeService.validate_url("https://youtu.be/dQw4w9WgXcQ")
    assert res2["valid"] is True
    assert res2["video_id"] == "dQw4w9WgXcQ"

    # 3. Valid playlist URL
    res3 = YouTubeService.validate_url("https://www.youtube.com/playlist?list=PLillGF-RfqbZTASqS_RpeXYZ29KU6264N")
    assert res3["valid"] is True
    assert res3["playlist_id"] == "PLillGF-RfqbZTASqS_RpeXYZ29KU6264N"
    assert res3["url_type"] == "playlist"

    # 4. Invalid URL
    res4 = YouTubeService.validate_url("https://example.com/not-youtube")
    assert res4["valid"] is False
    assert res4["error"] is not None

# ----------------- TEST STAGE 2: Transcript Extraction & Parsing -----------------
def test_transcript_manual_parsing_and_chunking():
    # Test SRT parsing
    srt_text = """
1
00:00:10,000 --> 00:00:25,000
Welcome to Python Full Course for Beginners.

2
00:00:26,000 --> 00:00:50,000
In this video we will cover variables, types, loops and functions.
"""
    segments = TranscriptService.parse_manual_transcript("test_vid", srt_text, total_video_duration=60.0)
    assert len(segments) == 2
    assert segments[0].start == 10.0
    assert segments[0].duration == 15.0
    assert "Welcome to Python" in segments[0].text

    # Test chunking
    chunks = TranscriptService.chunk_transcript(segments, max_chunk_duration=30.0)
    assert len(chunks) >= 1
    assert chunks[0]["start_time"] == 10.0
    assert chunks[-1]["end_time"] > 10.0

# ----------------- TEST STAGE 3 & 4: Day-Wise Plan Generation -----------------
def test_planner_topic_boundaries_and_scheduling():
    topics = [
        TopicBoundary(
            topic_id="t1",
            title="Introduction to Python & Setup",
            subtopics=["Installation", "IDE setup"],
            start_time=0.0,
            end_time=300.0,
            duration=300.0,
            difficulty="Beginner",
            description="Getting started"
        ),
        TopicBoundary(
            topic_id="t2",
            title="Variables & Data Types",
            subtopics=["Strings", "Integers", "Floats"],
            start_time=300.0,
            end_time=900.0,
            duration=600.0,
            difficulty="Beginner",
            description="Understanding Python primitives"
        ),
        TopicBoundary(
            topic_id="t3",
            title="Conditional Logic & If-Else",
            subtopics=["Boolean expressions", "Comparisons"],
            start_time=900.0,
            end_time=1500.0,
            duration=600.0,
            difficulty="Intermediate",
            description="Branching programs"
        ),
        TopicBoundary(
            topic_id="t4",
            title="Loops & Iterations",
            subtopics=["For loops", "While loops"],
            start_time=1500.0,
            end_time=2400.0,
            duration=900.0,
            difficulty="Intermediate",
            description="Repeated operations"
        ),
        TopicBoundary(
            topic_id="t5",
            title="Functions & Modularity",
            subtopics=["Def keyword", "Return values", "Parameters"],
            start_time=2400.0,
            end_time=3600.0,
            duration=1200.0,
            difficulty="Advanced",
            description="Writing reusable modules"
        )
    ]

    # Plan for 3 days
    days = PlannerService.generate_day_wise_schedule(
        video_id="py101",
        video_title="Python Full Course",
        video_duration=3600.0,
        topics=topics,
        daily_study_time_minutes=25,
        study_days=3,
        learning_level="Beginner",
        pace="Moderate"
    )

    assert len(days) == 3
    # Verify each day has lessons
    assert all(len(d.lessons) > 0 for d in days)
    # Verify timestamps are chronological and within video duration (3600s)
    for d in days:
        for l in d.lessons:
            assert l.start_time >= 0.0
            assert l.end_time <= 3600.0
            assert l.end_time > l.start_time
            assert l.duration == (l.end_time - l.start_time)

# ----------------- TEST STAGE 5 & 6: MongoDB Integration & Progress -----------------
@pytest.mark.asyncio
async def test_mongodb_plan_creation_and_progress_flow():
    await connect_to_mongo()
    db = get_db()
    assert db is not None

    topics = [
        TopicBoundary(
            topic_id="test_top1",
            title="Unit Testing with Pytest",
            subtopics=["Fixtures", "Assertions"],
            start_time=0.0,
            end_time=300.0,
            duration=300.0,
            difficulty="Beginner",
            description="Basics of testing"
        ),
        TopicBoundary(
            topic_id="test_top2",
            title="Async Testing with AnyIO",
            subtopics=["Async event loops"],
            start_time=300.0,
            end_time=600.0,
            duration=300.0,
            difficulty="Intermediate",
            description="Testing asynchronous code"
        )
    ]

    # Create plan in MongoDB Atlas
    plan_response = await PlannerService.create_and_persist_plan(
        video_id="test_vid_integration",
        video_title="Python Async Mastery",
        video_duration=600.0,
        topics=topics,
        daily_study_time_minutes=15,
        study_days=2,
        learning_level="Beginner",
        pace="Moderate",
        user_id="test_student_1"
    )

    assert plan_response.plan_id.startswith("plan_")
    assert plan_response.total_days == 2
    assert plan_response.total_lessons == 2

    seg1 = plan_response.days[0].lessons[0].segment_id

    # Update progress
    upd = await ProgressService.update_progress(ProgressUpdateRequest(
        user_id="test_student_1",
        plan_id=plan_response.plan_id,
        day_number=1,
        lesson_index=0,
        segment_id=seg1,
        video_id="test_vid_integration",
        watched_seconds=300.0,
        completed=True,
        last_playback_position=300.0
    ))

    assert upd["success"] is True
    assert upd["completed_lessons"] == 1
    assert upd["overall_progress"] == 50.0

    # Get dashboard
    dash = await ProgressService.get_dashboard(user_id="test_student_1", plan_id=plan_response.plan_id)
    assert dash is not None
    assert dash["overall_progress"] == 50.0
    assert dash["completed_lessons"] == 1
    assert len(dash["days"]) == 2
    assert dash["days"][0]["lessons"][0]["completed"] is True
    assert dash["days"][1]["lessons"][0]["completed"] is False

    await close_mongo_connection()

