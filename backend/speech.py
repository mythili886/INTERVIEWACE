import io
import wave

import av
import speech_recognition as sr

from backend.communication_analytics import FILLER_WORDS, analyze_communication


def _convert_to_wav_bytes(audio_bytes: bytes) -> bytes:
    """Convert non-WAV audio bytes (e.g. browser WebM/Opus/Ogg) into 16kHz mono PCM WAV via PyAV."""
    input_buffer = io.BytesIO(audio_bytes)
    output_buffer = io.BytesIO()

    with av.open(input_buffer) as in_container:
        audio_streams = [s for s in in_container.streams if s.type == "audio"]
        if not audio_streams:
            raise ValueError("No audio stream found in recording.")

        resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)

        with av.open(output_buffer, mode="w", format="wav") as out_container:
            out_stream = out_container.add_stream("pcm_s16le", rate=16000)
            out_stream.layout = "mono"

            for frame in in_container.decode(audio=0):
                for resampled_frame in resampler.resample(frame):
                    for packet in out_stream.encode(resampled_frame):
                        out_container.mux(packet)

            for packet in out_stream.encode(None):
                out_container.mux(packet)

    output_buffer.seek(0)
    return output_buffer.getvalue()


def ensure_wav_bytes(audio_bytes: bytes) -> bytes:
    """Return WAV-formatted bytes; decodes browser container formats if needed."""
    if not audio_bytes:
        raise ValueError("No audio recording was received.")

    try:
        with wave.open(io.BytesIO(audio_bytes), "rb"):
            return audio_bytes
    except Exception:
        return _convert_to_wav_bytes(audio_bytes)


def get_audio_duration(audio_bytes: bytes) -> float:
    """Measure real audio duration in seconds from WAV or browser-encoded audio bytes."""
    if not audio_bytes:
        return 0.0

    try:
        wav_bytes = ensure_wav_bytes(audio_bytes)
        with wave.open(io.BytesIO(wav_bytes), "rb") as audio_file:
            frames = audio_file.getnframes()
            rate = audio_file.getframerate()
            if rate:
                return frames / float(rate)
    except Exception:
        return 0.0

    return 0.0


def transcribe_audio(audio_bytes: bytes, language: str = "en-IN") -> str:
    """Transcribe recorded audio bytes to text using Google Speech Recognition."""
    if not audio_bytes:
        raise ValueError("No audio recording was received.")

    try:
        wav_bytes = ensure_wav_bytes(audio_bytes)
    except Exception as error:
        raise RuntimeError(f"Could not decode audio recording: {error}") from error

    recognizer = sr.Recognizer()

    try:
        with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
            audio = recognizer.record(source)

        text = recognizer.recognize_google(audio, language=language)
        return text.strip()

    except sr.UnknownValueError as error:
        raise ValueError(
            "Speech was not clear enough to transcribe. "
            "Please record your answer again."
        ) from error

    except sr.RequestError as error:
        raise RuntimeError(
            "Speech recognition service is unavailable. "
            "Check your internet connection. "
            f"Details: {error}"
        ) from error


def analyze_speech(transcript: str, duration_seconds: float | None = 0.0, pause_durations: list[float] | None = None) -> dict:
    """Backward-compatible wrapper delegating to backend.communication_analytics."""
    return analyze_communication(
        transcript=transcript,
        duration_seconds=duration_seconds,
        pause_durations=pause_durations,
    )
