import io

from gtts import gTTS

from backend.speech import get_audio_duration, transcribe_audio as speech_transcribe


def generate_question_audio(question: str, lang: str = "en") -> bytes:
    """Convert an interview question into spoken MP3 audio using gTTS."""
    if not question or not question.strip():
        raise ValueError("Question text cannot be empty.")

    try:
        audio_buffer = io.BytesIO()
        tts = gTTS(text=question.strip(), lang=lang, slow=False)
        tts.write_to_fp(audio_buffer)
        audio_buffer.seek(0)
        return audio_buffer.getvalue()
    except Exception as error:
        raise RuntimeError(f"Could not generate interviewer voice: {error}") from error


def generate_feedback_audio(message: str, lang: str = "en") -> bytes:
    """Convert coach feedback into spoken MP3 audio using gTTS."""
    return generate_question_audio(message, lang=lang)


def transcribe_audio(audio_bytes: bytes, language: str = "en-IN") -> str:
    """Unified wrapper delegating candidate audio transcription to backend.speech."""
    return speech_transcribe(audio_bytes, language=language)


__all__ = [
    "generate_question_audio",
    "generate_feedback_audio",
    "transcribe_audio",
    "get_audio_duration",
]
