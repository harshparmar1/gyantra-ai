"use client";

import React, { useEffect, useState } from "react";
import {
  BookOpen,
  CheckCircle2,
  Clock,
  Play,
  Plus,
  Sparkles,
  RefreshCw,
} from "lucide-react";
import { fetchUserCourses, fetchDashboard } from "../lib/api";
import { LearningPlan, UserCourseSummary } from "../types";

interface MyCoursesViewProps {
  userId: string;
  onOpenCourse: (plan: LearningPlan) => void;
  onNewCourse: () => void;
}

export default function MyCoursesView({
  userId,
  onOpenCourse,
  onNewCourse,
}: MyCoursesViewProps) {
  const [courses, setCourses] = useState<UserCourseSummary[]>([]);
  const [filter, setFilter] = useState<"all" | "in_progress" | "completed">("all");
  const [loading, setLoading] = useState(true);
  const [openingId, setOpeningId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadCourses = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchUserCourses(userId);
      setCourses(res.courses || []);
    } catch (err: any) {
      setError(err.message || "Failed to load your courses.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCourses();
  }, [userId]);

  const handleResumeCourse = async (course: UserCourseSummary) => {
    setOpeningId(course.plan_id);
    try {
      const dash = await fetchDashboard(course.plan_id, userId);
      onOpenCourse({
        plan_id: dash.plan_id,
        course_title: dash.course_title,
        total_days: dash.days.length,
        total_lessons: dash.total_lessons,
        total_duration: course.total_duration,
        days: dash.days,
      });
    } catch (err: any) {
      alert(err.message || "Could not open course.");
    } finally {
      setOpeningId(null);
    }
  };

  const inProgressCount = courses.filter((c) => c.status === "In Progress").length;
  const completedCount = courses.filter((c) => c.status === "Completed").length;

  const filteredCourses = courses.filter((c) => {
    if (filter === "in_progress") return c.status === "In Progress";
    if (filter === "completed") return c.status === "Completed";
    return true;
  });

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
        <div>
          <h1 className="text-2xl font-extrabold text-white flex items-center gap-2">
            <BookOpen className="w-6 h-6 text-amber-400" />
            <span>My Courses</span>
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Track your ongoing and completed YouTube learning plans.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={loadCourses}
            className="px-3 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-slate-300 border border-slate-800 text-xs flex items-center gap-1.5 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>
          <button
            onClick={onNewCourse}
            className="px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs flex items-center gap-1.5 transition"
          >
            <Plus className="w-4 h-4" />
            <span>New Course</span>
          </button>
        </div>
      </div>

      {/* Summary Stats */}
      <div className="grid grid-cols-3 gap-4 mb-6">
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4">
          <p className="text-xs text-slate-400">Total Courses</p>
          <p className="text-2xl font-black text-white mt-1">{courses.length}</p>
        </div>
        <div className="bg-slate-900 border border-amber-500/20 rounded-2xl p-4">
          <p className="text-xs text-amber-400">In Progress</p>
          <p className="text-2xl font-black text-amber-300 mt-1">{inProgressCount}</p>
        </div>
        <div className="bg-slate-900 border border-emerald-500/20 rounded-2xl p-4">
          <p className="text-xs text-emerald-400">Completed</p>
          <p className="text-2xl font-black text-emerald-300 mt-1">{completedCount}</p>
        </div>
      </div>

      {/* Filter Tabs */}
      <div className="flex items-center gap-2 mb-6">
        {[
          { key: "all", label: `All (${courses.length})` },
          { key: "in_progress", label: `In Progress (${inProgressCount})` },
          { key: "completed", label: `Completed (${completedCount})` },
        ].map((tab) => (
          <button
            key={tab.key}
            onClick={() => setFilter(tab.key as any)}
            className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition border ${
              filter === tab.key
                ? "bg-amber-500/15 text-amber-400 border-amber-500/40"
                : "bg-slate-900 text-slate-400 border-slate-800 hover:text-white"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {error && (
        <div className="mb-6 p-4 rounded-xl bg-rose-950/60 border border-rose-500/40 text-rose-300 text-xs">
          {error}
        </div>
      )}

      {/* Course Grid */}
      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {[1, 2, 3].map((n) => (
            <div key={n} className="h-64 bg-slate-900/60 border border-slate-800 rounded-2xl animate-pulse" />
          ))}
        </div>
      ) : filteredCourses.length === 0 ? (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-10 text-center">
          <Sparkles className="w-8 h-8 text-amber-400 mx-auto mb-3" />
          <h3 className="text-base font-bold text-white">No courses found</h3>
          <p className="text-xs text-slate-400 mt-1 mb-4">
            {filter === "all"
              ? "Paste a YouTube video or playlist to generate your first AI learning plan."
              : `You don't have any ${filter === "completed" ? "completed" : "in-progress"} courses yet.`}
          </p>
          <button
            onClick={onNewCourse}
            className="px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs"
          >
            Create Learning Plan
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {filteredCourses.map((course) => {
            const isDone = course.status === "Completed";
            return (
              <div
                key={course.plan_id}
                className="bg-slate-900 border border-slate-800 rounded-2xl overflow-hidden flex flex-col justify-between shadow-xl hover:border-slate-700 transition"
              >
                <div>
                  <div className="relative aspect-video bg-black">
                    {course.thumbnail && (
                      <img
                        src={course.thumbnail}
                        alt={course.course_title}
                        className="w-full h-full object-cover"
                      />
                    )}
                    <span
                      className={`absolute top-2.5 right-2.5 px-2.5 py-1 rounded-full text-[11px] font-bold flex items-center gap-1 backdrop-blur-md border ${
                        isDone
                          ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/40"
                          : "bg-amber-500/20 text-amber-300 border-amber-500/40"
                      }`}
                    >
                      {isDone ? (
                        <CheckCircle2 className="w-3.5 h-3.5" />
                      ) : (
                        <Clock className="w-3.5 h-3.5" />
                      )}
                      <span>{course.status}</span>
                    </span>
                  </div>

                  <div className="p-4">
                    <h3 className="text-sm font-bold text-white line-clamp-2 leading-snug">
                      {course.course_title}
                    </h3>
                    <p className="text-[11px] text-slate-400 mt-1.5">
                      {course.completed_lessons} / {course.total_lessons} lessons • {course.total_days} days
                    </p>

                    {/* Progress bar */}
                    <div className="mt-3">
                      <div className="flex items-center justify-between text-[11px] mb-1">
                        <span className="text-slate-400">Progress</span>
                        <span className={`font-bold ${isDone ? "text-emerald-400" : "text-amber-400"}`}>
                          {course.overall_progress}%
                        </span>
                      </div>
                      <div className="w-full h-2 bg-slate-800 rounded-full overflow-hidden">
                        <div
                          className={`h-full transition-all ${
                            isDone ? "bg-emerald-500" : "bg-amber-500"
                          }`}
                          style={{ width: `${Math.min(100, course.overall_progress)}%` }}
                        />
                      </div>
                    </div>
                  </div>
                </div>

                <div className="p-4 pt-0">
                  <button
                    onClick={() => handleResumeCourse(course)}
                    disabled={openingId === course.plan_id}
                    className={`w-full py-2.5 rounded-xl font-bold text-xs flex items-center justify-center gap-1.5 transition ${
                      isDone
                        ? "bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-300 border border-emerald-500/30"
                        : "bg-amber-500 hover:bg-amber-400 text-slate-950"
                    }`}
                  >
                    <Play className="w-3.5 h-3.5 fill-current" />
                    <span>
                      {openingId === course.plan_id
                        ? "Loading..."
                        : isDone
                        ? "Review Course"
                        : "Resume Learning"}
                    </span>
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
