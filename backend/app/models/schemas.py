from typing import List, Optional, Any, Dict
from pydantic import BaseModel, Field

# ----------------- YouTube Models -----------------
class YouTubeValidateRequest(BaseModel):
    url: str

class YouTubeValidateResponse(BaseModel):
    valid: bool
    url_type: str = "unknown"  # "video", "playlist", "both", "invalid"
    video_id: Optional[str] = None
    playlist_id: Optional[str] = None
    canonical_url: Optional[str] = None
    error: Optional[str] = None

class VideoInfoRequest(BaseModel):
    url_or_id: str

class VideoInfoResponse(BaseModel):
    video_id: str
    title: str
    thumbnail: str
    channel_name: str
    duration: int  # in seconds
    description: Optional[str] = ""
    view_count: Optional[int] = 0
    chapters: Optional[List[Dict[str, Any]]] = []

class PlaylistItem(BaseModel):
    video_id: str
    title: str
    thumbnail: str
    duration: int
    position: int

class PlaylistInfoRequest(BaseModel):
    url_or_id: str

class PlaylistInfoResponse(BaseModel):
    playlist_id: str
    title: str
    channel_name: str
    item_count: int
    items: List[PlaylistItem] = []

# ----------------- Transcript Models -----------------
class TranscriptSegment(BaseModel):
    text: str
    start: float
    duration: float

class TranscriptExtractRequest(BaseModel):
    video_id: str
    language: Optional[str] = "en"

class TranscriptExtractResponse(BaseModel):
    video_id: str
    available: bool
    segments: List[TranscriptSegment] = []
    language: str = "en"
    is_generated: bool = False
    source: str = "youtube"
    total_duration: float = 0.0
    message: Optional[str] = None

class TranscriptUploadRequest(BaseModel):
    video_id: str
    raw_text: Optional[str] = None
    segments: Optional[List[TranscriptSegment]] = None
    language: Optional[str] = "en"

class TranscriptUploadResponse(BaseModel):
    video_id: str
    success: bool
    segment_count: int
    message: str

# ----------------- AI Analysis Models -----------------
class TopicBoundary(BaseModel):
    topic_id: str
    title: str
    subtopics: List[str] = []
    start_time: float
    end_time: float
    duration: float
    difficulty: str = "Beginner"  # "Beginner", "Intermediate", "Advanced"
    description: str
    transcript_excerpt: Optional[str] = ""
    video_id: Optional[str] = None
    chapter_title: Optional[str] = None

class AIAnalyzeRequest(BaseModel):
    video_id: str
    video_title: Optional[str] = ""
    video_duration: Optional[float] = None
    custom_instructions: Optional[str] = ""
    playlist_id: Optional[str] = None

class AIAnalyzeResponse(BaseModel):
    video_id: str
    topics: List[TopicBoundary]
    learning_sequence: List[str]
    provider_used: str
    model_used: str
    cached: bool = False

# ----------------- Learning Plan Models -----------------
class LessonItem(BaseModel):
    title: str
    video_id: str
    start_time: float
    end_time: float
    duration: float
    completed: bool = False
    segment_id: Optional[str] = None
    # Extended fields for full requirement compliance
    topic_title: Optional[str] = None
    topic_description: Optional[str] = ""
    chapter_title: Optional[str] = ""
    start_time_seconds: Optional[float] = None
    end_time_seconds: Optional[float] = None
    duration_seconds: Optional[float] = None
    transcript_excerpt: Optional[str] = ""
    thumbnail: Optional[str] = ""
    subtopics: Optional[List[str]] = []
    difficulty: Optional[str] = "Beginner"
    course_id: Optional[str] = None
    day_number: Optional[int] = None
    completion_status: Optional[bool] = False

    def model_post_init(self, __context):
        if not self.topic_title:
            self.topic_title = self.title
        if self.start_time_seconds is None:
            self.start_time_seconds = self.start_time
        if self.end_time_seconds is None:
            self.end_time_seconds = self.end_time
        if self.duration_seconds is None:
            self.duration_seconds = self.duration
        if self.completion_status is None:
            self.completion_status = self.completed
        if not self.thumbnail:
            self.thumbnail = f"https://img.youtube.com/vi/{self.video_id}/mqdefault.jpg"

class DayPlan(BaseModel):
    day: int
    title: str
    lessons: List[LessonItem]

class GeneratePlanRequest(BaseModel):
    video_id: str
    video_title: str
    video_duration: float
    daily_study_time_minutes: int = 45
    study_days: int = 3
    learning_level: str = "Beginner"  # "Beginner", "Intermediate", "Advanced"
    pace: str = "Moderate"            # "Relaxed", "Moderate", "Intensive"
    user_id: Optional[str] = "student_default"
    topics: Optional[List[TopicBoundary]] = None
    playlist_id: Optional[str] = None
    playlist_title: Optional[str] = None

class GeneratePlanResponse(BaseModel):
    plan_id: str
    course_title: str
    total_days: int
    total_lessons: int
    total_duration: float
    days: List[DayPlan]

# ----------------- Progress Models -----------------
class ProgressUpdateRequest(BaseModel):
    user_id: str = "student_default"
    plan_id: str
    day_number: int
    lesson_index: Optional[int] = 0
    segment_id: Optional[str] = None
    video_id: str
    watched_seconds: float = 0.0
    completed: bool = False
    last_playback_position: float = 0.0

class ProgressUpdateResponse(BaseModel):
    success: bool
    overall_progress: float
    completed_lessons: int
    total_lessons: int
    message: str

class DashboardLesson(BaseModel):
    title: str
    video_id: str
    start_time: float
    end_time: float
    duration: float
    completed: bool
    day_number: int
    lesson_index: int

class ProgressDashboardResponse(BaseModel):
    plan_id: str
    course_title: str
    user_id: str
    overall_progress: float
    completed_lessons: int
    total_lessons: int
    selected_day: int
    selected_lesson_index: int
    last_video_id: Optional[str] = None
    last_playback_position: float = 0.0
    days: List[DayPlan] = []

# ----------------- Auth & Course Status Models -----------------
class SendRegisterOtpRequest(BaseModel):
    email: str
    name: Optional[str] = "Student"

class VerifyRegisterOtpRequest(BaseModel):
    email: str
    otp: str

class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    otp: str

class LoginRequest(BaseModel):
    email: str
    password: str

class UserInfo(BaseModel):
    user_id: str
    name: str
    email: str

class AuthResponse(BaseModel):
    success: bool
    token: str
    user: UserInfo
    message: str

class ForgotPasswordRequest(BaseModel):
    email: str

class VerifyOtpRequest(BaseModel):
    email: str
    otp: str

class ResetPasswordRequest(BaseModel):
    email: str
    otp: str
    new_password: str

class UserCourseSummary(BaseModel):
    plan_id: str
    course_title: str
    video_id: str
    thumbnail: str
    total_days: int
    total_lessons: int
    completed_lessons: int
    overall_progress: float
    status: str  # "In Progress" | "Completed"
    selected_day: int = 1
    selected_lesson_index: int = 0
    last_playback_position: float = 0.0
    total_duration: float = 0.0
    created_at: Optional[str] = None

class UserCoursesResponse(BaseModel):
    user_id: str
    courses: List[UserCourseSummary] = []

