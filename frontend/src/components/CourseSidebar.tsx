"use client";

import React from "react";
import { CheckCircle, Circle, Play, Clock, Calendar, Sparkles } from "lucide-react";
import { DayPlan, LessonItem } from "../types";

interface CourseSidebarProps {
  courseTitle: string;
  days: DayPlan[];
  selectedDayNumber: number;
  onSelectDay: (dayNumber: number) => void;
  currentLesson: LessonItem | null;
  onSelectLesson: (lesson: LessonItem, dayNumber: number, lessonIndex: number) => void;
  onToggleComplete: (lesson: LessonItem, dayNumber: number, lessonIndex: number) => void;
}

export default function CourseSidebar({
  courseTitle,
  days,
  selectedDayNumber,
  onSelectDay,
  currentLesson,
  onSelectLesson,
  onToggleComplete,
}: CourseSidebarProps) {
  // Compute overall stats
  const totalLessons = days.reduce((sum, d) => sum + d.lessons.length, 0);
  const completedLessons = days.reduce(
    (sum, d) => sum + d.lessons.filter((l) => l.completed).length,
    0
  );
  const overallPercentage = totalLessons > 0 ? Math.round((completedLessons / totalLessons) * 100) : 0;

  // Selected Day Plan
  const activeDayPlan = days.find((d) => d.day === selectedDayNumber) || days[0];

  const formatSeconds = (sec: number) => {
    if (isNaN(sec) || sec < 0) sec = 0;
    const mins = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    if (mins >= 60) {
      const h = Math.floor(mins / 60);
      const remM = mins % 60;
      return `${h}h ${remM}m`;
    }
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
    <div className="flex flex-col h-full bg-slate-900 border border-slate-800 rounded-2xl overflow-hidden shadow-2xl">
      {/* Sidebar Header */}
      <div className="p-4 bg-slate-950/90 border-b border-slate-800">
        <div className="flex items-center gap-2 mb-1">
          <span className="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded bg-amber-500/10 text-amber-400 border border-amber-500/20">
            Course Syllabus
          </span>
          <span className="text-xs text-slate-400">
            {completedLessons} / {totalLessons} Lessons
          </span>
        </div>
        <h2 className="text-sm font-bold text-white line-clamp-1">{courseTitle}</h2>

        {/* Progress Bar */}
        <div className="mt-3">
          <div className="flex justify-between text-[11px] text-slate-400 mb-1">
            <span>Overall Progress</span>
            <span className="font-semibold text-emerald-400">{overallPercentage}%</span>
          </div>
          <div className="w-full h-2 bg-slate-800 rounded-full overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-amber-500 to-emerald-500 transition-all duration-300"
              style={{ width: `${overallPercentage}%` }}
            />
          </div>
        </div>
      </div>

      {/* Day 1, Day 2, Day 3 Tabs (Requirement 4) */}
      <div className="flex border-b border-slate-800 bg-slate-950/60 overflow-x-auto no-scrollbar">
        {days.map((day) => {
          const isSelected = day.day === selectedDayNumber;
          const dayCompleted = day.lessons.length > 0 && day.lessons.every((l) => l.completed);

          return (
            <button
              key={day.day}
              onClick={() => onSelectDay(day.day)}
              className={`flex-1 min-w-[85px] py-2.5 px-3 text-xs font-semibold flex flex-col items-center gap-1 border-b-2 transition-all ${
                isSelected
                  ? "border-amber-400 text-amber-400 bg-amber-500/15"
                  : "border-transparent text-slate-400 hover:text-slate-200 hover:bg-slate-800/40"
              }`}
            >
              <div className="flex items-center gap-1">
                <Calendar className="w-3.5 h-3.5" />
                <span>Day {day.day}</span>
                {dayCompleted && (
                  <CheckCircle className="w-3 h-3 text-emerald-400 ml-0.5" />
                )}
              </div>
              <span className="text-[10px] text-slate-500 font-normal">
                {day.lessons.length} {day.lessons.length === 1 ? "lesson" : "lessons"}
              </span>
            </button>
          );
        })}
      </div>

      {/* Active Day Title & Overview Banner */}
      {activeDayPlan && (
        <div className="px-4 py-2.5 bg-slate-950/40 border-b border-slate-800/80 text-xs text-slate-300 font-medium flex items-center justify-between">
          <span className="font-semibold text-white line-clamp-1">{activeDayPlan.title}</span>
          <span className="text-amber-400 text-[11px] font-mono bg-slate-900 px-2 py-0.5 rounded border border-slate-800 flex-shrink-0">
            {formatSeconds(activeDayPlan.lessons.reduce((s, l) => s + l.duration, 0))}
          </span>
        </div>
      )}

      {/* Scrollable Lesson List */}
      <div className="flex-1 overflow-y-auto p-2.5 space-y-2 max-h-[520px] lg:max-h-[620px]">
        {activeDayPlan && activeDayPlan.lessons.length > 0 ? (
          activeDayPlan.lessons.map((lesson, idx) => {
            const isCurrent =
              currentLesson?.segment_id === lesson.segment_id ||
              (currentLesson?.title === lesson.title &&
                currentLesson?.start_time === lesson.start_time);

            const dynamicDuration = lesson.duration || Math.max(1, Math.round(lesson.end_time - lesson.start_time));
            const thumbUrl = lesson.thumbnail || `https://img.youtube.com/vi/${lesson.video_id}/mqdefault.jpg`;

            return (
              <div
                key={lesson.segment_id || idx}
                className={`group relative p-2.5 rounded-xl border transition-all cursor-pointer flex items-center gap-3 ${
                  isCurrent
                    ? "bg-amber-500/15 border-amber-500/70 shadow-lg shadow-amber-500/10 text-white ring-1 ring-amber-500/30"
                    : "bg-slate-900/70 hover:bg-slate-800/80 border-slate-800/90 text-slate-300 hover:border-slate-700"
                }`}
                onClick={() => onSelectLesson(lesson, activeDayPlan.day, idx)}
              >
                {/* Lesson Thumbnail with Duration Overlay */}
                <div className="relative w-20 h-13 rounded-lg overflow-hidden bg-black flex-shrink-0 border border-slate-800 shadow">
                  <img
                    src={thumbUrl}
                    alt={lesson.title}
                    className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-200"
                    loading="lazy"
                  />
                  {/* Playing Overlay or Duration Badge */}
                  {isCurrent ? (
                    <div className="absolute inset-0 bg-amber-500/30 backdrop-blur-[1px] flex items-center justify-center">
                      <div className="w-6 h-6 rounded-full bg-amber-400 text-slate-950 flex items-center justify-center shadow">
                        <Play className="w-3 h-3 fill-current ml-0.5" />
                      </div>
                    </div>
                  ) : (
                    <span className="absolute bottom-1 right-1 bg-black/85 text-white font-mono text-[9px] px-1 py-0.2 rounded">
                      {formatSeconds(dynamicDuration)}
                    </span>
                  )}
                </div>

                {/* Lesson Details */}
                <div className="flex-1 min-w-0">
                  <p
                    className={`text-xs font-semibold leading-snug line-clamp-2 ${
                      isCurrent ? "text-amber-300 font-bold" : "group-hover:text-white"
                    }`}
                  >
                    {lesson.title}
                  </p>

                  <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[11px] text-slate-400">
                    <span className="font-mono bg-slate-800 px-1.5 py-0.5 rounded text-amber-300/90 text-[10px]">
                      {formatTimestamp(lesson.start_time)} - {formatTimestamp(lesson.end_time)}
                    </span>
                    <span>•</span>
                    <span className="flex items-center gap-0.5 text-slate-400 text-[10px]">
                      <Clock className="w-3 h-3" />
                      {formatSeconds(dynamicDuration)}
                    </span>
                  </div>
                </div>

                {/* Completion Checkmark Toggle */}
                <button
                  type="button"
                  title={lesson.completed ? "Mark incomplete" : "Mark as completed"}
                  onClick={(e) => {
                    e.stopPropagation();
                    onToggleComplete(lesson, activeDayPlan.day, idx);
                  }}
                  className="p-1.5 rounded-lg hover:bg-slate-800 text-slate-500 hover:text-emerald-400 transition flex-shrink-0"
                >
                  {lesson.completed ? (
                    <CheckCircle className="w-5 h-5 text-emerald-400 fill-emerald-400/20" />
                  ) : (
                    <Circle className="w-5 h-5 text-slate-600 hover:text-slate-400" />
                  )}
                </button>
              </div>
            );
          })
        ) : (
          <div className="text-center py-8 text-xs text-slate-500">
            No lessons scheduled for this day.
          </div>
        )}
      </div>
    </div>
  );
}
