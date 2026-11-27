export interface VideoInfo {
  video_id: string;
  title: string;
  thumbnail: string;
  channel_name: string;
  duration: number; // in seconds
  description?: string;
  view_count?: number;
  chapters?: any[];
}

export interface PlaylistItem {
  video_id: string;
  title: string;
  thumbnail: string;
  duration: number;
  position: number;
}

export interface PlaylistInfo {
  playlist_id: string;
  title: string;
  channel_name: string;
  item_count: number;
  items: PlaylistItem[];
}

export interface TranscriptSegment {
  text: string;
  start: number;
  duration: number;
}

export interface TranscriptResponse {
  video_id: string;
  available: boolean;
  segments: TranscriptSegment[];
  language: string;
  is_generated: boolean;
  source: string;
  total_duration: number;
  message?: string;
}

export interface LessonItem {
  title: string;
  video_id: string;
  start_time: number;
  end_time: number;
  duration: number;
  completed: boolean;
  segment_id?: string;
  topic_title?: string;
  topic_description?: string;
  start_time_seconds?: number;
  end_time_seconds?: number;
  duration_seconds?: number;
  transcript_excerpt?: string;
  thumbnail?: string;
  subtopics?: string[];
  difficulty?: string;
  course_id?: string;
  day_number?: number;
  completion_status?: boolean;
}

export interface DayPlan {
  day: number;
  title: string;
  lessons: LessonItem[];
}

export interface LearningPlan {
  plan_id: string;
  course_title: string;
  total_days: number;
  total_lessons: number;
  total_duration: number;
  days: DayPlan[];
}

export interface StudentProgress {
  plan_id: string;
  course_title: string;
  user_id: string;
  overall_progress: number;
  completed_lessons: number;
  total_lessons: number;
  selected_day: number;
  selected_lesson_index: number;
  last_video_id?: string;
  last_playback_position: number;
  days: DayPlan[];
}

export interface UserInfo {
  user_id: string;
  name: string;
  email: string;
}

export interface AuthResponse {
  success: boolean;
  token: string;
  user: UserInfo;
  message: string;
}

export interface UserCourseSummary {
  plan_id: string;
  course_title: string;
  video_id: string;
  thumbnail: string;
  total_days: number;
  total_lessons: number;
  completed_lessons: number;
  overall_progress: number;
  status: "In Progress" | "Completed";
  selected_day: number;
  selected_lesson_index: number;
  last_playback_position: number;
  total_duration: number;
  created_at?: string;
}

