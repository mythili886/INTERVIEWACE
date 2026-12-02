
import io
import re
import wave

import speech_recognition as sr


FILLER_WORDS = [
    "um",
    "uh",
    "umm",
    "actually",
    "basically",
    "like",
    "you know",
    "i mean"
]


def get_audio_duration(audio_bytes):
    try:
        with wave.open(io.BytesIO(audio_bytes), "rb") as audio_file:
            frames = audio_file.getnframes()
            rate = audio_file.getframerate()

            if rate:
                return frames / float(rate)

    except Exception:
        return 0.0

    return 0.0


def transcribe_audio(audio_bytes, language="en-IN"):
    if not audio_bytes:
        raise ValueError("No audio recording was received.")

    recognizer = sr.Recognizer()

    try:
        with sr.AudioFile(io.BytesIO(audio_bytes)) as source:
            audio = recognizer.record(source)

        text = recognizer.recognize_google(
            audio,
            language=language
        )

        return text.strip()

    except sr.UnknownValueError:
        raise ValueError(
            "Speech was not clear enough to transcribe. "
            "Please record your answer again."
        )

    except sr.RequestError as error:
        raise RuntimeError(
            "Speech recognition service is unavailable. "
            "Check your internet connection. "
            f"Details: {error}"
        )


def analyze_speech(transcript, duration_seconds):
    words = re.findall(
        r"\b[\w']+\b",
        transcript.lower()
    )

    word_count = len(words)

    duration_minutes = duration_seconds / 60 if duration_seconds else 0

    if duration_minutes > 0:
        words_per_minute = round(
            word_count / duration_minutes
        )
    else:
        words_per_minute = 0

    filler_count = 0

    for filler in FILLER_WORDS:
        pattern = r"\b" + re.escape(filler) + r"\b"
        filler_count += len(
            re.findall(pattern, transcript.lower())
        )

    if words_per_minute == 0:
        pace_feedback = (
            "Speaking pace could not be calculated "
            "from this recording."
        )
    elif words_per_minute < 100:
        pace_feedback = (
            "Your speaking pace was slow. "
            "Try a slightly more natural pace."
        )
    elif words_per_minute <= 160:
        pace_feedback = (
            "Your speaking pace was within a steady range."
        )
    else:
        pace_feedback = (
            "Your speaking pace was fast. "
            "Try speaking more slowly and clearly."
        )

    if filler_count >= 5:
        filler_feedback = (
            "Several filler words were detected. "
            "Pause briefly instead of repeating filler words."
        )
    elif filler_count > 0:
        filler_feedback = (
            "A few filler words were detected. "
            "Try to reduce them."
        )
    else:
        filler_feedback = (
            "No common filler words were detected "
            "in the transcript."
        )

    return {
        "word_count": word_count,
        "duration_seconds": round(duration_seconds, 1),
        "words_per_minute": words_per_minute,
        "filler_count": filler_count,
        "pace_feedback": pace_feedback,
        "filler_feedback": filler_feedback
    }
