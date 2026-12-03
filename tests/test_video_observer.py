import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import av
import numpy as np
import pymupdf
from streamlit.testing.v1 import AppTest

from backend import auth, database, pdf_report, video_observer


def _make_frame(width=320, height=240):
    pixels = np.zeros((height, width, 3), dtype=np.uint8)
    return av.VideoFrame.from_ndarray(pixels, format="bgr24")


class _FakeDetector:
    def __init__(self, faces=None):
        self.faces = faces if faces is not None else []

    def detectMultiScale(self, gray, **kwargs):
        return self.faces


class _FailingDetector:
    def detectMultiScale(self, gray, **kwargs):
        raise RuntimeError("detector runtime failure")


class _RecordingDetector(_FakeDetector):
    def __init__(self, faces=None):
        super().__init__(faces)
        self.last_shape = None

    def detectMultiScale(self, gray, **kwargs):
        self.last_shape = gray.shape
        return super().detectMultiScale(gray, **kwargs)


class _FakeEyeDetector:
    def __init__(self, eyes=None):
        self.eyes = eyes if eyes is not None else []

    def detectMultiScale(self, gray, **kwargs):
        return self.eyes


class _FailingEyeDetector:
    def detectMultiScale(self, gray, **kwargs):
        raise RuntimeError("eye detector runtime failure")


class _InvalidFrame:
    def to_ndarray(self, format="bgr24"):
        raise ValueError("invalid frame payload")


