import io
import threading
import unittest
import wave

import av
import numpy as np
import pymupdf

from backend import communication_analytics, pdf_report, speech, video_observer, voice_interviewer


def _make_wav_bytes(duration_sec=1.0, sample_rate=16000):
    buf = io.BytesIO()
    n_frames = int(duration_sec * sample_rate)
    samples = np.zeros(n_frames, dtype=np.int16)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(samples.tobytes())
    return buf.getvalue()


def _make_ogg_opus_bytes(duration_sec=0.5, sample_rate=48000):
    buf = io.BytesIO()
    with av.open(buf, mode="w", format="ogg") as container:
        stream = container.add_stream("libopus", rate=sample_rate)
        stream.layout = "mono"
        total_samples = int(duration_sec * sample_rate)
        chunk = 960
        for start in range(0, total_samples, chunk):
            n = min(chunk, total_samples - start)
            arr = np.zeros((1, n), dtype=np.float32)
            frame = av.AudioFrame.from_ndarray(arr, format="fltp", layout="mono")
            frame.sample_rate = sample_rate
            for pkt in stream.encode(frame):
                container.mux(pkt)
        for pkt in stream.encode(None):
            container.mux(pkt)
    return buf.getvalue()


class TestMediaAnalyticsAndPDF(unittest.TestCase):

    def test_communication_analytics_real_metrics(self):
        transcript = (
            "Um Python lists are actually mutable sequences, and like tuples are immutable sequences. "
            "Lists use square brackets while tuples use parentheses. "
            "In production code, tuples are useful when data should not change."
        )
        metrics = communication_analytics.analyze_communication(
            transcript,
            duration_seconds=15.0,
            pause_durations=[0.5, 2.4, 0.8],
        )
        self.assertGreater(metrics["word_count"], 25)
        self.assertEqual(metrics["duration_seconds"], 15.0)
        self.assertTrue(metrics["wpm_measured"])
        self.assertGreater(metrics["words_per_minute"], 0)
        self.assertEqual(metrics["filler_count"], 3)
        self.assertTrue(metrics["long_pauses_available"])
        self.assertEqual(metrics["long_pauses_count"], 1)
        self.assertGreater(metrics["communication_score"], 0.0)

    def test_communication_analytics_does_not_invent_missing_timing(self):
        metrics = communication_analytics.analyze_communication(
            "A REST API uses HTTP methods for stateless client-server communication.",
            duration_seconds=0.0,
        )
        self.assertFalse(metrics["wpm_measured"])
        self.assertEqual(metrics["words_per_minute"], 0)
        self.assertFalse(metrics["long_pauses_available"])
        self.assertIsNone(metrics["long_pauses_count"])

    def test_speech_duration_wav_and_ogg(self):
        wav_bytes = _make_wav_bytes(duration_sec=1.5)
        self.assertAlmostEqual(speech.get_audio_duration(wav_bytes), 1.5, places=1)

        ogg_bytes = _make_ogg_opus_bytes(duration_sec=0.5)
        converted = speech.ensure_wav_bytes(ogg_bytes)
        with wave.open(io.BytesIO(converted), "rb") as wf:
            self.assertEqual(wf.getnchannels(), 1)
            self.assertEqual(wf.getframerate(), 16000)
        self.assertGreater(speech.get_audio_duration(ogg_bytes), 0.3)

    def test_speech_empty_audio_raises(self):
        with self.assertRaises(ValueError):
            voice_interviewer.transcribe_audio(b"")

    def test_video_observer_report(self):
        stats = video_observer.init_video_stats()
        lock = threading.Lock()
        empty_report = video_observer.get_video_report(stats, lock)
        self.assertEqual(empty_report["frames_analyzed"], 0)

        with lock:
            stats["frames"] = 10
            stats["face_frames"] = 9
            stats["centered_frames"] = 8
            stats["posture_frames"] = 8
            stats["brightness_total"] = 1200.0
        report = video_observer.get_video_report(stats, lock)
        self.assertEqual(report["face_visibility"], 90)
        self.assertEqual(report["centered_framing"], 80)
        self.assertEqual(report["posture_framing"], 80)
        self.assertEqual(report["brightness"], 120)

    def test_pdf_report_generation(self):
        session_details = {
            "session": {
                "id": 1,
                "role": "Python Developer",
                "mode": "Mock Interview",
                "difficulty": "Intermediate",
                "started_at": "2026-12-02T10:00:00+00:00",
                "duration_seconds": 325.0,
                "total_score": 8.0,
                "communication_score": 8.5,
                "overall_feedback": "Strong fundamentals.",
                "video_observations": {
                    "frames_analyzed": 50,
                    "face_visibility": 92,
                    "centered_framing": 86,
                    "posture_framing": 84,
                },
            },
            "answers": [
                {
                    "question": "What is a Python decorator?",
                    "candidate_answer": "A function that wraps another function to extend behavior.",
                    "score": 8.0,
                    "verdict": "Correct",
                    "feedback": "Accurate core concept.",
                    "strengths": ["Clear definition"],
                    "weaknesses": ["Could mention functools.wraps"],
                    "improvements": ["Mention preserving metadata with functools.wraps"],
                    "sample_answer": "A decorator takes a callable and returns a wrapped callable.",
                }
            ],
        }
        pdf_bytes = pdf_report.generate_interview_pdf(session_details, candidate_name="Alex")
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        text = "\n".join(page.get_text("text") for page in doc)
        doc.close()
        self.assertIn("INTERVIEWACE", text)
        self.assertIn("Python Developer", text)
        self.assertIn("Alex", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
