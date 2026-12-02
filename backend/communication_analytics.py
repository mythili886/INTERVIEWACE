import re
from collections import Counter

FILLER_WORDS = [
    "um",
    "uh",
    "umm",
    "er",
    "ah",
    "actually",
    "basically",
    "like",
    "you know",
    "i mean",
    "sort of",
    "kind of",
    "literally",
]

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "is", "are", "was", "were", "be", "been", "being", "it",
    "this", "that", "i", "we", "you", "they", "he", "she", "as", "by", "from",
}


def analyze_communication(
    transcript: str,
    duration_seconds: float | None = None,
    pause_durations: list[float] | None = None,
) -> dict:
    """
    Analyze actual transcript text and real timing data (never inventing missing metrics).

    Returns word count, speaking duration, WPM (if duration > 0), filler words,
    repeated words, long pauses (only if pause_durations provided), completeness,
    clarity indicators, communication score (0-10), strengths, improvements, and suggestions.
    """
    text = (transcript or "").strip()
    words = re.findall(r"\b[\w']+\b", text.lower())
    word_count = len(words)

    sentences = [
        s.strip()
        for s in re.split(r"[.!?]+", text)
        if s.strip()
    ]
    sentence_count = max(1, len(sentences)) if word_count > 0 else 0

    has_duration = duration_seconds is not None and float(duration_seconds) > 0
    clean_duration = round(float(duration_seconds), 1) if has_duration else 0.0

    if has_duration and word_count > 0:
        words_per_minute = round(word_count / (clean_duration / 60.0))
    else:
        words_per_minute = None

    # Filler word detection
    lowered = text.lower()
    filler_breakdown = {}
    filler_count = 0
    for filler in FILLER_WORDS:
        pattern = r"\b" + re.escape(filler) + r"\b"
        matches = len(re.findall(pattern, lowered))
        if matches > 0:
            filler_breakdown[filler] = matches
            filler_count += matches

    # Immediate consecutive repeated words + overly frequent content words
    consecutive_repeats = []
    for idx in range(1, len(words)):
        if words[idx] == words[idx - 1]:
            consecutive_repeats.append(words[idx])

    content_counts = Counter(w for w in words if w not in STOPWORDS and len(w) > 2)
    overused_words = [
        word for word, cnt in content_counts.items()
        if cnt >= 5 and (cnt / max(1, word_count)) > 0.12
    ]
    repeated_words_count = len(consecutive_repeats) + len(overused_words)

    # Long pauses (only when real timing segments/pauses are provided)
    long_pause_threshold = 2.0
    if pause_durations is not None:
        valid_pauses = [float(p) for p in pause_durations if p is not None and float(p) >= 0]
        long_pauses_count = sum(1 for p in valid_pauses if p >= long_pause_threshold)
        long_pauses_available = True
    else:
        long_pauses_count = None
        long_pauses_available = False

    # Clarity indicators
    avg_words_per_sentence = round(word_count / sentence_count, 1) if sentence_count else 0.0
    vocab_diversity = round(len(set(words)) / word_count, 2) if word_count else 0.0
    filler_rate_per_100 = round((filler_count / word_count) * 100, 1) if word_count else 0.0

    # Completeness based on transcript depth & structure
    if word_count == 0:
        completeness_score = 0.0
        completeness_label = "Empty"
    elif word_count < 15:
        completeness_score = 3.5
        completeness_label = "Too Brief"
    elif word_count < 35:
        completeness_score = 6.5
        completeness_label = "Developing"
    elif word_count <= 220:
        completeness_score = 9.0 if sentence_count >= 2 else 7.5
        completeness_label = "Well-Developed"
    else:
        completeness_score = 8.5
        completeness_label = "Detailed"

    # Pace feedback
    if words_per_minute is None:
        pace_feedback = "Speaking pace was not measured (text input or missing audio duration)."
    elif words_per_minute < 95:
        pace_feedback = f"Speaking pace was slow ({words_per_minute} WPM). Aim for 110–155 WPM."
    elif words_per_minute <= 160:
        pace_feedback = f"Speaking pace was steady and clear ({words_per_minute} WPM)."
    else:
        pace_feedback = f"Speaking pace was fast ({words_per_minute} WPM). Slow down slightly on key points."

    # Filler feedback
    if word_count == 0:
        filler_feedback = "No spoken or written words to analyze."
    elif filler_count >= 5:
        filler_feedback = f"Detected {filler_count} filler words. Replace fillers with brief silent pauses."
    elif filler_count > 0:
        filler_feedback = f"Detected {filler_count} filler word(s). Reducing them further will sharpen delivery."
    else:
        filler_feedback = "No common filler words detected in your transcript."

    # Communication score out of 10 from real indicators
    if word_count == 0:
        comm_score = 0.0
    else:
        score = completeness_score
        # Penalize high filler density
        if filler_rate_per_100 > 8:
            score -= 2.0
        elif filler_rate_per_100 > 3:
            score -= 1.0
        elif filler_count == 0 and word_count >= 25:
            score += 0.5

        # Penalize repetitions
        if repeated_words_count >= 3:
            score -= 1.0
        elif repeated_words_count > 0:
            score -= 0.4

        # Penalize very long run-on sentences or choppy one-word phrasing
        if sentence_count == 1 and word_count > 45:
            score -= 0.6

        # Factor speaking pace only if actually measured
        if words_per_minute is not None:
            if 105 <= words_per_minute <= 160:
                score += 0.5
            elif words_per_minute < 80 or words_per_minute > 190:
                score -= 0.8

        if long_pauses_count is not None and long_pauses_count >= 3:
            score -= 0.8

        comm_score = round(max(0.0, min(10.0, score)), 1)

    # Strengths, improvements, practical suggestions
    strengths = []
    areas_for_improvement = []
    suggestions = []

    if word_count >= 35:
        strengths.append(f"Provided a well-developed response ({word_count} words).")
    if filler_count == 0 and word_count > 0:
        strengths.append("Clean phrasing with zero common filler words.")
    if words_per_minute is not None and 105 <= words_per_minute <= 160:
        strengths.append(f"Balanced speaking pace at {words_per_minute} WPM.")
    if vocab_diversity >= 0.65 and word_count >= 25:
        strengths.append("Good vocabulary variety without excessive repetition.")

    if word_count < 25:
        areas_for_improvement.append("Answer is short; expand with reasoning and a concrete example.")
        suggestions.append("Use a 3-part structure: Definition → How it works → Practical example.")
    if filler_count > 0:
        top_fillers = ", ".join(sorted(filler_breakdown.keys())[:3])
        areas_for_improvement.append(f"Filler word usage detected ({top_fillers}).")
        suggestions.append("Pause silently for half a second instead of saying filler words.")
    if repeated_words_count > 0:
        areas_for_improvement.append("Noticeable word repetition in your phrasing.")
        suggestions.append("Finish each thought in shorter, distinct sentences to avoid repeating words.")
    if words_per_minute is not None and (words_per_minute < 95 or words_per_minute > 165):
        areas_for_improvement.append(pace_feedback)
        suggestions.append("Practice pacing with a 1-second pause between main points.")
    if long_pauses_count is not None and long_pauses_count > 0:
        areas_for_improvement.append(f"Detected {long_pauses_count} long pause(s) (>= {long_pause_threshold:.0f}s).")
        suggestions.append("Outline 2–3 bullet points mentally before starting your explanation.")

    if not strengths and word_count > 0:
        strengths.append("Response was captured cleanly for evaluation.")
    if not suggestions:
        suggestions.append("Maintain this clarity and back technical claims with real project examples.")

    return {
        "word_count": word_count,
        "sentence_count": sentence_count,
        "duration_seconds": clean_duration,
        "words_per_minute": words_per_minute if words_per_minute is not None else 0,
        "wpm_measured": words_per_minute is not None,
        "filler_count": filler_count,
        "filler_breakdown": filler_breakdown,
        "repeated_words_count": repeated_words_count,
        "consecutive_repeats": consecutive_repeats,
        "overused_words": overused_words,
        "long_pauses_count": long_pauses_count,
        "long_pauses_available": long_pauses_available,
        "avg_words_per_sentence": avg_words_per_sentence,
        "vocabulary_diversity": vocab_diversity,
        "filler_rate_per_100": filler_rate_per_100,
        "completeness_score": completeness_score,
        "completeness_label": completeness_label,
        "communication_score": comm_score,
        "pace_feedback": pace_feedback,
        "filler_feedback": filler_feedback,
        "strengths": strengths,
        "areas_for_improvement": areas_for_improvement,
        "speaking_suggestions": suggestions,
    }


