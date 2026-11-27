"use client";

import React from "react";
import { Sparkles, BookOpen, Plus, LogOut, User } from "lucide-react";
import { UserInfo } from "../types";

interface NavbarProps {
  user?: UserInfo | null;
  activeView?: "input" | "courses" | "study";
  onReset?: () => void;
  onShowCourses?: () => void;
  onLogout?: () => void;
}

export default function Navbar({
  user,
  activeView,
  onReset,
  onShowCourses,
  onLogout,
}: NavbarProps) {
  return (
    <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur-md sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        <div
          className="flex items-center gap-3 cursor-pointer group"
          onClick={onReset}
        >
          <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-amber-500 to-rose-600 flex items-center justify-center shadow-lg shadow-rose-950/40">
            <Sparkles className="w-5 h-5 text-white animate-pulse" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xl font-black tracking-tight text-white group-hover:text-amber-400 transition-colors">
                GYANTRA
              </span>
              <span className="text-[10px] uppercase font-bold tracking-widest px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-400 border border-amber-500/20">
                AI Engine
              </span>
            </div>
            <p className="text-xs text-slate-400 hidden sm:block">YouTube Learning Planner</p>
          </div>
        </div>

        {user ? (
          <div className="flex items-center gap-2 sm:gap-3 text-xs">
            <button
              onClick={onShowCourses}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border transition font-semibold ${
                activeView === "courses"
                  ? "bg-amber-500/15 text-amber-400 border-amber-500/40"
                  : "bg-slate-800/80 hover:bg-slate-800 text-slate-300 border-slate-700/60"
              }`}
            >
              <BookOpen className="w-3.5 h-3.5" />
              <span>My Courses</span>
            </button>

            <button
              onClick={onReset}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border transition font-semibold ${
                activeView === "input"
                  ? "bg-amber-500 text-slate-950 border-amber-500"
                  : "bg-slate-800/80 hover:bg-slate-800 text-slate-300 border-slate-700/60"
              }`}
            >
              <Plus className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">New Course</span>
            </button>

            <div className="hidden md:flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-950 border border-slate-800 text-slate-300">
              <User className="w-3.5 h-3.5 text-amber-400" />
              <span className="font-medium max-w-[120px] truncate">{user.name}</span>
            </div>

            <button
              onClick={onLogout}
              className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-rose-500/10 hover:bg-rose-500/20 text-rose-300 border border-rose-500/30 transition"
              title="Sign Out"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Logout</span>
            </button>
          </div>
        ) : (
          <div className="flex items-center gap-3 text-xs">
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-800/80 border border-slate-700/60 text-slate-300">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping" />
              <span>MongoDB Connected</span>
            </div>
          </div>
        )}
      </div>
    </header>
  );
}
