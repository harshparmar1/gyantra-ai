"use client";

import React, { useState, useEffect } from "react";
import Navbar from "../components/Navbar";
import YouTubeInputForm from "../components/YouTubeInputForm";
import StudyDashboard from "../components/StudyDashboard";
import { LearningPlan } from "../types";

export default function Home() {
  const [activePlan, setActivePlan] = useState<LearningPlan | null>(null);

  // Load last plan from localStorage if available for quick restore
  useEffect(() => {
    try {
      const saved = localStorage.getItem("gyantra_active_plan");
      if (saved) {
        setActivePlan(JSON.parse(saved));
      }
    } catch (e) {
      console.warn("Could not parse saved plan from localStorage", e);
    }
  }, []);

  const handlePlanGenerated = (plan: LearningPlan) => {
    setActivePlan(plan);
    try {
      localStorage.setItem("gyantra_active_plan", JSON.stringify(plan));
    } catch {}
  };

  const handleReset = () => {
    setActivePlan(null);
    try {
      localStorage.removeItem("gyantra_active_plan");
    } catch {}
  };

  return (
    <div className="min-h-screen bg-slate-950 flex flex-col">
      <Navbar onReset={handleReset} />

      <main className="flex-1">
        {!activePlan ? (
          <YouTubeInputForm onPlanGenerated={handlePlanGenerated} />
        ) : (
          <StudyDashboard plan={activePlan} onBackToInput={handleReset} />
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
