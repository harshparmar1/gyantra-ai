"use client";

import React, { useState, useEffect, useRef, useCallback } from "react";
import {
  ChevronLeft,
  ChevronRight,
  CheckCircle2,
  Circle,
  Award,
  BookOpen,
  ArrowLeft,
  Save,
  Clock,
  Sparkles,
  FileText,
} from "lucide-react";
import YouTubePlayer from "./YouTubePlayer";
import CourseSidebar from "./CourseSidebar";
import { LearningPlan, DayPlan, LessonItem } from "../types";
import { updateProgress, fetchDashboard } from "../lib/api";

interface StudyDashboardProps {
  plan: LearningPlan;
  userId?: string;
  onBackToInput: () => void;
}

export default function StudyDashboard({ plan, userId = "student_default", onBackToInput }: StudyDashboardProps) {
  const PROGRESS_STORAGE_KEY = `gyantra_progress_${userId}_${plan.plan_id}`;

  // Days state with lesson completions
  const [days, setDays] = useState<DayPlan[]>(plan.days);
  const [selectedDayNumber, setSelectedDayNumber] = useState<number>(
    plan.days.length > 0 ? plan.days[0].day : 1
  );
  const [currentLessonIndex, setCurrentLessonIndex] = useState<number>(0);
  const [currentPlaybackSeconds, setCurrentPlaybackSeconds] = useState<number>(0);
  const [resumePlaybackTime, setResumePlaybackTime] = useState<number | undefined>(undefined);
  const [saveStatus, setSaveStatus] = useState<string>("");

  const latestPlaybackRef = useRef<number>(0);
  const lastPeriodicSaveRef = useRef<number>(0);
  const selectedDayRef = useRef<number>(selectedDayNumber);
  const lessonIndexRef = useRef<number>(currentLessonIndex);
  const daysRef = useRef<DayPlan[]>(days);

  selectedDayRef.current = selectedDayNumber;
  lessonIndexRef.current = currentLessonIndex;
  daysRef.current = days;

  // Helper to persist progress snapshot & updated plan to localStorage
  const saveLocalSnapshot = useCallback(
    (updatedDays: DayPlan[], dayNum: number, idx: number, playbackPos: number) => {
      try {
        const completedKeys: string[] = [];
        const completedSegmentIds: string[] = [];
        updatedDays.forEach((d) => {
          d.lessons.forEach((l, lIdx) => {
            if (l.completed) {
              completedKeys.push(`${d.day}_${lIdx}`);
              if (l.segment_id) completedSegmentIds.push(l.segment_id);
            }
          });
        });

        localStorage.setItem(
          PROGRESS_STORAGE_KEY,
          JSON.stringify({
            selectedDay: dayNum,
            selectedLessonIndex: idx,
            lastPlaybackPosition: playbackPos,
            completedKeys,
            completedSegmentIds,
          })
        );

        localStorage.setItem(
          "gyantra_active_plan",
          JSON.stringify({
            ...plan,
            days: updatedDays,
          })
        );
      } catch (e) {
        console.warn("Could not save local progress snapshot", e);
      }
    },
    [PROGRESS_STORAGE_KEY, plan]
  );

  // Restore saved progress from localStorage + MongoDB Atlas on mount
  useEffect(() => {
    let isMounted = true;

    // 1. Immediate restore from localStorage
    try {
      const localRaw = localStorage.getItem(PROGRESS_STORAGE_KEY);
      if (localRaw) {
        const parsed = JSON.parse(localRaw);
        const completedKeys = new Set<string>(parsed.completedKeys || []);
        const completedSegs = new Set<string>(parsed.completedSegmentIds || []);

        const restoredDays = plan.days.map((d) => ({
          ...d,
          lessons: d.lessons.map((l, idx) => ({
            ...l,
            completed:
              l.completed ||
              completedKeys.has(`${d.day}_${idx}`) ||
              (l.segment_id ? completedSegs.has(l.segment_id) : false),
          })),
        }));

        setDays(restoredDays);
        if (typeof parsed.selectedDay === "number") {
          setSelectedDayNumber(parsed.selectedDay);
        }
        if (typeof parsed.selectedLessonIndex === "number") {
          setCurrentLessonIndex(parsed.selectedLessonIndex);
        }
        if (typeof parsed.lastPlaybackPosition === "number") {
          setResumePlaybackTime(parsed.lastPlaybackPosition);
          latestPlaybackRef.current = parsed.lastPlaybackPosition;
        }
      }
    } catch (e) {
      console.warn("Failed to restore local progress:", e);
    }

    // 2. Sync authoritative state from MongoDB Atlas
    fetchDashboard(plan.plan_id, userId)
      .then((dashboard) => {
        if (!isMounted || !dashboard) return;
        if (dashboard.days && dashboard.days.length > 0) {
          setDays(dashboard.days);
        }
        if (typeof dashboard.selected_day === "number") {
          setSelectedDayNumber(dashboard.selected_day);
        }
        if (typeof dashboard.selected_lesson_index === "number") {
          setCurrentLessonIndex(dashboard.selected_lesson_index);
        }
        if (typeof dashboard.last_playback_position === "number" && dashboard.last_playback_position > 0) {
          setResumePlaybackTime(dashboard.last_playback_position);
          latestPlaybackRef.current = dashboard.last_playback_position;
        }
        if (dashboard.days && dashboard.days.length > 0) {
          saveLocalSnapshot(
            dashboard.days,
            dashboard.selected_day || 1,
            dashboard.selected_lesson_index || 0,
            dashboard.last_playback_position || 0
          );
        }
      })
      .catch(() => {
        // Offline or backend unavailable; localStorage state remains active
      });

    // Save latest playback position before page unload/restart
    const handleBeforeUnload = () => {
      saveLocalSnapshot(
        daysRef.current,
        selectedDayRef.current,
        lessonIndexRef.current,
        latestPlaybackRef.current
      );
    };
    window.addEventListener("beforeunload", handleBeforeUnload);

    return () => {
      isMounted = false;
      window.removeEventListener("beforeunload", handleBeforeUnload);
      saveLocalSnapshot(
        daysRef.current,
        selectedDayRef.current,
        lessonIndexRef.current,
        latestPlaybackRef.current
      );
    };
  }, [plan.plan_id, plan.days, PROGRESS_STORAGE_KEY, saveLocalSnapshot]);

  // Get current active day
  const activeDay = days.find((d) => d.day === selectedDayNumber) || days[0];
  const currentLesson: LessonItem | null =
    activeDay && activeDay.lessons[currentLessonIndex]
      ? activeDay.lessons[currentLessonIndex]
      : activeDay?.lessons[0] || null;

  // Flattened list to allow global Next / Previous across day boundaries
  const flattenedLessons: { lesson: LessonItem; dayNumber: number; indexInDay: number }[] = [];
  days.forEach((d) => {
    d.lessons.forEach((l, idx) => {
      flattenedLessons.push({ lesson: l, dayNumber: d.day, indexInDay: idx });
    });
  });

  const currentFlatIndex = flattenedLessons.findIndex(
    (item) =>
      item.dayNumber === selectedDayNumber &&
      item.indexInDay === currentLessonIndex
  );

  const hasPrevious = currentFlatIndex > 0;
  const hasNext = currentFlatIndex < flattenedLessons.length - 1;

  // Sync progress to MongoDB
  const syncProgress = async (
    lessonToSync: LessonItem,
    dayNum: number,
    idx: number,
    completed: boolean,
    lastPos: number
  ) => {
    try {
      setSaveStatus("Saving progress...");
      await updateProgress({
        user_id: userId,
        plan_id: plan.plan_id,
        day_number: dayNum,
        lesson_index: idx,
        segment_id: lessonToSync.segment_id,
        video_id: lessonToSync.video_id,
        watched_seconds: lessonToSync.duration,
        completed: completed,
        last_playback_position: lastPos,
      });
      setSaveStatus("Saved to Atlas");
      setTimeout(() => setSaveStatus(""), 3000);
    } catch (e) {
      console.error("Progress sync failed:", e);
      setSaveStatus("Offline");
    }
  };

  const handleSelectDay = (dayNumber: number) => {
    setSelectedDayNumber(dayNumber);
    setCurrentLessonIndex(0);
    setResumePlaybackTime(undefined);
    const targetDay = days.find((d) => d.day === dayNumber);
    const firstLesson = targetDay?.lessons[0];
    if (firstLesson) {
      latestPlaybackRef.current = firstLesson.start_time;
      saveLocalSnapshot(days, dayNumber, 0, firstLesson.start_time);
      syncProgress(firstLesson, dayNumber, 0, firstLesson.completed, firstLesson.start_time);
    }
  };

  const handleSelectLesson = (lesson: LessonItem, dayNumber: number, lessonIndex: number) => {
    setSelectedDayNumber(dayNumber);
    setCurrentLessonIndex(lessonIndex);
    setResumePlaybackTime(undefined);
    latestPlaybackRef.current = lesson.start_time;
    saveLocalSnapshot(days, dayNumber, lessonIndex, lesson.start_time);
    syncProgress(lesson, dayNumber, lessonIndex, lesson.completed, lesson.start_time);
  };

  const handleToggleComplete = (lesson: LessonItem, dayNumber: number, lessonIndex: number) => {
    const newCompleted = !lesson.completed;
    const updatedDays = days.map((d) => {
      if (d.day !== dayNumber) return d;
      return {
        ...d,
        lessons: d.lessons.map((l, idx) => {
          if (idx !== lessonIndex) return l;
          return { ...l, completed: newCompleted };
        }),
      };
    });

    setDays(updatedDays);
    const posToSave = latestPlaybackRef.current || lesson.start_time;
    saveLocalSnapshot(updatedDays, dayNumber, lessonIndex, posToSave);
    syncProgress(lesson, dayNumber, lessonIndex, newCompleted, posToSave);
  };

  const handlePreviousLesson = () => {
    if (!hasPrevious) return;
    const prev = flattenedLessons[currentFlatIndex - 1];
    setSelectedDayNumber(prev.dayNumber);
    setCurrentLessonIndex(prev.indexInDay);
    setResumePlaybackTime(undefined);
    latestPlaybackRef.current = prev.lesson.start_time;
    saveLocalSnapshot(days, prev.dayNumber, prev.indexInDay, prev.lesson.start_time);
    syncProgress(prev.lesson, prev.dayNumber, prev.indexInDay, prev.lesson.completed, prev.lesson.start_time);
  };

  const handleNextLesson = () => {
    if (!hasNext) return;
    const next = flattenedLessons[currentFlatIndex + 1];
    setSelectedDayNumber(next.dayNumber);
    setCurrentLessonIndex(next.indexInDay);
    setResumePlaybackTime(undefined);
    latestPlaybackRef.current = next.lesson.start_time;
    saveLocalSnapshot(days, next.dayNumber, next.indexInDay, next.lesson.start_time);
    syncProgress(next.lesson, next.dayNumber, next.indexInDay, next.lesson.completed, next.lesson.start_time);
  };

  const handleLessonEnded = () => {
    // When playback hits end_time, auto-mark completed and persist
    if (currentLesson && !currentLesson.completed) {
      handleToggleComplete(currentLesson, selectedDayNumber, currentLessonIndex);
    } else if (currentLesson) {
      saveLocalSnapshot(days, selectedDayNumber, currentLessonIndex, currentLesson.end_time);
      syncProgress(currentLesson, selectedDayNumber, currentLessonIndex, currentLesson.completed, currentLesson.end_time);
    }
  };

  const handleTimeUpdate = (currentTime: number) => {
    setCurrentPlaybackSeconds(currentTime);
    latestPlaybackRef.current = currentTime;

    // Periodically save playback position every 5 seconds
    const now = Date.now();
    if (currentLesson && now - lastPeriodicSaveRef.current > 5000) {
      lastPeriodicSaveRef.current = now;
      saveLocalSnapshot(daysRef.current, selectedDayRef.current, lessonIndexRef.current, currentTime);
      updateProgress({
        user_id: userId,
        plan_id: plan.plan_id,
        day_number: selectedDayRef.current,
        lesson_index: lessonIndexRef.current,
        segment_id: currentLesson.segment_id,
        video_id: currentLesson.video_id,
        watched_seconds: Math.max(0, currentTime - currentLesson.start_time),
        completed: currentLesson.completed,
        last_playback_position: currentTime,
      }).catch(() => {});
    }
  };

  const formatSeconds = (sec: number) => {
    if (isNaN(sec) || sec < 0) sec = 0;
    const mins = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return `${mins}m ${s > 0 ? `${s}s` : ""}`;
  };

  const formatTimestamp = (sec: number) => {
    if (isNaN(sec) || sec < 0) sec = 0;
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    const s = Math.floor(sec % 60);
    if (h > 0) {
      return `${h.toString().padStart(2, "0")}:${m.toString().padStart(2, "0")}:${s.toString().padStart(2, "0")}`;
    }
    return `${m.toString().padStart(2, "0")}:${s.toString().padStart(2, "0")}`;
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
      {/* Top Navigation Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-slate-800 mb-6">
        <div className="flex items-center gap-3">
          <button
            onClick={onBackToInput}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-xs text-slate-300 hover:text-white border border-slate-800 transition"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>New Course</span>
          </button>
          <div>
            <h1 className="text-base sm:text-lg font-bold text-white line-clamp-1">
              {plan.course_title}
            </h1>
            <p className="text-xs text-slate-400">
              Personalized Plan • {plan.total_days} Study Days • {plan.total_lessons} Lessons
            </p>
          </div>
        </div>

        {/* Cloud sync status indicator */}
        <div className="flex items-center gap-3 text-xs">
          {saveStatus && (
            <span className="flex items-center gap-1.5 px-2.5 py-1 rounded bg-slate-900 text-amber-400 border border-slate-800 animate-pulse">
              <Save className="w-3.5 h-3.5" />
              {saveStatus}
            </span>
          )}
        </div>
      </div>

      {/* Main YouTube-Style Learning Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Main Area: Video Player & Lesson Controls (2 Cols) */}
        <div className="lg:col-span-2 flex flex-col gap-4">
          {currentLesson ? (
            <YouTubePlayer
              key={`${currentLesson.video_id}_${currentLesson.start_time}_${currentLesson.end_time}`}
              videoId={currentLesson.video_id}
              topicTitle={currentLesson.title}
              startTime={currentLesson.start_time}
              endTime={currentLesson.end_time}
              initialStartTime={resumePlaybackTime}
              isCompleted={currentLesson.completed}
              autoPlay={true}
              onTimeUpdate={handleTimeUpdate}
              onLessonEnded={handleLessonEnded}
            />
          ) : (
            <div className="aspect-video bg-slate-900 rounded-2xl flex items-center justify-center text-slate-500">
              No lesson selected
            </div>
          )}

          {/* Lesson Metadata & Control Bar */}
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 shadow-xl">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-800">
              <div>
                <span className="text-[11px] font-bold uppercase tracking-wider text-amber-400 flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5" />
                  Day {selectedDayNumber} • Lesson {currentLessonIndex + 1} of {activeDay?.lessons.length || 0}
                </span>
                <h2 className="text-lg sm:text-xl font-bold text-white mt-1">
                  {currentLesson?.title || "Select a lesson"}
                </h2>

                <div className="flex flex-wrap items-center gap-2 mt-2 text-xs text-slate-400">
                  <span className="font-mono bg-slate-800 px-2 py-0.5 rounded text-amber-300">
                    {formatTimestamp(currentLesson?.start_time || 0)} - {formatTimestamp(currentLesson?.end_time || 0)}
                  </span>
                  <span>•</span>
                  <span>
                    Duration: {formatSeconds(
                      currentLesson?.duration || Math.max(1, Math.round((currentLesson?.end_time || 0) - (currentLesson?.start_time || 0)))
                    )}
                  </span>
                  {currentLesson?.difficulty && (
                    <>
                      <span>•</span>
                      <span className="px-2 py-0.5 rounded-full bg-slate-800 border border-slate-700 text-slate-300">
                        {currentLesson.difficulty}
                      </span>
                    </>
                  )}
                </div>
              </div>

              {/* Completion Toggle Button */}
              {currentLesson && (
                <button
                  type="button"
                  onClick={() =>
                    handleToggleComplete(currentLesson, selectedDayNumber, currentLessonIndex)
                  }
                  className={`flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl font-semibold text-xs transition shadow-md flex-shrink-0 ${
                    currentLesson.completed
                      ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/40 hover:bg-emerald-500/30"
                      : "bg-slate-800 text-slate-200 hover:bg-slate-700 border border-slate-700"
                  }`}
                >
                  {currentLesson.completed ? (
                    <>
                      <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                      <span>Completed</span>
                    </>
                  ) : (
                    <>
                      <Circle className="w-4 h-4 text-slate-400" />
                      <span>Mark as Complete</span>
                    </>
                  )}
                </button>
              )}
            </div>

            {/* Transcript Excerpt & Topic Description (Requirement 6) */}
            {currentLesson && (currentLesson.transcript_excerpt || currentLesson.topic_description) && (
              <div className="py-3 border-b border-slate-800 text-xs">
                <div className="flex items-center gap-1.5 text-slate-400 font-semibold mb-1">
                  <FileText className="w-3.5 h-3.5 text-amber-400" />
                  <span>Topic Context & Notes:</span>
                </div>
                <p className="text-slate-300 leading-relaxed bg-slate-950/60 p-3 rounded-lg border border-slate-800/80 italic">
                  "{currentLesson.transcript_excerpt || currentLesson.topic_description}"
                </p>
              </div>
            )}

            {/* Previous / Next Lesson Navigation Buttons */}
            <div className="pt-4 flex items-center justify-between">
              <button
                onClick={handlePreviousLesson}
                disabled={!hasPrevious}
                className="flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold bg-slate-800/80 hover:bg-slate-800 text-slate-300 hover:text-white border border-slate-700/80 disabled:opacity-30 disabled:cursor-not-allowed transition"
              >
                <ChevronLeft className="w-4 h-4" />
                <span>Previous Lesson</span>
              </button>

              <span className="text-xs text-slate-400 hidden sm:inline">
                Lesson {currentFlatIndex + 1} of {flattenedLessons.length}
              </span>

              <button
                onClick={handleNextLesson}
                disabled={!hasNext}
                className="flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold disabled:opacity-30 disabled:cursor-not-allowed transition shadow-md shadow-amber-500/10"
              >
                <span>Next Lesson</span>
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>

        {/* Right Playlist Sidebar (1 Col) */}
        <div className="lg:col-span-1">
          <CourseSidebar
            courseTitle={plan.course_title}
            days={days}
            selectedDayNumber={selectedDayNumber}
            onSelectDay={handleSelectDay}
            currentLesson={currentLesson}
            onSelectLesson={handleSelectLesson}
            onToggleComplete={handleToggleComplete}
          />
        </div>
      </div>
    </div>
  );
}
