"use client";

import React, { useState } from "react";
import {
  Search,
  Video,
  PlayCircle,
  Clock,
  Layers,
  Sparkles,
  AlertCircle,
  CheckCircle2,
  FileText,
  Upload,
} from "lucide-react";
import {
  validateYouTubeUrl,
  fetchVideoInfo,
  fetchPlaylistInfo,
  extractTranscript,
  uploadTranscript,
  generateLearningPlan,
} from "../lib/api";
import { VideoInfo, PlaylistInfo, LearningPlan } from "../types";

interface Props {
  userId?: string;
  onPlanGenerated: (plan: LearningPlan) => void;
}

export default function YouTubeInputForm({ userId = "student_default", onPlanGenerated }: Props) {
  const [url, setUrl] = useState("");
  const [isValidating, setIsValidating] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  const [videoInfo, setVideoInfo] = useState<VideoInfo | null>(null);
  const [playlistInfo, setPlaylistInfo] = useState<PlaylistInfo | null>(null);

  // Transcript state
  const [transcriptAvailable, setTranscriptAvailable] = useState<boolean | null>(null);
  const [transcriptMessage, setTranscriptMessage] = useState<string>("");
  const [showManualUpload, setShowManualUpload] = useState(false);
  const [manualText, setManualText] = useState("");
  const [isUploadingTranscript, setIsUploadingTranscript] = useState(false);

  // Learning Plan preferences
  const [studyTimePerDay, setStudyTimePerDay] = useState<number>(45);
  const [studyDays, setStudyDays] = useState<number>(3);
  const [learningLevel, setLearningLevel] = useState<string>("Beginner");
  const [learningPace, setLearningPace] = useState<string>("Moderate");

  const [isGeneratingPlan, setIsGeneratingPlan] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string>("");

  const handleFetchMetadata = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!url.trim()) return;

    setIsValidating(true);
    setValidationError(null);
    setVideoInfo(null);
    setPlaylistInfo(null);
    setTranscriptAvailable(null);
    setShowManualUpload(false);
    setStatusMessage("Validating URL and fetching details...");

    try {
      const valRes = await validateYouTubeUrl(url);
      if (!valRes.valid) {
        setValidationError(valRes.error || "Invalid YouTube URL.");
        setIsValidating(false);
        setStatusMessage("");
        return;
      }

      // If it's a playlist
      if (valRes.url_type === "playlist" && valRes.playlist_id) {
        setStatusMessage("Fetching playlist curriculum...");
        const pInfo = await fetchPlaylistInfo(valRes.playlist_id);
        setPlaylistInfo(pInfo);
        // Also fetch first video details for preview
        if (pInfo.items.length > 0) {
          const firstVid = await fetchVideoInfo(pInfo.items[0].video_id);
          setVideoInfo(firstVid);
          await checkCaptions(pInfo.items[0].video_id, (firstVid.chapters?.length || 0) >= 2);
        }
      } else if (valRes.video_id) {
        setStatusMessage("Fetching video metadata and duration...");
        const vInfo = await fetchVideoInfo(valRes.video_id);
        setVideoInfo(vInfo);
        await checkCaptions(valRes.video_id, (vInfo.chapters?.length || 0) >= 2);
      }
    } catch (err: any) {
      setValidationError(err.message || "Failed to retrieve YouTube details.");
    } finally {
      setIsValidating(false);
      setStatusMessage("");
    }
  };

  const checkCaptions = async (videoId: string, hasChapters = false) => {
    try {
      const transRes = await extractTranscript(videoId);
      setTranscriptAvailable(transRes.available);
      if (!transRes.available && hasChapters) {
        setTranscriptMessage("Using detected YouTube chapters for topic segmentation (manual transcript optional).");
        setShowManualUpload(false);
      } else {
        setTranscriptMessage(transRes.message || "");
        if (!transRes.available) {
          setShowManualUpload(true);
        }
      }
    } catch {
      setTranscriptAvailable(false);
      if (hasChapters) {
        setTranscriptMessage("Using detected YouTube chapters for topic segmentation (manual transcript optional).");
        setShowManualUpload(false);
      } else {
        setTranscriptMessage("Captions unavailable. You can paste a manual transcript below.");
        setShowManualUpload(true);
      }
    }
  };

  const handleManualUpload = async () => {
    if (!videoInfo || !manualText.trim()) return;
    setIsUploadingTranscript(true);
    try {
      await uploadTranscript(videoInfo.video_id, manualText);
      setTranscriptAvailable(true);
      setTranscriptMessage("Manual transcript successfully attached!");
      setShowManualUpload(false);
    } catch (err: any) {
      alert("Error uploading transcript: " + err.message);
    } finally {
      setIsUploadingTranscript(false);
    }
  };

  const handleGeneratePlan = async () => {
    if (!videoInfo) return;

    setIsGeneratingPlan(true);
    setStatusMessage("AI is evaluating topic boundaries and structuring your day-wise plan...");

    try {
      const totalPlaylistDuration = playlistInfo
        ? playlistInfo.items.reduce((acc, curr) => acc + (curr.duration || 0), 0)
        : 0;

      const plan = await generateLearningPlan({
        video_id: videoInfo.video_id,
        video_title: playlistInfo ? playlistInfo.title : videoInfo.title,
        video_duration: (playlistInfo && totalPlaylistDuration > 0) ? totalPlaylistDuration : (videoInfo.duration || 1800),
        daily_study_time_minutes: studyTimePerDay,
        study_days: studyDays,
        learning_level: learningLevel,
        pace: learningPace,
        user_id: userId,
        playlist_id: playlistInfo ? playlistInfo.playlist_id : undefined,
        playlist_title: playlistInfo ? playlistInfo.title : undefined,
      });

      onPlanGenerated(plan);
    } catch (err: any) {
      setValidationError("Failed to generate plan: " + (err.message || "Unknown error"));
    } finally {
      setIsGeneratingPlan(false);
      setStatusMessage("");
    }
  };

  const formatSeconds = (sec: number) => {
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    const s = sec % 60;
    if (h > 0) return `${h}h ${m}m`;
    return `${m}m ${s}s`;
  };

  return (
    <div className="max-w-4xl mx-auto py-10 px-4">
      {/* Title & Introduction */}
      <div className="text-center mb-8">
        <h1 className="text-4xl font-extrabold tracking-tight text-white sm:text-5xl">
          Learn Smarter with <span className="text-transparent bg-clip-text bg-gradient-to-r from-amber-400 via-rose-400 to-amber-200">Gyantra</span>
        </h1>
        <p className="mt-3 text-slate-400 text-sm sm:text-base max-w-2xl mx-auto">
          Paste any YouTube tutorial or course URL. Our AI analyzes real transcript topic boundaries to engineer a personalized, day-by-day learning curriculum.
        </p>
      </div>

      {/* URL Input Form */}
      <form onSubmit={handleFetchMetadata} className="relative mb-6">
        <div className="flex flex-col sm:flex-row gap-3 p-2 rounded-2xl bg-slate-900 border border-slate-800 shadow-2xl focus-within:border-amber-500/60 transition-all">
          <div className="relative flex-1 flex items-center pl-3">
            <Video className="w-5 h-5 text-rose-500 flex-shrink-0 mr-3" />
            <input
              type="text"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="Paste YouTube video or playlist URL (e.g. https://www.youtube.com/watch?v=...)"
              className="w-full bg-transparent text-white placeholder-slate-500 text-sm focus:outline-none py-2"
              required
            />
          </div>
          <button
            type="submit"
            disabled={isValidating || !url.trim()}
            className="flex items-center justify-center gap-2 px-6 py-3 rounded-xl font-medium text-sm text-slate-950 bg-gradient-to-r from-amber-400 to-amber-500 hover:from-amber-300 hover:to-amber-400 active:scale-[0.98] transition-all disabled:opacity-50 disabled:cursor-not-allowed shadow-md shadow-amber-500/20"
          >
            {isValidating ? (
              <>
                <div className="w-4 h-4 border-2 border-slate-900 border-t-transparent rounded-full animate-spin" />
                <span>Checking...</span>
              </>
            ) : (
              <>
                <Search className="w-4 h-4" />
                <span>Inspect Video</span>
              </>
            )}
          </button>
        </div>
      </form>

      {/* Error Banner */}
      {validationError && (
        <div className="mb-6 p-4 rounded-xl bg-rose-950/40 border border-rose-800/80 text-rose-300 flex items-start gap-3">
          <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5 text-rose-400" />
          <div className="text-sm">
            <p className="font-semibold">Validation Issue</p>
            <p className="text-rose-300/90">{validationError}</p>
          </div>
        </div>
      )}

      {/* Status Notice */}
      {statusMessage && (
        <div className="mb-6 p-3 rounded-xl bg-slate-900/90 border border-slate-800 text-amber-300 flex items-center gap-3 text-sm animate-pulse">
          <Sparkles className="w-4 h-4 text-amber-400" />
          <span>{statusMessage}</span>
        </div>
      )}

      {/* Video & Playlist Preview Card (FEATURE 1 REQUIREMENT) */}
      {videoInfo && (
        <div className="bg-slate-900/90 border border-slate-800 rounded-2xl overflow-hidden shadow-xl mb-8">
          <div className="p-6">
            <div className="flex items-center justify-between pb-4 border-b border-slate-800 mb-6">
              <span className="text-xs uppercase font-bold tracking-wider text-amber-400 flex items-center gap-2">
                <PlayCircle className="w-4 h-4" />
                Verified Video Preview
              </span>
              {playlistInfo && (
                <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-indigo-500/10 text-indigo-400 border border-indigo-500/30 flex items-center gap-1.5">
                  <Layers className="w-3.5 h-3.5" />
                  Playlist: {playlistInfo.item_count} items
                </span>
              )}
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              {/* Thumbnail */}
              <div className="relative rounded-xl overflow-hidden aspect-video bg-black/60 border border-slate-800 shadow-md">
                <img
                  src={videoInfo.thumbnail}
                  alt={videoInfo.title}
                  className="w-full h-full object-cover"
                />
                {videoInfo.duration > 0 && (
                  <span className="absolute bottom-2 right-2 bg-black/85 text-white font-mono text-xs px-2 py-0.5 rounded shadow">
                    {formatSeconds(videoInfo.duration)}
                  </span>
                )}
              </div>

              {/* Video Info Details */}
              <div className="md:col-span-2 flex flex-col justify-between">
                <div>
                  <h3 className="text-lg font-bold text-white line-clamp-2 leading-snug">
                    {videoInfo.title}
                  </h3>
                  <p className="text-xs text-slate-400 mt-1 flex items-center gap-2">
                    <span className="font-medium text-slate-300">{videoInfo.channel_name}</span>
                    {videoInfo.duration > 0 && (
                      <>
                        <span>•</span>
                        <span className="flex items-center gap-1">
                          <Clock className="w-3 h-3" />
                          {formatSeconds(videoInfo.duration)}
                        </span>
                      </>
                    )}
                  </p>

                  {/* Caption & Transcript Status */}
                  <div className="mt-4 flex flex-wrap items-center gap-2">
                    {videoInfo.chapters && videoInfo.chapters.length > 0 && (
                      <span className="text-xs font-medium px-2.5 py-1 rounded-md bg-indigo-500/10 text-indigo-400 border border-indigo-500/30 flex items-center gap-1.5">
                        <Sparkles className="w-3.5 h-3.5" />
                        {videoInfo.chapters.length} Content Chapters Detected
                      </span>
                    )}

                    {transcriptAvailable === true ? (
                      <span className="text-xs font-medium px-2.5 py-1 rounded-md bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 flex items-center gap-1.5">
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        Timestamps & Captions Available
                      </span>
                    ) : transcriptAvailable === false ? (
                      <span className="text-xs font-medium px-2.5 py-1 rounded-md bg-amber-500/10 text-amber-400 border border-amber-500/30 flex items-center gap-1.5">
                        <AlertCircle className="w-3.5 h-3.5" />
                        No Auto-Captions (Manual Available)
                      </span>
                    ) : null}

                    {transcriptMessage && (
                      <span className="text-xs text-slate-400">{transcriptMessage}</span>
                    )}
                  </div>
                </div>

                {/* Manual upload toggle */}
                <div className="mt-4 pt-3 border-t border-slate-800/80 flex items-center justify-between text-xs">
                  <button
                    type="button"
                    onClick={() => setShowManualUpload(!showManualUpload)}
                    className="text-amber-400 hover:text-amber-300 underline flex items-center gap-1"
                  >
                    <FileText className="w-3.5 h-3.5" />
                    {showManualUpload ? "Hide manual transcript input" : "Provide manual transcript / notes"}
                  </button>
                </div>
              </div>
            </div>

            {/* Manual Transcript Input Section */}
            {showManualUpload && (
              <div className="mt-6 p-4 rounded-xl bg-slate-950/80 border border-slate-800">
                <label className="block text-xs font-semibold text-slate-300 mb-2">
                  Paste Transcript or Timestamps (SRT, VTT, or plain notes with timestamps like [05:20]):
                </label>
                <textarea
                  value={manualText}
                  onChange={(e) => setManualText(e.target.value)}
                  placeholder="00:00:10 --> 00:00:30 Intro to lesson&#10;00:00:30 --> 00:05:00 Setup..."
                  rows={4}
                  className="w-full bg-slate-900 border border-slate-700 rounded-lg p-3 text-xs text-slate-200 placeholder-slate-600 focus:outline-none focus:border-amber-500 font-mono"
                />
                <div className="mt-3 flex justify-end">
                  <button
                    type="button"
                    onClick={handleManualUpload}
                    disabled={isUploadingTranscript || !manualText.trim()}
                    className="flex items-center gap-2 px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-white transition disabled:opacity-50"
                  >
                    <Upload className="w-3.5 h-3.5" />
                    {isUploadingTranscript ? "Processing..." : "Save Manual Transcript"}
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* FEATURE 4: Student Preferences Form */}
          <div className="bg-slate-950/60 p-6 border-t border-slate-800">
            <h4 className="text-sm font-bold text-white mb-4 flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-amber-400" />
              Configure Your Learning Plan (Feature 4)
            </h4>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
              {/* Daily study time */}
              <div>
                <label className="block text-xs text-slate-400 mb-1.5">Study Time / Day</label>
                <select
                  value={studyTimePerDay}
                  onChange={(e) => setStudyTimePerDay(Number(e.target.value))}
                  className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-amber-500"
                >
                  <option value={15}>15 minutes (Quick)</option>
                  <option value={30}>30 minutes (Standard)</option>
                  <option value={45}>45 minutes (Recommended)</option>
                  <option value={60}>60 minutes (Deep Focus)</option>
                  <option value={90}>90 minutes (Sprint)</option>
                </select>
              </div>

              {/* Number of study days */}
              <div>
                <label className="block text-xs text-slate-400 mb-1.5">Study Days</label>
                <select
                  value={studyDays}
                  onChange={(e) => setStudyDays(Number(e.target.value))}
                  className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-amber-500"
                >
                  <option value={2}>2 Days</option>
                  <option value={3}>3 Days</option>
                  <option value={5}>5 Days</option>
                  <option value={7}>7 Days (1 Week)</option>
                  <option value={10}>10 Days</option>
                </select>
              </div>

              {/* Learning level */}
              <div>
                <label className="block text-xs text-slate-400 mb-1.5">Learning Level</label>
                <select
                  value={learningLevel}
                  onChange={(e) => setLearningLevel(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-amber-500"
                >
                  <option value="Beginner">Beginner (Foundations)</option>
                  <option value="Intermediate">Intermediate (Practitioner)</option>
                  <option value="Advanced">Advanced (Expert)</option>
                </select>
              </div>

              {/* Learning pace */}
              <div>
                <label className="block text-xs text-slate-400 mb-1.5">Pace Preference</label>
                <select
                  value={learningPace}
                  onChange={(e) => setLearningPace(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-amber-500"
                >
                  <option value="Relaxed">Relaxed (Gradual)</option>
                  <option value="Moderate">Moderate (Balanced)</option>
                  <option value="Intensive">Intensive (Accelerated)</option>
                </select>
              </div>
            </div>

            {/* Action Button */}
            <button
              onClick={handleGeneratePlan}
              disabled={isGeneratingPlan}
              className="w-full py-3.5 px-6 rounded-xl font-bold text-sm text-slate-950 bg-gradient-to-r from-amber-400 via-amber-300 to-amber-500 hover:from-amber-300 hover:to-amber-400 active:scale-[0.99] transition-all flex items-center justify-center gap-2 shadow-lg shadow-amber-500/20 disabled:opacity-50"
            >
              {isGeneratingPlan ? (
                <>
                  <div className="w-5 h-5 border-2 border-slate-900 border-t-transparent rounded-full animate-spin" />
                  <span>Synthesizing Day-Wise Curriculum...</span>
                </>
              ) : (
                <>
                  <Sparkles className="w-5 h-5" />
                  <span>Generate AI Day-Wise Learning Plan</span>
                </>
              )}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
