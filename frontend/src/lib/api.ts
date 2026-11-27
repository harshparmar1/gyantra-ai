import {
  VideoInfo,
  PlaylistInfo,
  TranscriptResponse,
  LearningPlan,
  StudentProgress,
  TranscriptSegment,
  AuthResponse,
  UserCourseSummary,
} from "../types";

const rawApiUrl = (process.env.NEXT_PUBLIC_API_URL || "").trim().replace(/\/+$/, "");
const API_BASE = rawApiUrl
  ? rawApiUrl.startsWith("http://") || rawApiUrl.startsWith("https://")
    ? rawApiUrl
    : `https://${rawApiUrl}`
  : process.env.NODE_ENV === "development"
  ? "http://localhost:8000"
  : "";

export async function validateYouTubeUrl(url: string) {
  const res = await fetch(`${API_BASE}/api/youtube/validate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
  if (!res.ok) throw new Error("Validation request failed");
  return res.json();
}

export async function fetchVideoInfo(urlOrId: string): Promise<VideoInfo> {
  const res = await fetch(`${API_BASE}/api/youtube/video-info`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url_or_id: urlOrId }),
  });
  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.detail || "Failed to fetch video details");
  }
  return res.json();
}

export async function fetchPlaylistInfo(urlOrId: string): Promise<PlaylistInfo> {
  const res = await fetch(`${API_BASE}/api/youtube/playlist-info`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url_or_id: urlOrId }),
  });
  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.detail || "Failed to fetch playlist details");
  }
  return res.json();
}

export async function extractTranscript(videoId: string): Promise<TranscriptResponse> {
  const res = await fetch(`${API_BASE}/api/transcripts/extract`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ video_id: videoId }),
  });
  if (!res.ok) {
    throw new Error("Transcript extraction failed");
  }
  return res.json();
}

export async function uploadTranscript(
  videoId: string,
  rawText?: string,
  segments?: TranscriptSegment[]
) {
  const res = await fetch(`${API_BASE}/api/transcripts/upload`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ video_id: videoId, raw_text: rawText, segments }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to upload manual transcript");
  }
  return res.json();
}

export async function generateLearningPlan(payload: {
  video_id: string;
  video_title: string;
  video_duration: number;
  daily_study_time_minutes: number;
  study_days: number;
  learning_level: string;
  pace: string;
  user_id?: string;
  playlist_id?: string;
  playlist_title?: string;
}): Promise<LearningPlan> {
  const res = await fetch(`${API_BASE}/api/ai/generate-plan`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Failed to generate AI plan");
  }
  return res.json();
}

export async function updateProgress(payload: {
  user_id: string;
  plan_id: string;
  day_number: number;
  lesson_index: number;
  segment_id?: string;
  video_id: string;
  watched_seconds: number;
  completed: boolean;
  last_playback_position: number;
}) {
  const res = await fetch(`${API_BASE}/api/progress/update`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Failed to update progress");
  return res.json();
}

export async function fetchDashboard(planId: string, userId = "student_default"): Promise<StudentProgress> {
  const res = await fetch(`${API_BASE}/api/progress/dashboard?plan_id=${planId}&user_id=${userId}`);
  if (!res.ok) throw new Error("Failed to load student progress dashboard");
  return res.json();
}

export async function fetchUserCourses(userId: string): Promise<{ user_id: string; courses: UserCourseSummary[] }> {
  const res = await fetch(`${API_BASE}/api/progress/courses?user_id=${encodeURIComponent(userId)}`);
  if (!res.ok) throw new Error("Failed to load courses");
  return res.json();
}

export async function sendRegisterOtp(email: string, name?: string): Promise<{ success: boolean; message: string }> {
  const res = await fetch(`${API_BASE}/api/auth/send-register-otp`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, name }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "Failed to send OTP");
  return data;
}

export async function verifyRegisterOtp(email: string, otp: string): Promise<{ success: boolean; message: string }> {
  const res = await fetch(`${API_BASE}/api/auth/verify-register-otp`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, otp }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "OTP verification failed");
  return data;
}

export async function registerUser(payload: { name: string; email: string; password: string; otp: string }): Promise<AuthResponse> {
  const res = await fetch(`${API_BASE}/api/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "Registration failed");
  return data;
}

export async function loginUser(payload: { email: string; password: string }): Promise<AuthResponse> {
  const res = await fetch(`${API_BASE}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "Login failed");
  return data;
}

export async function forgotPassword(email: string): Promise<{ success: boolean; message: string }> {
  const res = await fetch(`${API_BASE}/api/auth/forgot-password`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "Failed to send OTP");
  return data;
}

export async function verifyResetOtp(email: string, otp: string): Promise<{ success: boolean; message: string }> {
  const res = await fetch(`${API_BASE}/api/auth/verify-otp`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, otp }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "OTP verification failed");
  return data;
}

export async function resetPassword(payload: {
  email: string;
  otp: string;
  new_password: string;
}): Promise<{ success: boolean; message: string }> {
  const res = await fetch(`${API_BASE}/api/auth/reset-password`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "Password reset failed");
  return data;
}