def aggregate_session_communication(results: list[dict]) -> dict:
    """Aggregate communication metrics across all answers in an interview session."""
    metrics_list = [
        r["speech_metrics"]
        for r in results
        if isinstance(r, dict) and r.get("speech_metrics")
    ]
    if not metrics_list:
        return {
            "average_communication_score": None,
            "total_words": 0,
            "total_speaking_duration": 0.0,
            "average_wpm": None,
            "total_fillers": 0,
            "total_repeated_words": 0,
        }

    comm_scores = [
        float(m["communication_score"])
        for m in metrics_list
        if m.get("communication_score") is not None
    ]
    measured_wpms = [
        float(m["words_per_minute"])
        for m in metrics_list
        if m.get("wpm_measured") and m.get("words_per_minute")
    ]
    return {
        "average_communication_score": (
            round(sum(comm_scores) / len(comm_scores), 1) if comm_scores else None
        ),
        "total_words": sum(int(m.get("word_count") or 0) for m in metrics_list),
        "total_speaking_duration": round(
            sum(float(m.get("duration_seconds") or 0.0) for m in metrics_list), 1
        ),
        "average_wpm": (
            round(sum(measured_wpms) / len(measured_wpms)) if measured_wpms else None
        ),
        "total_fillers": sum(int(m.get("filler_count") or 0) for m in metrics_list),
        "total_repeated_words": sum(int(m.get("repeated_words_count") or 0) for m in metrics_list),
    }
