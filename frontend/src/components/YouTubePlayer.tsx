"use client";

import React, { useEffect, useRef, useState, useCallback } from "react";
import {
  Play,
  Pause,
  RotateCcw,
  Volume2,
  VolumeX,
  Maximize,
  Minimize,
  RotateCw,
  Clock,
  CheckCircle2,
  Sparkles,
  ArrowRight,
  Gauge,
  Languages,
  Settings,
} from "lucide-react";

const PLAYBACK_SPEEDS = [0.5, 0.75, 1, 1.25, 1.5, 1.75, 2];
const AUDIO_LANGUAGES = [
  { code: "auto", label: "Auto" },
  { code: "hi", label: "Hindi (HI)" },
  { code: "en", label: "English (EN)" },
];

interface YouTubePlayerProps {
  videoId: string;
  topicTitle: string;
  startTime: number;
  endTime: number;
  initialStartTime?: number;
  autoPlay?: boolean;
  isCompleted?: boolean;
  onTimeUpdate?: (currentTime: number, duration: number) => void;
  onLessonEnded?: () => void;
}

declare global {
  interface Window {
    YT: any;
    onYouTubeIframeAPIReady: () => void;
  }
}

export default function YouTubePlayer({
  videoId,
  topicTitle,
  startTime,
  endTime,
  initialStartTime,
  autoPlay = true,
  isCompleted = false,
  onTimeUpdate,
  onLessonEnded,
}: YouTubePlayerProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const playerIframeWrapperRef = useRef<HTMLDivElement>(null);
  const playerRef = useRef<any>(null);
  const monitorTimerRef = useRef<NodeJS.Timeout | null>(null);
  const isSeekingRef = useRef<boolean>(false);

  const effectiveInitialStart =
    initialStartTime !== undefined &&
    initialStartTime > startTime &&
    initialStartTime < endTime - 2
      ? initialStartTime
      : startTime;

  // Synchronized refs to eliminate stale closure bugs
  const startTimeRef = useRef<number>(startTime);
  const endTimeRef = useRef<number>(endTime);
  const initialStartTimeRef = useRef<number>(effectiveInitialStart);
  const hasResumedRef = useRef<boolean>(false);
  const videoIdRef = useRef<string>(videoId);
  const hasEndedRef = useRef<boolean>(false);
  const onLessonEndedRef = useRef(onLessonEnded);
  const onTimeUpdateRef = useRef(onTimeUpdate);

  // Component States
  const [isPlayerReady, setIsPlayerReady] = useState(false);
  const [isPlaying, setIsPlaying] = useState(false);
  const [isBuffering, setIsBuffering] = useState(false);
  const [currentPlaybackTime, setCurrentPlaybackTime] = useState<number>(startTime);
  const [volume, setVolume] = useState<number>(85);
  const [isMuted, setIsMuted] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [showControls, setShowControls] = useState(true);
  const [playbackRate, setPlaybackRate] = useState<number>(1);
  const [showSpeedMenu, setShowSpeedMenu] = useState<boolean>(false);
  const [audioLang, setAudioLang] = useState<string>("auto");
  const [showLangMenu, setShowLangMenu] = useState<boolean>(false);
  const [showNativeSettings, setShowNativeSettings] = useState<boolean>(false);
  const [shortcutFeedback, setShortcutFeedback] = useState<string | null>(null);
  const playbackRateRef = useRef<number>(1);
  const isPlayingRef = useRef<boolean>(false);
  const speedMenuRef = useRef<HTMLDivElement>(null);
  const langMenuRef = useRef<HTMLDivElement>(null);
  const controlsTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const feedbackTimeoutRef = useRef<NodeJS.Timeout | null>(null);

  // Dynamic Segment Duration
  const segmentDuration = Math.max(1, Math.round(endTime - startTime));
  const segmentElapsed = Math.max(0, Math.min(currentPlaybackTime - startTime, segmentDuration));
  const progressPercent = Math.min(100, Math.max(0, (segmentElapsed / segmentDuration) * 100));

  // Keep refs synchronized on prop changes
  useEffect(() => {
    startTimeRef.current = startTime;
    endTimeRef.current = endTime;
    videoIdRef.current = videoId;
    hasEndedRef.current = false;
    onLessonEndedRef.current = onLessonEnded;
    onTimeUpdateRef.current = onTimeUpdate;
  }, [startTime, endTime, videoId, onLessonEnded, onTimeUpdate]);

  useEffect(() => {
    isPlayingRef.current = isPlaying;
  }, [isPlaying]);

  // Apply async resumed timestamp from localStorage / MongoDB when it arrives
  useEffect(() => {
    if (
      initialStartTime !== undefined &&
      initialStartTime > startTime &&
      initialStartTime < endTime - 2 &&
      !hasResumedRef.current
    ) {
      hasResumedRef.current = true;
      initialStartTimeRef.current = initialStartTime;
      if (playerRef.current && isPlayerReady && typeof playerRef.current.seekTo === "function") {
        playerRef.current.seekTo(initialStartTime, true);
        setCurrentPlaybackTime(initialStartTime);
      }
    }
  }, [initialStartTime, startTime, endTime, isPlayerReady]);

  // Formatter: converts seconds to HH:MM:SS or MM:SS
  const formatTime = (seconds: number) => {
    if (isNaN(seconds) || seconds < 0) seconds = 0;
    const totalSecs = Math.floor(seconds);
    const h = Math.floor(totalSecs / 3600);
    const m = Math.floor((totalSecs % 3600) / 60);
    const s = totalSecs % 60;
    if (h > 0) {
      return `${h.toString().padStart(2, "0")}:${m.toString().padStart(2, "0")}:${s.toString().padStart(2, "0")}`;
    }
    return `${m.toString().padStart(2, "0")}:${s.toString().padStart(2, "0")}`;
  };

  // Formatter: detailed duration e.g. "8 minutes 25 seconds"
  const formatDetailedDuration = (secs: number) => {
    const total = Math.max(1, Math.round(secs));
    const m = Math.floor(total / 60);
    const s = total % 60;
    if (m === 0) return `${s} seconds`;
    if (s === 0) return `${m} ${m === 1 ? "minute" : "minutes"}`;
    return `${m} ${m === 1 ? "minute" : "minutes"} ${s} seconds`;
  };

  // 1. High-frequency boundary enforcement monitor (runs every 60ms)
  const monitorBoundary = useCallback(() => {
    if (!playerRef.current || typeof playerRef.current.getCurrentTime !== "function" || isSeekingRef.current) {
      return;
    }

    try {
      const cur = playerRef.current.getCurrentTime();
      const s = startTimeRef.current;
      const e = endTimeRef.current;
      const segSpan = Math.max(1, e - s);

      setCurrentPlaybackTime(cur);

      if (onTimeUpdateRef.current) {
        onTimeUpdateRef.current(cur, segSpan);
      }

      // Feature 2 Requirement: Automatic pausing at the selected topic's exact end timestamp
      if (e > s && cur >= e) {
        if (!hasEndedRef.current) {
          hasEndedRef.current = true;
          playerRef.current.pauseVideo();
          playerRef.current.seekTo(e, true);
          setIsPlaying(false);
          if (onLessonEndedRef.current) {
            onLessonEndedRef.current();
          }
        }
      } else if (cur < e) {
        // If playing inside valid bounds
        hasEndedRef.current = false;
      }

      // Clamp scrub head: don't allow playback or scrubs before topic start
      if (s > 0 && cur < s - 1.0) {
        playerRef.current.seekTo(s, true);
      }
    } catch (err) {
      // Ignore transient iframe communication errors
    }
  }, []);

  // 2. Initialize YouTube Iframe Player with Hidden Default Controls
  useEffect(() => {
    let isMounted = true;
    const playerTargetId = `gyantra-yt-player-${videoId}`;

    const setupPlayer = () => {
      if (!isMounted || !playerIframeWrapperRef.current) return;

      // Ensure clean target container
      playerIframeWrapperRef.current.innerHTML = `<div id="${playerTargetId}" style="width: 100%; height: 100%;"></div>`;

      playerRef.current = new window.YT.Player(playerTargetId, {
        videoId: videoIdRef.current,
        playerVars: {
          autoplay: autoPlay ? 1 : 0,
          start: Math.floor(initialStartTimeRef.current),
          end: Math.ceil(endTimeRef.current),
          controls: showNativeSettings ? 1 : 0, // Toggleable native controls for YouTube Audio Track gear
          disablekb: 1,          // Disable keyboard scrubbing across full video
          modestbranding: 1,     // Minimal branding
          rel: 0,                // No related videos
          fs: 0,                 // Hide default fullscreen button
          iv_load_policy: 3,     // Hide annotations
          playsinline: 1,
          enablejsapi: 1,
          ...(audioLang !== "auto" ? { hl: audioLang, cc_lang_pref: audioLang } : {}),
          origin: typeof window !== "undefined" ? window.location.origin : undefined,
        },
        events: {
          onReady: (event: any) => {
            if (!isMounted) return;
            setIsPlayerReady(true);
            hasEndedRef.current = false;
            event.target.setVolume(volume);
            if (typeof event.target.setPlaybackRate === "function") {
              event.target.setPlaybackRate(playbackRateRef.current);
            }
            event.target.seekTo(initialStartTimeRef.current, true);
            setCurrentPlaybackTime(initialStartTimeRef.current);
            if (autoPlay) {
              event.target.playVideo();
            }
          },
          onStateChange: (event: any) => {
            if (!isMounted) return;
            // YT.PlayerState: 1: PLAYING, 2: PAUSED, 3: BUFFERING, 0: ENDED
            if (event.data === 1) {
              setIsPlaying(true);
              setIsBuffering(false);
            } else if (event.data === 2) {
              setIsPlaying(false);
              setIsBuffering(false);
            } else if (event.data === 3) {
              setIsBuffering(true);
            } else if (event.data === 0) {
              setIsPlaying(false);
              setIsBuffering(false);
              if (onLessonEndedRef.current) {
                onLessonEndedRef.current();
              }
            }
          },
        },
      });
    };

    if (!window.YT) {
      const tag = document.createElement("script");
      tag.src = "https://www.youtube.com/iframe_api";
      const firstScriptTag = document.getElementsByTagName("script")[0];
      firstScriptTag?.parentNode?.insertBefore(tag, firstScriptTag);

      window.onYouTubeIframeAPIReady = () => {
        if (isMounted) setupPlayer();
      };
    } else {
      setupPlayer();
    }

    // Monitor segment boundary with high-frequency timer
    monitorTimerRef.current = setInterval(monitorBoundary, 60);

    return () => {
      isMounted = false;
      if (monitorTimerRef.current) clearInterval(monitorTimerRef.current);
      if (playerRef.current) {
        try {
          playerRef.current.destroy();
        } catch {}
        playerRef.current = null;
      }
    };
  }, [videoId, autoPlay, monitorBoundary, audioLang, showNativeSettings]);

  // 3. Handle Topic/Segment Switching Immediately
  useEffect(() => {
    if (!playerRef.current || !isPlayerReady) return;

    try {
      hasEndedRef.current = false;
      isSeekingRef.current = false;

      // Load specific segment with startSeconds and endSeconds
      const resumePos = initialStartTimeRef.current;
      playerRef.current.loadVideoById({
        videoId: videoId,
        startSeconds: Math.floor(resumePos),
        endSeconds: Math.ceil(endTime),
      });

      playerRef.current.seekTo(resumePos, true);
      if (typeof playerRef.current.setPlaybackRate === "function") {
        playerRef.current.setPlaybackRate(playbackRateRef.current);
      }
      if (autoPlay) {
        playerRef.current.playVideo();
      }
      setCurrentPlaybackTime(resumePos);
    } catch (e) {
      console.warn("Topic segment switch warning:", e);
    }
  }, [videoId, startTime, endTime, isPlayerReady, autoPlay]);

  // Fullscreen change listener & outside click for speed menu
  useEffect(() => {
    const handleFullscreenChange = () => {
      setIsFullscreen(!!document.fullscreenElement);
    };
    const handleClickOutside = (e: MouseEvent) => {
      if (speedMenuRef.current && !speedMenuRef.current.contains(e.target as Node)) {
        setShowSpeedMenu(false);
      }
      if (langMenuRef.current && !langMenuRef.current.contains(e.target as Node)) {
        setShowLangMenu(false);
      }
    };
    document.addEventListener("fullscreenchange", handleFullscreenChange);
    document.addEventListener("mousedown", handleClickOutside);
    return () => {
      document.removeEventListener("fullscreenchange", handleFullscreenChange);
      document.removeEventListener("mousedown", handleClickOutside);
    };
  }, []);

  // Load persisted playback speed & audio language
  useEffect(() => {
    try {
      const savedRate = localStorage.getItem("gyantra_playback_rate");
      if (savedRate) {
        const parsed = parseFloat(savedRate);
        if (PLAYBACK_SPEEDS.includes(parsed)) {
          setPlaybackRate(parsed);
          playbackRateRef.current = parsed;
          if (playerRef.current && typeof playerRef.current.setPlaybackRate === "function") {
            playerRef.current.setPlaybackRate(parsed);
          }
        }
      }
      const savedLang = localStorage.getItem("gyantra_audio_lang");
      if (savedLang && ["auto", "hi", "en"].includes(savedLang)) {
        setAudioLang(savedLang);
      }
    } catch {}
  }, []);

  const handleAudioLangChange = (langCode: string) => {
    if (playerRef.current && typeof playerRef.current.getCurrentTime === "function") {
      try {
        const cur = playerRef.current.getCurrentTime();
        if (cur >= startTimeRef.current && cur < endTimeRef.current) {
          initialStartTimeRef.current = cur;
        }
      } catch {}
    }
    setAudioLang(langCode);
    setShowLangMenu(false);
    try {
      localStorage.setItem("gyantra_audio_lang", langCode);
    } catch {}
  };

  const handleToggleNativeSettings = () => {
    if (playerRef.current && typeof playerRef.current.getCurrentTime === "function") {
      try {
        const cur = playerRef.current.getCurrentTime();
        if (cur >= startTimeRef.current && cur < endTimeRef.current) {
          initialStartTimeRef.current = cur;
        }
      } catch {}
    }
    setShowNativeSettings((prev) => !prev);
  };

  // Playback Speed Change
  const handlePlaybackRateChange = (rate: number) => {
    setPlaybackRate(rate);
    playbackRateRef.current = rate;
    setShowSpeedMenu(false);
    try {
      localStorage.setItem("gyantra_playback_rate", String(rate));
    } catch {}
    if (!playerRef.current) return;
    try {
      if (typeof playerRef.current.setPlaybackRate === "function") {
        playerRef.current.setPlaybackRate(rate);
      }
    } catch {}
  };

  // Controls auto-hide on inactivity
  const handleMouseMove = () => {
    setShowControls(true);
    if (controlsTimeoutRef.current) clearTimeout(controlsTimeoutRef.current);
    controlsTimeoutRef.current = setTimeout(() => {
      if (isPlaying) setShowControls(false);
    }, 3500);
  };

  // Transient visual feedback for keyboard shortcuts
  const showShortcutFeedback = useCallback((label: string) => {
    setShortcutFeedback(label);
    if (feedbackTimeoutRef.current) clearTimeout(feedbackTimeoutRef.current);
    feedbackTimeoutRef.current = setTimeout(() => {
      setShortcutFeedback(null);
    }, 700);
  }, []);

  // Custom Play / Pause
  const handleTogglePlayPause = useCallback(() => {
    if (!playerRef.current) return;
    try {
      const currentlyPlaying =
        typeof playerRef.current.getPlayerState === "function"
          ? playerRef.current.getPlayerState() === 1
          : isPlayingRef.current;

      if (currentlyPlaying) {
        playerRef.current.pauseVideo();
        setIsPlaying(false);
        isPlayingRef.current = false;
        showShortcutFeedback("Paused");
      } else {
        const cur =
          typeof playerRef.current.getCurrentTime === "function"
            ? playerRef.current.getCurrentTime()
            : startTimeRef.current;
        if (cur >= endTimeRef.current || hasEndedRef.current) {
          hasEndedRef.current = false;
          playerRef.current.seekTo(startTimeRef.current, true);
        }
        playerRef.current.playVideo();
        setIsPlaying(true);
        isPlayingRef.current = true;
        showShortcutFeedback("Playing");
      }
    } catch {}
  }, [showShortcutFeedback]);

  // Custom Replay Segment
  const handleReplaySegment = useCallback(() => {
    if (!playerRef.current) return;
    try {
      hasEndedRef.current = false;
      playerRef.current.seekTo(startTimeRef.current, true);
      playerRef.current.playVideo();
      setIsPlaying(true);
      isPlayingRef.current = true;
      showShortcutFeedback("Replay");
    } catch {}
  }, [showShortcutFeedback]);

  // Custom Segment Seeking (Constrained strictly to [startTime, endTime])
  const handleScrub = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!playerRef.current) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const clickRatio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    const targetSeconds = startTimeRef.current + clickRatio * segmentDuration;

    isSeekingRef.current = true;
    hasEndedRef.current = false;
    setCurrentPlaybackTime(targetSeconds);
    playerRef.current.seekTo(targetSeconds, true);

    setTimeout(() => {
      isSeekingRef.current = false;
      if (autoPlay && !isPlaying) {
        playerRef.current.playVideo();
        setIsPlaying(true);
      }
    }, 150);
  };

  // Skip relative by offset (e.g. -10s or +10s)
  const handleSkip = useCallback((offsetSeconds: number) => {
    if (!playerRef.current) return;
    try {
      const cur =
        typeof playerRef.current.getCurrentTime === "function"
          ? playerRef.current.getCurrentTime()
          : startTimeRef.current;
      const newTarget = Math.max(
        startTimeRef.current,
        Math.min(endTimeRef.current, cur + offsetSeconds)
      );
      isSeekingRef.current = true;
      if (newTarget < endTimeRef.current) {
        hasEndedRef.current = false;
      }
      playerRef.current.seekTo(newTarget, true);
      setCurrentPlaybackTime(newTarget);
      showShortcutFeedback(offsetSeconds > 0 ? `+${offsetSeconds}s` : `${offsetSeconds}s`);
      setTimeout(() => {
        isSeekingRef.current = false;
      }, 150);
    } catch {}
  }, [showShortcutFeedback]);

  // Volume Change
  const handleVolumeChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const val = Number(e.target.value);
    setVolume(val);
    if (!playerRef.current) return;
    try {
      playerRef.current.setVolume(val);
      if (val === 0) {
        playerRef.current.mute();
        setIsMuted(true);
      } else {
        playerRef.current.unMute();
        setIsMuted(false);
      }
    } catch {}
  };

  // Mute Toggle
  const handleToggleMute = useCallback(() => {
    if (!playerRef.current) return;
    try {
      const currentlyMuted =
        typeof playerRef.current.isMuted === "function"
          ? playerRef.current.isMuted()
          : isMuted;
      if (currentlyMuted) {
        playerRef.current.unMute();
        playerRef.current.setVolume(volume > 0 ? volume : 80);
        setIsMuted(false);
        showShortcutFeedback("Unmuted");
      } else {
        playerRef.current.mute();
        setIsMuted(true);
        showShortcutFeedback("Muted");
      }
    } catch {}
  }, [isMuted, volume, showShortcutFeedback]);

  // Fullscreen Toggle
  const handleToggleFullscreen = useCallback(() => {
    if (!containerRef.current) return;
    if (!document.fullscreenElement) {
      containerRef.current.requestFullscreen().catch(() => {});
    } else {
      document.exitFullscreen().catch(() => {});
    }
  }, []);

  // Keep latest keyboard handlers in a ref so useEffect dependency array remains constant ([])
  const keyHandlersRef = useRef({
    handleTogglePlayPause,
    handleSkip,
    handleToggleMute,
    handleToggleFullscreen,
    handleReplaySegment,
  });
  keyHandlersRef.current = {
    handleTogglePlayPause,
    handleSkip,
    handleToggleMute,
    handleToggleFullscreen,
    handleReplaySegment,
  };

  // Keyboard shortcuts: Left (-10s), Right (+10s), Space / K (Play/Pause), M (Mute), F (Fullscreen), R (Replay)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === "INPUT" ||
          target.tagName === "TEXTAREA" ||
          target.tagName === "SELECT" ||
          target.isContentEditable)
      ) {
        return;
      }

      const handlers = keyHandlersRef.current;
      if (e.code === "Space" || e.key === " " || e.key.toLowerCase() === "k") {
        e.preventDefault();
        handlers.handleTogglePlayPause();
      } else if (e.key === "ArrowLeft" || e.key.toLowerCase() === "j") {
        e.preventDefault();
        handlers.handleSkip(-10);
      } else if (e.key === "ArrowRight" || e.key.toLowerCase() === "l") {
        e.preventDefault();
        handlers.handleSkip(10);
      } else if (e.key.toLowerCase() === "m") {
        e.preventDefault();
        handlers.handleToggleMute();
      } else if (e.key.toLowerCase() === "f") {
        e.preventDefault();
        handlers.handleToggleFullscreen();
      } else if (e.key.toLowerCase() === "r") {
        e.preventDefault();
        handlers.handleReplaySegment();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  return (
    <div
      ref={containerRef}
      onMouseMove={handleMouseMove}
      className={`relative flex flex-col w-full bg-black rounded-2xl overflow-hidden border border-slate-800 shadow-2xl group select-none ${
        isFullscreen ? "h-screen w-screen rounded-none" : ""
      }`}
    >
      {/* Top Floating Badge for Topic Title & Timestamps */}
      <div className="absolute top-3 left-3 right-3 z-30 flex items-center justify-between pointer-events-none transition-opacity duration-300">
        <div className="flex items-center gap-2 bg-slate-950/80 backdrop-blur-md px-3 py-1.5 rounded-xl border border-slate-800 shadow-lg pointer-events-auto">
          <span className="w-2 h-2 rounded-full bg-amber-400 animate-pulse" />
          <span className="text-xs font-bold text-white line-clamp-1">{topicTitle}</span>
          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-amber-300 border border-slate-700">
            {formatTime(startTime)} → {formatTime(endTime)}
          </span>
        </div>

        {isCompleted && (
          <div className="flex items-center gap-1 text-[11px] font-bold text-emerald-400 bg-emerald-500/10 backdrop-blur-md px-2.5 py-1 rounded-xl border border-emerald-500/30 shadow pointer-events-auto">
            <CheckCircle2 className="w-3.5 h-3.5" />
            <span>Completed</span>
          </div>
        )}
      </div>

      {/* 16:9 Video Player Viewport */}
      <div
        className={`relative w-full ${isFullscreen ? "h-full" : "aspect-video"} bg-black flex items-center justify-center overflow-hidden`}
        onClick={showNativeSettings ? undefined : handleTogglePlayPause}
      >
        {/* Mount container for YouTube IFrame */}
        <div
          ref={playerIframeWrapperRef}
          className={`w-full h-full ${showNativeSettings ? "pointer-events-auto" : "pointer-events-none"}`}
        />

        {/* Buffering indicator */}
        {isBuffering && (
          <div className="absolute inset-0 flex items-center justify-center bg-black/40 backdrop-blur-[1px] z-20 pointer-events-none">
            <div className="w-10 h-10 border-4 border-amber-400 border-t-transparent rounded-full animate-spin" />
          </div>
        )}

        {/* Keyboard Shortcut Feedback Pill */}
        {shortcutFeedback && (
          <div className="absolute inset-0 flex items-center justify-center z-30 pointer-events-none">
            <div className="px-4 py-2 rounded-xl bg-slate-950/85 border border-amber-500/40 text-amber-300 font-mono text-sm font-bold shadow-2xl backdrop-blur-md">
              {shortcutFeedback}
            </div>
          </div>
        )}

        {/* Loading placeholder before iframe initializes */}
        {!isPlayerReady && (
          <div className="absolute inset-0 flex flex-col items-center justify-center bg-slate-950 text-slate-400 gap-3 z-20 pointer-events-none">
            <div className="w-8 h-8 border-3 border-amber-400 border-t-transparent rounded-full animate-spin" />
            <p className="text-xs font-medium">Loading YouTube Topic Segment...</p>
          </div>
        )}

        {/* Segment Finished Overlay: Prompts Replay */}
        {hasEndedRef.current && (
          <div
            className="absolute inset-0 bg-slate-950/85 backdrop-blur-sm z-25 flex flex-col items-center justify-center text-center p-6 gap-3"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="w-12 h-12 rounded-full bg-emerald-500/20 text-emerald-400 flex items-center justify-center border border-emerald-500/30 mb-1">
              <CheckCircle2 className="w-6 h-6" />
            </div>
            <h4 className="text-base font-bold text-white">Segment Finished!</h4>
            <p className="text-xs text-slate-400 max-w-sm">
              You watched the complete topic: <span className="text-slate-200 font-semibold">{topicTitle}</span>
            </p>
            <button
              onClick={handleReplaySegment}
              className="mt-2 flex items-center gap-2 px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-bold text-xs transition shadow-lg shadow-amber-500/20"
            >
              <RotateCcw className="w-4 h-4" />
              <span>Replay Topic</span>
            </button>
          </div>
        )}
      </div>

      {/* CUSTOM SEGMENT CONTROLS (Requirement 3) */}
      <div
        className={`bg-slate-950/95 border-t border-slate-800 p-3 flex flex-col gap-2.5 transition-opacity duration-200 ${
          showControls ? "opacity-100" : "opacity-90"
        }`}
      >
        {/* Custom Segment-Specific Scrubber (0% = topic start, 100% = topic end) */}
        <div
          onClick={handleScrub}
          className="relative w-full h-3 flex items-center cursor-pointer group/scrubber"
          title={`Seek within topic (${formatTime(startTime)} - ${formatTime(endTime)})`}
        >
          {/* Background track */}
          <div className="w-full h-1.5 bg-slate-800 group-hover/scrubber:h-2 rounded-full overflow-hidden transition-all relative">
            {/* Played segment fill */}
            <div
              className="h-full bg-gradient-to-r from-amber-500 to-amber-300 transition-all duration-75"
              style={{ width: `${progressPercent}%` }}
            />
          </div>

          {/* Scrubber Knob */}
          <div
            className="absolute w-3.5 h-3.5 bg-amber-400 rounded-full shadow-md -translate-x-1/2 scale-0 group-hover/scrubber:scale-100 transition-transform"
            style={{ left: `${progressPercent}%` }}
          />
        </div>

        {/* Controls Toolbar: Play/Pause, Replay, Time, Volume, Fullscreen */}
        <div className="flex items-center justify-between text-xs text-slate-300">
          {/* Left: Playback buttons & timestamps */}
          <div className="flex items-center gap-3">
            {/* Play / Pause Button */}
            <button
              onClick={handleTogglePlayPause}
              className="w-8 h-8 rounded-lg bg-slate-900 hover:bg-slate-800 flex items-center justify-center text-white border border-slate-800 transition"
              title={isPlaying ? "Pause" : "Play Segment"}
            >
              {isPlaying ? (
                <Pause className="w-4 h-4 text-amber-400" />
              ) : (
                <Play className="w-4 h-4 text-amber-400 fill-current ml-0.5" />
              )}
            </button>

            {/* Replay Segment Button */}
            <button
              onClick={handleReplaySegment}
              className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-white border border-slate-800 transition text-xs"
              title="Replay from topic start"
            >
              <RotateCcw className="w-3.5 h-3.5 text-amber-400" />
              <span className="hidden sm:inline">Replay</span>
            </button>

            {/* Skip -10s */}
            <button
              onClick={() => handleSkip(-10)}
              className="p-1.5 rounded hover:bg-slate-800 text-slate-400 hover:text-white text-[11px] font-mono hidden sm:inline"
              title="Back 10s"
            >
              -10s
            </button>

            {/* Skip +10s */}
            <button
              onClick={() => handleSkip(10)}
              className="p-1.5 rounded hover:bg-slate-800 text-slate-400 hover:text-white text-[11px] font-mono hidden sm:inline"
              title="Forward 10s"
            >
              +10s
            </button>

            {/* Relative Segment Time Display (e.g. 02:15 / 08:25) */}
            <div className="flex items-center gap-1.5 font-mono text-xs">
              <span className="text-white font-semibold">{formatTime(segmentElapsed)}</span>
              <span className="text-slate-600">/</span>
              <span className="text-slate-400">{formatTime(segmentDuration)}</span>
            </div>

            {/* Actual YouTube Timestamp Hint */}
            <span className="text-[11px] text-slate-500 font-mono hidden md:inline">
              ({formatTime(currentPlaybackTime)} on YouTube)
            </span>
          </div>

          {/* Right: Topic Duration, Volume & Fullscreen */}
          <div className="flex items-center gap-4">
            {/* Dynamic Calculated Duration */}
            <div className="hidden lg:flex items-center gap-1 text-[11px] text-amber-300/90 bg-amber-500/10 px-2 py-0.5 rounded border border-amber-500/20">
              <Clock className="w-3 h-3 text-amber-400" />
              <span>Duration: {formatDetailedDuration(segmentDuration)}</span>
            </div>

            {/* Audio Language Preference (hl) */}
            <div ref={langMenuRef} className="relative">
              <button
                onClick={() => setShowLangMenu((prev) => !prev)}
                className="flex items-center gap-1 px-2 py-1 rounded-lg bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-white border border-slate-800 transition font-mono text-[11px]"
                title="Player Language / Audio Preference"
              >
                <Languages className="w-3.5 h-3.5 text-amber-400" />
                <span className="uppercase">{audioLang}</span>
              </button>

              {showLangMenu && (
                <div className="absolute bottom-full right-0 mb-2 w-32 bg-slate-900 border border-slate-700 rounded-xl shadow-xl py-1 z-50 overflow-hidden">
                  <div className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500 border-b border-slate-800">
                    Language
                  </div>
                  {AUDIO_LANGUAGES.map((lang) => (
                    <button
                      key={lang.code}
                      onClick={() => handleAudioLangChange(lang.code)}
                      className={`w-full text-left px-3 py-1.5 text-xs flex items-center justify-between transition ${
                        audioLang === lang.code
                          ? "bg-amber-500/15 text-amber-400 font-bold"
                          : "text-slate-300 hover:bg-slate-800 hover:text-white"
                      }`}
                    >
                      <span>{lang.label}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Toggle Native YouTube Settings Gear (for multi-audio track switching) */}
            <button
              onClick={handleToggleNativeSettings}
              className={`flex items-center gap-1 px-2 py-1 rounded-lg border transition text-[11px] ${
                showNativeSettings
                  ? "bg-amber-500/20 text-amber-300 border-amber-500/40"
                  : "bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-white border-slate-800"
              }`}
              title="Show YouTube's native gear menu to switch Audio Track (e.g. Hindi / English)"
            >
              <Settings className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Audio Track</span>
            </button>

            {/* Playback Speed Control */}
            <div ref={speedMenuRef} className="relative">
              <button
                onClick={() => setShowSpeedMenu((prev) => !prev)}
                className="flex items-center gap-1 px-2 py-1 rounded-lg bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-white border border-slate-800 transition font-mono text-[11px]"
                title="Playback Speed"
              >
                <Gauge className="w-3.5 h-3.5 text-amber-400" />
                <span>{playbackRate}x</span>
              </button>

              {showSpeedMenu && (
                <div className="absolute bottom-full right-0 mb-2 w-28 bg-slate-900 border border-slate-700 rounded-xl shadow-xl py-1 z-50 overflow-hidden">
                  <div className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500 border-b border-slate-800">
                    Speed
                  </div>
                  {PLAYBACK_SPEEDS.map((rate) => (
                    <button
                      key={rate}
                      onClick={() => handlePlaybackRateChange(rate)}
                      className={`w-full text-left px-3 py-1.5 text-xs font-mono flex items-center justify-between transition ${
                        playbackRate === rate
                          ? "bg-amber-500/15 text-amber-400 font-bold"
                          : "text-slate-300 hover:bg-slate-800 hover:text-white"
                      }`}
                    >
                      <span>{rate}x</span>
                      {rate === 1 && <span className="text-[10px] text-slate-500 font-sans">Normal</span>}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Volume Control */}
            <div className="flex items-center gap-1.5">
              <button
                onClick={handleToggleMute}
                className="p-1 text-slate-400 hover:text-white transition"
                title={isMuted ? "Unmute" : "Mute"}
              >
                {isMuted || volume === 0 ? (
                  <VolumeX className="w-4 h-4 text-rose-400" />
                ) : (
                  <Volume2 className="w-4 h-4 text-slate-300" />
                )}
              </button>
              <input
                type="range"
                min="0"
                max="100"
                value={isMuted ? 0 : volume}
                onChange={handleVolumeChange}
                className="w-16 h-1 bg-slate-800 rounded-lg appearance-none cursor-pointer accent-amber-400"
                title={`Volume: ${isMuted ? 0 : volume}%`}
              />
            </div>

            {/* Fullscreen Toggle */}
            <button
              onClick={handleToggleFullscreen}
              className="p-1.5 text-slate-400 hover:text-white hover:bg-slate-900 rounded-lg transition"
              title={isFullscreen ? "Exit Fullscreen" : "Fullscreen"}
            >
              {isFullscreen ? <Minimize className="w-4 h-4" /> : <Maximize className="w-4 h-4" />}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
