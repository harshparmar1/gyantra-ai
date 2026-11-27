"use client";

import React, { useState, useEffect } from "react";
import Navbar from "../components/Navbar";
import YouTubeInputForm from "../components/YouTubeInputForm";
import StudyDashboard from "../components/StudyDashboard";
import AuthPage from "../components/AuthPage";
import MyCoursesView from "../components/MyCoursesView";
import { LearningPlan, UserInfo } from "../types";

export default function Home() {
  const [user, setUser] = useState<UserInfo | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [activePlan, setActivePlan] = useState<LearningPlan | null>(null);
  const [activeView, setActiveView] = useState<"input" | "courses" | "study">("input");

  useEffect(() => {
    try {
      const savedUser = localStorage.getItem("gyantra_user");
      if (savedUser) {
        setUser(JSON.parse(savedUser));
      }
      const savedPlan = localStorage.getItem("gyantra_active_plan");
      if (savedPlan) {
        setActivePlan(JSON.parse(savedPlan));
        setActiveView("study");
      }
    } catch (e) {
      console.warn("Could not restore session from localStorage", e);
    } finally {
      setAuthChecked(true);
    }
  }, []);

  const handleAuthSuccess = (loggedInUser: UserInfo, token: string) => {
    setUser(loggedInUser);
    try {
      localStorage.setItem("gyantra_user", JSON.stringify(loggedInUser));
      localStorage.setItem("gyantra_token", token);
    } catch {}
    setActiveView("courses");
  };

  const handleLogout = () => {
    setUser(null);
    setActivePlan(null);
    setActiveView("input");
    try {
      localStorage.removeItem("gyantra_user");
      localStorage.removeItem("gyantra_token");
      localStorage.removeItem("gyantra_active_plan");
    } catch {}
  };

  const handlePlanGenerated = (plan: LearningPlan) => {
    setActivePlan(plan);
    setActiveView("study");
    try {
      localStorage.setItem("gyantra_active_plan", JSON.stringify(plan));
    } catch {}
  };

  const handleReset = () => {
    setActivePlan(null);
    setActiveView("input");
    try {
      localStorage.removeItem("gyantra_active_plan");
    } catch {}
  };

  const handleShowCourses = () => {
    setActiveView("courses");
  };

  return (
    <div className="min-h-screen bg-slate-950 flex flex-col">
      <Navbar
        user={user}
        activeView={activeView}
        onReset={handleReset}
        onShowCourses={handleShowCourses}
        onLogout={handleLogout}
      />

      <main className="flex-1">
        {!authChecked ? (
          <div className="py-20 text-center text-xs text-slate-500">Loading Gyantra...</div>
        ) : !user ? (
          <AuthPage onAuthSuccess={handleAuthSuccess} />
        ) : activeView === "courses" ? (
          <MyCoursesView
            userId={user.user_id}
            onOpenCourse={handlePlanGenerated}
            onNewCourse={handleReset}
          />
        ) : activeView === "study" && activePlan ? (
          <StudyDashboard
            plan={activePlan}
            userId={user.user_id}
            onBackToInput={handleShowCourses}
          />
        ) : (
          <YouTubeInputForm
            userId={user.user_id}
            onPlanGenerated={handlePlanGenerated}
          />
        )}
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-900 bg-slate-950 py-6 text-center text-xs text-slate-500">
        <div className="max-w-7xl mx-auto px-4 flex flex-col sm:flex-row items-center justify-between gap-3">
          <p>© 2026 Gyantra. AI-Powered YouTube Learning Planner.</p>
          <p className="text-slate-600">
            MongoDB Atlas • Mistral AI Engine • YouTube IFrame API
          </p>
        </div>
      </footer>
    </div>
  );
}
