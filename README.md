# GYANTRA — AI-Powered YouTube Learning Planner

Gyantra transforms lengthy, overwhelming YouTube tutorials and course playlists into structured, day-wise pedagogical curricula with authentic, topic-aligned timestamps.

---

## Technology Stack

- **Frontend:** Next.js (App Router), React, TypeScript, Tailwind CSS, Lucide Icons.
- **Backend:** Python FastAPI, Motor (PyMongo Async), Pydantic v2.
- **Database:** MongoDB Atlas (`cluster0.hv7m6.mongodb.net`, database: `gyantra`).
- **AI Engine:**
  - Primary: Groq API (`llama-3.3-70b-versatile`, `llama-3.1-8b-instant`).
  - Secondary: OpenRouter API (`meta-llama/llama-3.3-70b-instruct:free`).
  - Strict policy: Verified free models only.
- **Video & Transcripts:** YouTube IFrame Player API, `youtube-transcript-api`, `yt-dlp` metadata extraction, manual transcript parsing (SRT, VTT, timestamped notes).

---

## Implemented Core Features

1. **YouTube URL Input & Inspection:**
   - Validates individual YouTube URLs, Shorts, and playlist links.
   - Extracts video IDs and playlist IDs.
   - Fetches title, thumbnail, channel name, exact duration, and playlist items.
   - Live interactive video card preview before plan generation.

2. **Transcript Extraction & Manual Fallback:**
   - Real-time extraction with `youtube-transcript-api`.
   - Preserves timestamps (`start`, `duration`).
   - Chronological chunking preserving lesson boundaries.
   - Manual transcript upload supporting SRT, VTT, or timestamped notes when captions are disabled.
   - Never generates fake transcripts or hallucinated timestamps.

3. **AI Topic Analysis:**
   - Sends timestamped transcript chunks to Groq/OpenRouter.
   - Extracts structured JSON: topic titles, subtopics, real start/end timestamps, difficulty ratings (Beginner, Intermediate, Advanced), and recommended learning sequence.
   - Automated response validation and MongoDB caching.

4. **Day-Wise Learning Plan Generator:**
   - Customizes plans based on daily study minutes (15, 30, 45, 60, 90 mins), study days (2, 3, 5, 7, 10 days), learning level, and learning pace.
   - Never chops videos into arbitrary equal time intervals.
   - Strictly validates timestamps within total video duration.

5. **YouTube-Style Learning Player:**
   - Embedded video player using YouTube IFrame Player API.
   - Shows current lesson title, course title, Prev/Next buttons, and completion toggle.
   - Right playlist sidebar with Day 1, Day 2, Day 3 tabs.
   - Clicking Day tab filters lessons for that day only.
   - Clicking a lesson seeks directly to its exact start timestamp.
   - Automatically pauses playback when reaching the segment's end timestamp.
   - Visual active lesson highlighting and completion checkmarks.

6. **Progress Tracking & Persistence:**
   - Persists state in MongoDB Atlas: selected day, selected lesson, watched duration, completion status, last playback position, course progress percentage.
   - Instant resumption of student progress.

7. **Database Collections & Indexes (MongoDB Atlas):**
   - `users`, `courses`, `youtube_videos`, `transcripts`, `learning_plans`, `study_days`, `video_segments`, `student_progress`, `watch_history`, `ai_processing_jobs`.
   - Unique and compound indexes for fast lookups and integrity.

8. **Backend REST APIs:**
   - `POST /api/youtube/validate`
   - `POST /api/youtube/video-info`
   - `POST /api/youtube/playlist-info`
   - `POST /api/transcripts/extract`
   - `POST /api/transcripts/upload`
   - `POST /api/ai/analyze`
   - `POST /api/ai/generate-plan`
   - `GET /api/learning-plans/{id}`
   - `GET /api/learning-plans/{id}/days`
   - `GET /api/study-days/{id}/lessons`
   - `POST /api/progress/update`
   - `GET /api/progress/dashboard`

---

## How to Run the Application

### 1. Backend (FastAPI)

```bash
# Activate virtual environment
.\venv\Scripts\activate

# Set PYTHONPATH and start FastAPI server
$env:PYTHONPATH="backend"
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Interactive Swagger API docs available at: `http://localhost:8000/docs`

### 2. Frontend (Next.js)

```bash
cd frontend
npm run dev
```
Open `http://localhost:3000` in your browser.

---

## Running the Automated Test Suite

All 12 feature criteria and API endpoints are tested end-to-end:

```bash
$env:PYTHONPATH="backend"
.\venv\Scripts\python -m pytest backend/tests -v
```

