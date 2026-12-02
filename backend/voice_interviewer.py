
import io

import speech_recognition as sr
from gtts import gTTS


def generate_question_audio(question):
    """Convert the interview question into spoken audio."""
    try:
        audio_buffer = io.BytesIO()

        tts = gTTS(
            text=question,
            lang="en",
            slow=False
        )

        tts.write_to_fp(audio_buffer)
        audio_buffer.seek(0)

        return audio_buffer.getvalue()

    except Exception as error:
        raise RuntimeError(
            f"Could not generate interviewer voice: {error}"
        ) from error


def transcribe_audio(audio_bytes):
    """Convert the candidate's recorded speech into text."""
    if not audio_bytes:
        raise ValueError("No audio recording received.")

    recognizer = sr.Recognizer()

    try:
        audio_file = io.BytesIO(audio_bytes)

        with sr.AudioFile(audio_file) as source:
            recorded_audio = recognizer.record(source)

        transcript = recognizer.recognize_google(
            recorded_audio,
            language="en-IN"
        )

        return transcript

    except sr.UnknownValueError:
        raise ValueError(
            "Speech was not clear. Please record your answer again."
        )

    except sr.RequestError as error:
        raise RuntimeError(
            f"Speech recognition service error: {error}"
        ) from error

    except Exception as error:
        raise RuntimeError(
            f"Audio processing failed: {error}"
        ) from error
