import json
import logging
import httpx
from typing import List, Dict, Any, Optional
from app.core.config import settings
from app.core.database import get_db
from app.models.schemas import TopicBoundary, AIAnalyzeResponse

logger = logging.getLogger(__name__)

# List of strictly verified free / accessible models
FREE_MISTRAL_MODELS = [
    "ministral-8b-latest",
    "ministral-3b-latest",
    "codestral-latest",
    "mistral-small-latest",
    "open-mistral-7b"
]

FREE_GROQ_MODELS = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
    "allam-2-7b",
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant"
]

FREE_OPENROUTER_MODELS = [
    "liquid/lfm-3-1.7b:free",
    "liquid/lfm-2.5-2.6b:free",
    "nvidia/nemotron-3.5-lightning:free",
    "meta-llama/llama-3.3-70b-instruct:free",
    "google/gemini-2.0-flash-exp:free"
]

class AIService:
    @staticmethod
    def _clean_json_response(content: str) -> str:
        """Removes markdown code fences and cleans json."""
        content = content.strip()
        if content.startswith("```json"):
            content = content[7:]
        elif content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        return content.strip()

    @staticmethod
    def _split_long_topic_by_transcript(
        topic_title: str,
        start_time: float,
        end_time: float,
        transcript_chunks: List[Dict[str, Any]],
        video_id: str = "",
        max_duration: float = 1200.0  # 20 minutes max per Level 2 topic
    ) -> List[TopicBoundary]:
        """
        Dynamically decomposes an excessively long topic (e.g. 1 hour, 8 hours)
        into individual, teachable Level 2 topics using transcript semantic boundaries.
        Guarantees that no lesson spans several hours.
        """
        # Find matching transcript chunks within [start_time, end_time]
        matching = [
            c for c in transcript_chunks
            if (c["start_time"] >= start_time and c["start_time"] < end_time) or
               (c["end_time"] > start_time and c["end_time"] <= end_time)
        ]

        total_dur = end_time - start_time
        if not matching or total_dur <= max_duration:
            dur = round(total_dur, 2)
            excerpt = matching[0]["text"][:220] if matching else f"Key instruction on {topic_title}"
            return [TopicBoundary(
                topic_id=f"topic_{int(start_time)}",
                title=topic_title,
                subtopics=[topic_title],
                start_time=round(start_time, 2),
                end_time=round(end_time, 2),
                duration=dur,
                difficulty="Intermediate",
                description=f"Detailed study on {topic_title}",
                transcript_excerpt=excerpt,
                video_id=video_id
            )]

        # Group matching chunks into semantic segments of 300s to 900s (5-15 mins)
        segmented_topics: List[TopicBoundary] = []
        curr_sub_chunks: List[Dict[str, Any]] = []
        curr_start = start_time
        target_chunk_span = min(max_duration, max(360.0, total_dur / max(2, int(total_dur // 600.0))))

        for c in matching:
            curr_sub_chunks.append(c)
            span = c["end_time"] - curr_start
            
            # Check for topic transition cue words in this chunk's text
            text_lower = c["text"].lower()
            cue_detected = any(cue in text_lower for cue in [
                "now let's", "next we", "in this section", "let's look at", 
                "moving on", "chapter", "let's build", "first we", "second,", 
                "now that we", "let's talk about", "another important", "finally"
            ])

            if (span >= target_chunk_span) or (span >= 300.0 and cue_detected):
                sub_end = min(end_time, float(c["end_time"]))
                sub_dur = round(sub_end - curr_start, 2)
                
                # Derive title from the first sentence or prominent phrase
                first_text = curr_sub_chunks[0]["text"].strip()
                sentences = [s.strip() for s in first_text.split(".") if len(s.strip()) > 8]
                sub_title = sentences[0][:50] if sentences else f"{topic_title} Part {len(segmented_topics) + 1}"
                
                # Level 3 subtopics from key sentences across these chunks
                subtopics_list = []
                for sc in curr_sub_chunks[:3]:
                    for st in sc["text"].split("."):
                        cleaned_st = st.strip()
                        if 10 < len(cleaned_st) < 60 and cleaned_st not in subtopics_list:
                            subtopics_list.append(cleaned_st)
                if not subtopics_list:
                    subtopics_list = [sub_title]

                excerpt = " ".join([sc["text"] for sc in curr_sub_chunks[:2]])[:220] + "..."

                segmented_topics.append(TopicBoundary(
                    topic_id=f"topic_{int(curr_start)}",
                    title=f"{topic_title}: {sub_title}" if ":" not in sub_title else sub_title,
                    subtopics=subtopics_list[:4],
                    start_time=round(curr_start, 2),
                    end_time=round(sub_end, 2),
                    duration=sub_dur,
                    difficulty="Beginner" if len(segmented_topics) == 0 else "Intermediate",
                    description=f"Detailed instruction covering {sub_title}",
                    transcript_excerpt=excerpt,
                    video_id=video_id
                ))

                curr_start = sub_end
                curr_sub_chunks = []

        # Flush any remaining chunks
        if curr_sub_chunks or curr_start < end_time:
            final_end = end_time
            final_dur = round(final_end - curr_start, 2)
            if final_dur >= 30.0:
                first_text = curr_sub_chunks[0]["text"].strip() if curr_sub_chunks else topic_title
                sentences = [s.strip() for s in first_text.split(".") if len(s.strip()) > 8]
                sub_title = sentences[0][:50] if sentences else f"{topic_title} Conclusion"
                excerpt = " ".join([sc["text"] for sc in curr_sub_chunks])[:220] if curr_sub_chunks else f"Summary of {topic_title}"

                segmented_topics.append(TopicBoundary(
                    topic_id=f"topic_{int(curr_start)}",
                    title=f"{topic_title}: {sub_title}" if ":" not in sub_title else sub_title,
                    subtopics=[sub_title],
                    start_time=round(curr_start, 2),
                    end_time=round(final_end, 2),
                    duration=final_dur,
                    difficulty="Advanced",
                    description=f"Concluding segment on {topic_title}",
                    transcript_excerpt=excerpt,
                    video_id=video_id
                ))
            elif segmented_topics:
                # Merge small remainder into last topic
                last = segmented_topics[-1]
                last.end_time = round(end_time, 2)
                last.duration = round(last.end_time - last.start_time, 2)

        return segmented_topics if segmented_topics else [
            TopicBoundary(
                topic_id=f"topic_{int(start_time)}",
                title=topic_title,
                subtopics=[topic_title],
                start_time=round(start_time, 2),
                end_time=round(end_time, 2),
                duration=round(end_time - start_time, 2),
                difficulty="Intermediate",
                description=f"Comprehensive section covering {topic_title}",
                transcript_excerpt=matching[0]["text"][:220] if matching else "",
                video_id=video_id
            )
        ]

    @staticmethod
    async def call_mistral(prompt: str, system_prompt: str) -> Optional[str]:
        api_key = settings.MISTRAL_API_KEY
        if not api_key:
            logger.info("Mistral API key not configured.")
            return None

        model = settings.MISTRAL_MODEL if settings.MISTRAL_MODEL in FREE_MISTRAL_MODELS else "ministral-8b-latest"

        url = "https://api.mistral.ai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.2
        }

        try:
            async with httpx.AsyncClient(timeout=35.0) as client:
                res = await client.post(url, headers=headers, json=payload)
                if res.status_code == 200:
                    data = res.json()
                    return data["choices"][0]["message"]["content"]
                elif res.status_code == 429:
                    logger.warning(f"Mistral rate limit reached (429) on {model}. Retrying with ministral-3b-latest...")
                    if model != "ministral-3b-latest":
                        payload["model"] = "ministral-3b-latest"
                        res2 = await client.post(url, headers=headers, json=payload)
                        if res2.status_code == 200:
                            return res2.json()["choices"][0]["message"]["content"]
                    return None
                else:
                    logger.warning(f"Mistral API error {res.status_code}: {res.text}")
                    return None
        except Exception as e:
            logger.error(f"Error calling Mistral: {e}")
            return None

    @staticmethod
    async def call_groq(prompt: str, system_prompt: str) -> Optional[str]:
        api_key = settings.GROQ_API_KEY
        if not api_key:
            logger.info("Groq API key not configured.")
            return None

        model = settings.GROQ_MODEL if settings.GROQ_MODEL in FREE_GROQ_MODELS else "llama-3.3-70b-versatile"

        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.2
        }

        try:
            async with httpx.AsyncClient(timeout=35.0) as client:
                res = await client.post(url, headers=headers, json=payload)
                if res.status_code == 200:
                    data = res.json()
                    return data["choices"][0]["message"]["content"]
                elif res.status_code == 429:
                    logger.warning("Groq rate limit reached (429).")
                    return None
                else:
                    logger.warning(f"Groq API error {res.status_code}: {res.text}")
                    return None
        except Exception as e:
            logger.error(f"Error calling Groq: {e}")
            return None

    @staticmethod
    async def call_openrouter(prompt: str, system_prompt: str) -> Optional[str]:
        api_key = settings.OPENROUTER_API_KEY
        if not api_key:
            logger.info("OpenRouter API key not configured.")
            return None

        model = settings.OPENROUTER_MODEL
        # Ensure it is a free tier model
        if not model.endswith(":free") and model not in FREE_OPENROUTER_MODELS:
            model = "meta-llama/llama-3.3-70b-instruct:free"

        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://gyantra.ai",
            "X-Title": "Gyantra YouTube Learning Planner"
        }
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0.2
        }

        try:
            async with httpx.AsyncClient(timeout=35.0) as client:
                res = await client.post(url, headers=headers, json=payload)
                if res.status_code == 200:
                    data = res.json()
                    return data["choices"][0]["message"]["content"]
                elif res.status_code == 429:
                    logger.warning("OpenRouter rate limit reached (429).")
                    return None
                else:
                    logger.warning(f"OpenRouter API error {res.status_code}: {res.text}")
                    return None
        except Exception as e:
            logger.error(f"Error calling OpenRouter: {e}")
            return None

    @staticmethod
    async def _process_transcript_window(
        window_chunks: List[Dict[str, Any]],
        window_start: float,
        window_end: float,
        video_title: str,
        video_id: str = ""
    ) -> List[TopicBoundary]:
        """
        Sends a timestamped transcript window (10-20 min) to AI to identify
        pedagogically distinct Level 2 topics and Level 3 subtopics.
        """
        if not window_chunks:
            return []

        summaries = []
        for c in window_chunks:
            s_t = float(c["start_time"])
            e_t = float(c["end_time"])
            s_m, s_s = divmod(int(s_t), 60)
            e_m, e_s = divmod(int(e_t), 60)
            snippet = c["text"][:260].replace("\n", " ").strip()
            summaries.append(f"[{s_m:02d}:{s_s:02d} - {e_m:02d}:{e_s:02d}] (start: {s_t:.1f}s, end: {e_t:.1f}s): {snippet}")

        transcript_text = "\n".join(summaries)

        system_prompt = (
            "You are an expert curriculum designer and AI learning engine for Gyantra.\n"
            "Analyze the timestamped transcript window and detect distinct, teachable Level 2 topics.\n"
            "CRITICAL RULES:\n"
            "1. Output valid JSON only matching the schema.\n"
            "2. Identify natural concept/topic changes. Do not group multiple concepts into one broad chunk.\n"
            "3. Each topic must have exact start_time and end_time aligned with the transcript.\n"
            "4. For each topic provide 2-4 granular subtopics (Level 3 concepts) and a representative transcript excerpt.\n"
            "5. Topics must cover the window timeline continuously without overlaps.\n"
            "Output schema:\n"
            "{\n"
            "  \"topics\": [\n"
            "    {\n"
            "      \"title\": \"Specific Topic Name\",\n"
            "      \"subtopics\": [\"Concept 1\", \"Concept 2\"],\n"
            "      \"start_time\": 0.0,\n"
            "      \"end_time\": 300.0,\n"
            "      \"difficulty\": \"Beginner\",\n"
            "      \"description\": \"Specific skill or explanation taught\",\n"
            "      \"transcript_excerpt\": \"Key quote or concept explained in this segment\"\n"
            "    }\n"
            "  ]\n"
            "}"
        )

        user_prompt = (
            f"Course Video: {video_title}\n"
            f"Transcript Window: {int(window_start//60)}m {int(window_start%60)}s to {int(window_end//60)}m {int(window_end%60)}s\n\n"
            f"Transcript Lines:\n{transcript_text}\n\n"
            "Extract individual Level 2 topics with subtopics for this window."
        )

        raw = None
        # Primary AI Provider: Mistral AI
        if settings.AI_PRIMARY_PROVIDER == "mistral" or not settings.AI_PRIMARY_PROVIDER or settings.MISTRAL_API_KEY:
            raw = await AIService.call_mistral(user_prompt, system_prompt)

        # Fallback to Groq if Mistral failed or Groq explicitly configured
        if not raw and (settings.AI_PRIMARY_PROVIDER == "groq" or settings.GROQ_API_KEY):
            raw = await AIService.call_groq(user_prompt, system_prompt)

        # Secondary fallback: OpenRouter
        if not raw:
            raw = await AIService.call_openrouter(user_prompt, system_prompt)

        parsed_topics: List[TopicBoundary] = []
        if raw:
            try:
                cleaned = AIService._clean_json_response(raw)
                data = json.loads(cleaned)
                for idx, t in enumerate(data.get("topics", [])):
                    st = float(t.get("start_time", window_start))
                    et = float(t.get("end_time", st + 180.0))
                    if et <= st:
                        et = st + 120.0
                    parsed_topics.append(TopicBoundary(
                        topic_id=f"topic_{int(st)}",
                        title=t.get("title", f"Topic {idx + 1}"),
                        subtopics=t.get("subtopics", [t.get("title", "Core Concept")]),
                        start_time=round(st, 2),
                        end_time=round(et, 2),
                        duration=round(et - st, 2),
                        difficulty=t.get("difficulty", "Beginner"),
                        description=t.get("description", ""),
                        transcript_excerpt=t.get("transcript_excerpt", ""),
                        video_id=video_id
                    ))
            except Exception as e:
                logger.warning(f"Error parsing AI window output: {e}")

        # Fallback for this window if AI didn't return valid topics
        if not parsed_topics:
            parsed_topics = AIService._split_long_topic_by_transcript(
                topic_title=video_title,
                start_time=window_start,
                end_time=window_end,
                transcript_chunks=window_chunks,
                video_id=video_id
            )

        return parsed_topics

    @staticmethod
    async def analyze_topics(
        video_id: str,
        video_title: str,
        transcript_chunks: List[Dict[str, Any]],
        video_duration: float,
        chapters: Optional[List[Dict[str, Any]]] = None
    ) -> AIAnalyzeResponse:
        """
        Analyzes timestamped transcript chunks to extract topics, boundaries,
        difficulty, and recommended sequence.
        Checks cache first (invalidating stale single-chapter or 8-hour blocks).
        Uses hierarchical topic detection:
        - Level 1: Course subject / Chapter
        - Level 2: Individual playable topic lessons
        - Level 3: Subtopics and concepts
        Decomposes broad chapters or multi-hour videos so that no lesson spans several hours.
        """
        db = get_db()
        # Ensure video_duration is realistic from chunks or chapters if duration was 0
        if video_duration <= 0 and transcript_chunks:
            video_duration = max(c.get("end_time", 0.0) for c in transcript_chunks)
        if video_duration <= 0 and chapters:
            video_duration = max(c.get("end_time", 0.0) for c in chapters)

        # 1. Check cache in MongoDB (with strict freshness and granular topic validation)
        if db is not None:
            try:
                cached = await db.ai_processing_jobs.find_one({"video_id": video_id, "status": "completed"})
                if cached and "result" in cached:
                    res = cached["result"]
                    cached_topics = [TopicBoundary(**t) for t in res.get("topics", [])]
                    # Validate:
                    # - At least 2 topics for videos > 180s
                    # - No single topic exceeds 30 minutes (1800s) if total duration > 1800s
                    is_valid_cache = (
                        len(cached_topics) >= (2 if video_duration > 180.0 else 1) and
                        all(t.duration < max(video_duration * 0.95, 30.0) for t in cached_topics) and
                        (video_duration <= 1800.0 or all(t.duration <= 1800.0 for t in cached_topics))
                    )
                    if is_valid_cache:
                        logger.info(f"Returning validated granular cached topics for {video_id}")
                        return AIAnalyzeResponse(
                            video_id=video_id,
                            topics=cached_topics,
                            learning_sequence=res.get("learning_sequence", [t.title for t in cached_topics]),
                            provider_used=cached.get("provider", "cached"),
                            model_used=cached.get("model", "cached"),
                            cached=True
                        )
                    else:
                        logger.info(f"Invalidating coarse/stale cached topics for {video_id} (e.g. mega-chunks detected).")
            except Exception as e:
                logger.warning(f"Cache check error: {e}")

        provider_used = "mistral" if settings.MISTRAL_API_KEY else ("groq" if settings.GROQ_API_KEY else "openrouter")
        model_used = settings.MISTRAL_MODEL if settings.MISTRAL_API_KEY else (settings.GROQ_MODEL if settings.GROQ_API_KEY else settings.OPENROUTER_MODEL)
        all_topics: List[TopicBoundary] = []

        # 2. Hierarchical Detection with Creator Chapters:
        # If creator chapters exist, decompose any chapter > 20 mins into Level 2 topics!
        if chapters and len(chapters) >= 2:
            logger.info(f"Hierarchically analyzing {len(chapters)} creator chapters for {video_id}")
            provider_used = "youtube_creator_chapters_hierarchical"
            model_used = "level-2-topic-segmenter"

            for idx, ch in enumerate(chapters):
                s_t = float(ch.get("start_time", 0.0))
                e_t = float(ch.get("end_time", s_t + 60.0))
                ch_title = ch.get("title", f"Module {idx + 1}")
                dur = round(e_t - s_t, 2)

                if dur > 1200.0:  # Chapter is > 20 minutes (e.g. 1 hour, 8 hours) -> Level 1 Chapter
                    # Decompose chapter into Level 2 topics using transcript chunks
                    logger.info(f"Decomposing broad Level 1 chapter '{ch_title}' ({dur}s) into Level 2 lessons.")
                    decomposed = AIService._split_long_topic_by_transcript(
                        topic_title=ch_title,
                        start_time=s_t,
                        end_time=e_t,
                        transcript_chunks=transcript_chunks,
                        video_id=video_id,
                        max_duration=900.0  # Max 15 mins per Level 2 lesson
                    )
                    all_topics.extend(decomposed)
                else:
                    # Chapter is already a focused Level 2 topic
                    matching = [
                        c["text"] for c in transcript_chunks
                        if (c["start_time"] >= s_t and c["start_time"] < e_t) or
                           (c["end_time"] > s_t and c["end_time"] <= e_t)
                    ]
                    excerpt = " ".join(matching)[:250] if matching else f"Educational content for {ch_title}"
                    subtopics = [ch_title]
                    if matching:
                        first_text = matching[0]
                        sentences = [s.strip() for s in first_text.split(".") if len(s.strip()) > 8]
                        if len(sentences) > 1:
                            subtopics = sentences[:3]

                    all_topics.append(TopicBoundary(
                        topic_id=f"topic_{idx + 1}",
                        title=ch_title,
                        subtopics=subtopics,
                        start_time=s_t,
                        end_time=e_t,
                        duration=dur,
                        difficulty="Beginner" if idx < len(chapters)//3 else ("Intermediate" if idx < 2*len(chapters)//3 else "Advanced"),
                        description=f"Detailed study on {ch_title}.",
                        transcript_excerpt=excerpt,
                        video_id=video_id,
                        chapter_title=ch_title
                    ))

        # 3. Multi-Chunk Windowed Processing for videos without chapters or long transcripts
        elif transcript_chunks:
            # Check if video is long (> 20 mins or > 20 chunks)
            if video_duration > 1200.0 or len(transcript_chunks) > 20:
                logger.info(f"Running multi-chunk windowed topic extraction for long video ({video_duration}s, {len(transcript_chunks)} chunks)")
                window_duration_target = 900.0  # 15 minutes window
                overlap_chunks_count = 2

                # Split chunks into sequential windows
                windows: List[List[Dict[str, Any]]] = []
                curr_window: List[Dict[str, Any]] = []
                w_start = transcript_chunks[0]["start_time"]

                for c in transcript_chunks:
                    curr_window.append(c)
                    if (c["end_time"] - w_start) >= window_duration_target:
                        windows.append(curr_window)
                        # Overlap: keep last 2 chunks
                        curr_window = curr_window[-overlap_chunks_count:] if len(curr_window) > overlap_chunks_count else []
                        w_start = curr_window[0]["start_time"] if curr_window else c["end_time"]

                if curr_window:
                    windows.append(curr_window)

                # Process windows
                for w_idx, win in enumerate(windows):
                    win_start = win[0]["start_time"]
                    win_end = win[-1]["end_time"]
                    # If last window and video_duration known, extend to video_duration
                    if w_idx == len(windows) - 1 and video_duration > 0:
                        win_end = max(win_end, video_duration)

                    win_topics = await AIService._process_transcript_window(
                        window_chunks=win,
                        window_start=win_start,
                        window_end=win_end,
                        video_title=video_title,
                        video_id=video_id
                    )
                    all_topics.extend(win_topics)
            else:
                # Standard short tutorial: single window
                all_topics = await AIService._process_transcript_window(
                    window_chunks=transcript_chunks,
                    window_start=0.0,
                    window_end=video_duration,
                    video_title=video_title,
                    video_id=video_id
                )

        # 4. Fallback if no topics found yet
        if not all_topics:
            logger.info("Using deterministic transcript segmentation fallback.")
            provider_used = "transcript_semantic_segmenter"
            model_used = "heuristic-level2-boundary-detector"
            all_topics = AIService._split_long_topic_by_transcript(
                topic_title=video_title,
                start_time=0.0,
                end_time=video_duration if video_duration > 0 else 1800.0,
                transcript_chunks=transcript_chunks,
                video_id=video_id,
                max_duration=600.0
            )

        # 5. Continuous Sequence Stitching, Smoothing & Safety Check
        # Ensure chronological ordering
        all_topics.sort(key=lambda x: x.start_time)

        # De-duplicate near-identical start boundaries from window overlaps
        deduped: List[TopicBoundary] = []
        for t in all_topics:
            if not deduped:
                deduped.append(t)
            else:
                prev = deduped[-1]
                # If starts within 25 seconds of previous, treat as duplicate boundary
                if abs(t.start_time - prev.start_time) < 25.0:
                    continue
                if t.start_time < prev.end_time:
                    # Adjust boundary
                    prev.end_time = t.start_time
                    prev.duration = round(prev.end_time - prev.start_time, 2)
                deduped.append(t)

        all_topics = deduped

        # Post-processing safety pass:
        # Guarantee no topic has duration > 1500s (25 mins) (e.g. 8-hour portion)
        final_topics: List[TopicBoundary] = []
        current_cursor = 0.0

        for idx, t in enumerate(all_topics):
            st = max(0.0, current_cursor)
            et = max(st + 15.0, t.end_time)
            if video_duration > 0:
                et = min(et, video_duration)
                if idx == len(all_topics) - 1:
                    et = video_duration

            dur = round(et - st, 2)

            if dur > 1500.0:
                # Decompose any residual giant block!
                decomposed = AIService._split_long_topic_by_transcript(
                    topic_title=t.title,
                    start_time=st,
                    end_time=et,
                    transcript_chunks=transcript_chunks,
                    video_id=video_id,
                    max_duration=900.0
                )
                for dt in decomposed:
                    final_topics.append(dt)
                    current_cursor = dt.end_time
            else:
                excerpt = t.transcript_excerpt
                if not excerpt and transcript_chunks:
                    matching = [c["text"] for c in transcript_chunks if c["start_time"] >= st and c["start_time"] <= et]
                    if matching:
                        excerpt = matching[0][:200] + "..."

                final_topics.append(TopicBoundary(
                    topic_id=f"topic_{len(final_topics) + 1}",
                    title=t.title,
                    subtopics=t.subtopics or [t.title],
                    start_time=round(st, 2),
                    end_time=round(et, 2),
                    duration=dur,
                    difficulty=t.difficulty or "Beginner",
                    description=t.description or f"Comprehensive guide to {t.title}",
                    transcript_excerpt=excerpt or f"Instruction covering {t.title}",
                    video_id=video_id,
                    chapter_title=t.chapter_title
                ))
                current_cursor = et

        all_topics = final_topics
        learning_sequence = [t.title for t in all_topics]

        # 6. Save verified granular topics to database cache
        if db is not None:
            try:
                await db.ai_processing_jobs.update_one(
                    {"video_id": video_id},
                    {
                        "$set": {
                            "video_id": video_id,
                            "status": "completed",
                            "provider": provider_used,
                            "model": model_used,
                            "result": {
                                "topics": [t.model_dump() for t in all_topics],
                                "learning_sequence": learning_sequence
                            }
                        }
                    },
                    upsert=True
                )
            except Exception as e:
                logger.warning(f"Could not cache AI job: {e}")

        return AIAnalyzeResponse(
            video_id=video_id,
            topics=all_topics,
            learning_sequence=learning_sequence,
            provider_used=provider_used,
            model_used=model_used,
            cached=False
        )