class TestVideoObserverCallback(unittest.TestCase):

    def test_callback_factory_returns_callable_and_records_detector_state(self):
        stats = video_observer.init_video_stats()
        lock = threading.Lock()

        callback = video_observer.create_video_callback(stats, lock)

        self.assertTrue(callable(callback))
        self.assertIn("face_detection_available", stats)
        self.assertIn("face_detection_error", stats)
        self.assertIsInstance(stats["face_detection_available"], bool)

    def test_missing_cascade_is_reported_without_raising(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            missing_path = str(Path(temp_dir) / "missing_cascade.xml")
            detector, error = video_observer._initialize_face_detector(missing_path)

        self.assertIsNone(detector)
        self.assertIn("not found", error)

    def test_detector_initialization_failure_is_reported_without_raising(self):
        existing_path = str(Path(__file__).resolve())
        with patch.object(
            video_observer.cv2,
            "CascadeClassifier",
            create=True,
            side_effect=RuntimeError("initialization failure"),
        ):
            detector, error = video_observer._initialize_face_detector(existing_path)

        self.assertIsNone(detector)
        self.assertIn("Could not initialize", error)

    def test_callback_processes_synthetic_frame_with_fake_detector(self):
        stats = video_observer.init_video_stats()
        lock = threading.Lock()
        frame = _make_frame()
        fake_detector = _FakeDetector([(100, 20, 80, 80)])

        with patch.object(
            video_observer,
            "_initialize_face_detector",
            return_value=(fake_detector, None),
        ):
            callback = video_observer.create_video_callback(stats, lock)

        returned_frame = callback(frame)
        report = video_observer.get_video_report(stats, lock)

        self.assertIs(returned_frame, frame)
        self.assertEqual(stats["frames"], 1)
        self.assertEqual(stats["face_frames"], 1)
        self.assertEqual(stats["centered_frames"], 1)
        self.assertEqual(stats["posture_frames"], 1)
        self.assertTrue(stats["face_detection_available"])
        self.assertEqual(report["face_visibility"], 100)
        self.assertEqual(report["centered_framing"], 100)
        self.assertEqual(report["face_position_size"], 100)
        self.assertEqual(report["posture_framing"], 100)
        self.assertTrue(report["face_detection_available"])

    def test_callback_without_detector_processes_frame_without_claiming_face(self):
        stats = video_observer.init_video_stats()
        lock = threading.Lock()
        frame = _make_frame()

        with patch.object(
            video_observer,
            "_initialize_face_detector",
            return_value=(None, "detector unavailable"),
        ):
            callback = video_observer.create_video_callback(stats, lock)

        returned_frame = callback(frame)
        report = video_observer.get_video_report(stats, lock)

        self.assertIs(returned_frame, frame)
        self.assertEqual(stats["frames"], 1)
        self.assertEqual(stats["face_frames"], 0)
        self.assertEqual(stats["centered_frames"], 0)
        self.assertEqual(stats["posture_frames"], 0)
        self.assertFalse(stats["face_detection_available"])
        self.assertEqual(report["face_visibility"], 0)
        self.assertFalse(report["face_detection_available"])
        self.assertIn("Face detection is unavailable", report["observations"][0])

    def test_detector_failure_during_frame_processing_is_graceful(self):
        stats = video_observer.init_video_stats()
        lock = threading.Lock()
        frame = _make_frame()

        with patch.object(
            video_observer,
            "_initialize_face_detector",
            return_value=(_FailingDetector(), None),
        ):
            callback = video_observer.create_video_callback(stats, lock)

        returned_frame = callback(frame)
        report = video_observer.get_video_report(stats, lock)

        self.assertIs(returned_frame, frame)
        self.assertEqual(stats["frames"], 1)
        self.assertEqual(stats["face_frames"], 0)
        self.assertFalse(stats["face_detection_available"])
        self.assertIn("Face detection failed", stats["face_detection_error"])
        self.assertIn("Face detection is unavailable", report["observations"][0])

    def test_existing_report_calculations_are_preserved(self):
        stats = video_observer.init_video_stats()
        lock = threading.Lock()
        with lock:
            stats["frames"] = 10
            stats["face_frames"] = 9
            stats["centered_frames"] = 8
            stats["posture_frames"] = 8
            stats["brightness_total"] = 1200.0
            stats["face_detection_available"] = True

        report = video_observer.get_video_report(stats, lock)

        self.assertEqual(report["frames_analyzed"], 10)
        self.assertEqual(report["face_visibility"], 90)
        self.assertEqual(report["centered_framing"], 80)
        self.assertEqual(report["posture_framing"], 80)
        self.assertEqual(report["brightness"], 120)

    def _make_callback(
        self,
        face_detector,
        eye_detector,
        face_error=None,
        eye_error=None,
    ):
        stats = video_observer.init_video_stats()
        lock = threading.Lock()
        with patch.object(
            video_observer,
            "_initialize_face_detector",
            return_value=(face_detector, face_error),
        ), patch.object(
            video_observer,
            "_initialize_eye_detector",
            return_value=(eye_detector, eye_error),
        ):
            callback = video_observer.create_video_callback(stats, lock)
        return stats, lock, callback

    def test_face_visible_missing_and_returns(self):
        face_detector = _FakeDetector([(100, 60, 120, 120)])
        stats, lock, callback = self._make_callback(face_detector, _FakeEyeDetector())
        frame = _make_frame()

        callback(frame)
        report = video_observer.get_video_report(stats, lock)
        self.assertTrue(report["metrics_available"])
        self.assertTrue(report["live_face_visible"])
        self.assertEqual(report["live_framing_status"], "good")

        face_detector.faces = []
        callback(frame)
        report = video_observer.get_video_report(stats, lock)
        self.assertFalse(report["live_face_visible"])
        self.assertEqual(report["live_framing_status"], "no_face")
        self.assertIn("Face not detected", report["live_framing_message"])

        face_detector.faces = [(100, 60, 120, 120)]
        callback(frame)
        report = video_observer.get_video_report(stats, lock)
        self.assertTrue(report["live_face_visible"])
        self.assertEqual(report["live_framing_status"], "good")
        self.assertEqual(report["face_visibility"], 67)

    def test_centered_and_off_center_framing_guidance(self):
        face_detector = _FakeDetector([(100, 40, 120, 120)])
        stats, lock, callback = self._make_callback(face_detector, _FakeEyeDetector())

        callback(_make_frame())
        report = video_observer.get_video_report(stats, lock)
        self.assertEqual(report["live_framing_status"], "good")
        self.assertIn("Good framing", report["live_framing_message"])
        self.assertNotIn("perfect", report["live_framing_message"].lower())

        cases = [
            ((0, 60, 80, 100), "move_right", "right"),
            ((240, 60, 80, 100), "move_left", "left"),
            ((120, 0, 80, 80), "move_down", "down"),
            ((120, 180, 80, 50), "move_up", "up"),
        ]
        for face_box, expected_status, expected_word in cases:
            face_detector.faces = [face_box]
            callback(_make_frame())
            report = video_observer.get_video_report(stats, lock)
            self.assertEqual(report["live_framing_status"], expected_status)
            self.assertIn(expected_word, report["live_framing_message"].lower())

    def test_camera_facing_estimate_and_unavailable_eye_detector(self):
        face_detector = _FakeDetector([(100, 60, 120, 120)])
        eye_detector = _FakeEyeDetector([(20, 20, 20, 20), (80, 20, 20, 20)])
        stats, lock, callback = self._make_callback(face_detector, eye_detector)

        callback(_make_frame())
        report = video_observer.get_video_report(stats, lock)
        self.assertTrue(report["camera_facing_available"])
        self.assertTrue(report["live_camera_facing"])
        self.assertIn("not eye-contact", report["live_camera_facing_message"])

        eye_detector.eyes = [(20, 20, 20, 20)]
        callback(_make_frame())
        report = video_observer.get_video_report(stats, lock)
        self.assertIsNone(report["live_camera_facing"])
        self.assertIn("uncertain", report["live_camera_facing_message"].lower())

        eye_detector.eyes = []
        callback(_make_frame())
        report = video_observer.get_video_report(stats, lock)
        self.assertIsNone(report["live_camera_facing"])
        self.assertIn("unavailable", report["live_camera_facing_message"].lower())

        stats, lock, callback = self._make_callback(
            _FakeDetector([(100, 60, 120, 120)]),
            None,
            eye_error="eye cascade unavailable",
        )
        callback(_make_frame())
        report = video_observer.get_video_report(stats, lock)
        self.assertFalse(report["camera_facing_available"])
        self.assertIn("eye cascade unavailable", report["camera_facing_error"])
        self.assertIsNone(report["live_camera_facing"])

    def test_numpy_face_and_eye_detection_results_are_safe(self):
        face_box = np.array([[100, 60, 120, 120]])
        eye_pair = np.array([[20, 20, 20, 20], [80, 20, 20, 20]])

        for face_result in (face_box, np.empty((0, 4), dtype=np.int32), None):
            face_detector = _FakeDetector(face_result)
            stats, lock, callback = self._make_callback(face_detector, _FakeEyeDetector(eye_pair))
            callback(_make_frame())
            report = video_observer.get_video_report(stats, lock)
            self.assertTrue(report["face_detection_available"])
            self.assertEqual(report["frames_analyzed"], 1)
            self.assertEqual(report["live_face_visible"], face_result is face_box)

        for eye_result, expected in (
            (eye_pair, True),
            (np.empty((0, 4), dtype=np.int32), None),
            (None, None),
        ):
            stats, lock, callback = self._make_callback(
                _FakeDetector([(100, 60, 120, 120)]), _FakeEyeDetector(eye_result)
            )
            callback(_make_frame())
            report = video_observer.get_video_report(stats, lock)
            self.assertTrue(report["face_detection_available"])
            self.assertEqual(report["live_camera_facing"], expected)

    def test_invalid_first_frame_is_explicit_and_valid_frame_recovers(self):
        stats, lock, callback = self._make_callback(
            _FakeDetector([(100, 60, 120, 120)]), _FakeEyeDetector()
        )

        callback(_InvalidFrame())
        report = video_observer.get_video_report(stats, lock)
        self.assertEqual(report["live_framing_status"], "invalid")
        self.assertIn("could not be processed", report["live_framing_message"].lower())
        self.assertFalse(report["is_stale"])

        callback(_make_frame())
        report = video_observer.get_video_report(stats, lock)
        self.assertEqual(report["live_framing_status"], "good")
        self.assertTrue(report["live_face_visible"])
        self.assertIsNone(report["last_error"])

    def test_latest_invalid_frame_takes_precedence_over_previously_stale_frame(self):
        stats, lock, callback = self._make_callback(
            _FakeDetector([(100, 60, 120, 120)]), _FakeEyeDetector()
        )
        callback(_make_frame())
        with lock:
            stats["last_frame_at"] = time.monotonic() - video_observer.STALE_AFTER_SECONDS - 1

        callback(_InvalidFrame())
        report = video_observer.get_video_report(stats, lock)
        self.assertFalse(report["is_stale"])
        self.assertEqual(report["live_framing_status"], "invalid")
        self.assertIsNone(report["live_face_visible"])

    def test_eye_detector_runtime_failure_does_not_break_face_metrics(self):
        stats, lock, callback = self._make_callback(
            _FakeDetector([(100, 60, 120, 120)]),
            _FailingEyeDetector(),
        )

        callback(_make_frame())
        report = video_observer.get_video_report(stats, lock)

        self.assertTrue(report["metrics_available"])
        self.assertTrue(report["live_face_visible"])
        self.assertFalse(report["camera_facing_available"])
        self.assertIn("failed", report["camera_facing_error"].lower())

    def test_detector_unavailable_marks_metrics_unavailable(self):
        stats, lock, callback = self._make_callback(None, None, face_error="face cascade unavailable")

        callback(_make_frame())
        report = video_observer.get_video_report(stats, lock)

        self.assertFalse(report["metrics_available"])
        self.assertFalse(report["face_detection_available"])
        self.assertEqual(report["live_framing_status"], "unavailable")
        self.assertFalse(report["live_status_available"])

    def test_invalid_frame_is_counted_without_crashing(self):
        stats, lock, callback = self._make_callback(
            _FakeDetector([(100, 60, 120, 120)]),
            _FakeEyeDetector(),
        )
        frame = _make_frame()
        callback(frame)

        invalid_frame = _InvalidFrame()
        returned = callback(invalid_frame)
        report = video_observer.get_video_report(stats, lock)

        self.assertIs(returned, invalid_frame)
        self.assertEqual(report["invalid_frames"], 1)
        self.assertEqual(report["live_framing_status"], "invalid")
        self.assertIsNone(report["live_face_visible"])
        self.assertIn("Invalid camera frame", report["last_error"])

    def test_stale_frame_status_is_not_reported_as_current(self):
        stats, lock, callback = self._make_callback(
            _FakeDetector([(100, 60, 120, 120)]),
            _FakeEyeDetector(),
        )
        callback(_make_frame())
        with lock:
            stats["last_frame_at"] = time.monotonic() - video_observer.STALE_AFTER_SECONDS - 1

        report = video_observer.get_video_report(stats, lock)

        self.assertTrue(report["is_stale"])
        self.assertFalse(report["live_status_available"])
        self.assertIsNone(report["live_face_visible"])
        self.assertEqual(report["live_framing_status"], "stale")

    def test_thread_safe_statistics_updates(self):
        stats, lock, callback = self._make_callback(
            _FakeDetector([(100, 60, 120, 120)]),
            _FakeEyeDetector(),
        )
        errors = []

        def run_frames():
            try:
                for _ in range(5):
                    callback(_make_frame())
            except Exception as error:  # pragma: no cover - failure path
                errors.append(error)

        threads = [threading.Thread(target=run_frames) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        report = video_observer.get_video_report(stats, lock)
        self.assertFalse(errors)
        self.assertEqual(report["frames_analyzed"], 20)
        self.assertEqual(report["face_visibility"], 100)

    def test_large_frames_are_downscaled_before_detection(self):
        detector = _RecordingDetector([(100, 60, 120, 120)])
        with patch.object(video_observer, "MAX_PROCESS_WIDTH", 160):
            stats, lock, callback = self._make_callback(detector, _FakeEyeDetector())
            callback(_make_frame(width=640, height=480))

        self.assertEqual(detector.last_shape[1], 160)
        report = video_observer.get_video_report(stats, lock)
        self.assertEqual(report["frames_analyzed"], 1)

    def test_pdf_does_not_show_zero_metrics_when_detection_unavailable(self):
        session_details = {
            "session": {
                "id": 1,
                "role": "Python Developer",
                "mode": "Video Interview",
                "difficulty": "Intermediate",
                "started_at": "2026-12-02T10:00:00+00:00",
                "duration_seconds": 30.0,
                "total_score": 0.0,
                "communication_score": None,
                "overall_feedback": "",
                "video_observations": {
                    "frames_analyzed": 5,
                    "face_visibility": 0,
                    "centered_framing": 0,
                    "posture_framing": 0,
                    "metrics_available": False,
                    "face_detection_available": False,
                },
            },
            "answers": [],
        }

        pdf_bytes = pdf_report.generate_interview_pdf(session_details)
        document = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        text = "\n".join(page.get_text("text") for page in document)
        document.close()

        self.assertIn("metrics were unavailable", text)
        self.assertNotIn("Face Visibility: 0%", text)

    def test_pdf_uses_face_position_and_size_label(self):
        session_details = {
            "session": {
                "role": "Python Developer",
                "mode": "Video Interview",
                "video_observations": {
                    "frames_analyzed": 1,
                    "face_visibility": 100,
                    "centered_framing": 100,
                    "posture_framing": 100,
                    "metrics_available": True,
                    "face_detection_available": True,
                },
            },
            "answers": [],
        }

        pdf_bytes = pdf_report.generate_interview_pdf(session_details)
        document = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        text = "\n".join(page.get_text("text") for page in document)
        document.close()

        self.assertIn("Face Position & Size: 100%", text)
        self.assertNotIn("Posture Framing", text)


class TestVideoInterviewCameraPath(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_video.db"
        self.data_patcher = patch.object(database, "DATA_DIR", Path(self.temp_dir.name))
        self.db_patcher = patch.object(database, "DB_PATH", self.db_path)
        self.data_patcher.start()
        self.db_patcher.start()
        database.initialize_database()
        self.user = auth.register_user(
            username="video_ui_tester",
            email="video-ui@example.com",
            password="password123",
            full_name="Video UI Tester",
            security_question="What city were you born in?",
            security_answer="Pune",
        )
        _, self.token = auth.login_user("video_ui_tester", "password123")

    def tearDown(self):
        self.data_patcher.stop()
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def test_start_camera_reaches_webrtc_streamer_with_callback(self):
        app_path = str(Path(__file__).resolve().parent.parent / "frontend" / "app.py")

        with patch("frontend.pages.interview_pages.webrtc_streamer") as streamer_mock, patch(
            "frontend.pages.interview_pages.mic_recorder",
            return_value=None,
        ), patch("frontend.pages.interview_pages._render_tts_audio"):
            streamer_mock.return_value = MagicMock(
                state=MagicMock(playing=True),
            )
            at = AppTest.from_file(app_path, default_timeout=15)
            at.run()
            at.session_state["user"] = self.user
            at.session_state["auth_token"] = self.token
            at.session_state["page"] = "Video Interview"
            at.session_state["interview_started"] = True
            at.session_state["mode"] = "Video Interview"
            at.session_state["questions"] = ["Explain Python lists."]
            at.session_state["question_index"] = 0
            at.session_state["camera_permission_granted"] = True
            at.session_state["camera_active"] = True
            at.session_state["video_stats"] = video_observer.init_video_stats()
            at.session_state["video_lock"] = threading.Lock()
            at.run()

        self.assertFalse(at.exception, f"Video Interview raised: {at.exception}")
        streamer_mock.assert_called_once()
        callback = streamer_mock.call_args.kwargs["video_frame_callback"]
        self.assertTrue(callable(callback))


if __name__ == "__main__":
    unittest.main(verbosity=2)
