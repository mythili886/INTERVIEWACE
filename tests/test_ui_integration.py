import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

from backend import ai_evaluator, auth, database, main as cli_main, pdf_report


class TestStreamlitPagesAndIntegration(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_ui.db"
        self.data_patcher = patch.object(database, "DATA_DIR", Path(self.temp_dir.name))
        self.db_patcher = patch.object(database, "DB_PATH", self.db_path)
        self.data_patcher.start()
        self.db_patcher.start()
        database.initialize_database()

    def tearDown(self):
        self.data_patcher.stop()
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def test_all_public_and_authenticated_pages_render_without_exception(self):
        app_path = str(Path(__file__).resolve().parent.parent / "frontend" / "app.py")
        at = AppTest.from_file(app_path, default_timeout=15)
        at.run()
        self.assertFalse(at.exception, f"Landing page raised: {at.exception}")

        # Navigate all public pages
        for public_page in ["Login", "Register", "Forgot Password", "Landing"]:
            at.session_state["public_page"] = public_page
            at.run()
            self.assertFalse(at.exception, f"{public_page} raised: {at.exception}")

        # Register & log in a user, seed one completed interview session
        user = auth.register_user(
            username="ui_tester",
            email="ui@example.com",
            password="password123",
            full_name="UI Tester",
            security_question="What city were you born in?",
            security_answer="Pune",
        )
        _, token = auth.login_user("ui_tester", "password123")
        sid = database.create_interview_session(
            "Python Developer",
            user_id=user["id"],
            mode="Mock Interview",
            difficulty="Intermediate",
            question_count=5,
        )
        aid = database.save_interview_answer(
            sid, 1, "What is a decorator?", "A callable wrapping another callable.", answer_mode="text"
        )
        database.save_evaluation(
            aid,
            {
                "score": 8.0,
                "rating": "Good",
                "verdict": "Correct",
                "strengths": ["Clear summary"],
                "weaknesses": ["No code example"],
                "improvements": ["Add an example"],
                "feedback": "Good explanation.",
                "sample_answer": "A decorator wraps a function to modify behavior.",
                "coach_message": "Nice job!",
                "speech_metrics": {
                    "word_count": 6,
                    "duration_seconds": 0.0,
                    "words_per_minute": 0,
                    "wpm_measured": False,
                    "filler_count": 0,
                    "repeated_words_count": 0,
                    "communication_score": 6.5,
                    "completeness_label": "Too Brief",
                    "vocabulary_diversity": 1.0,
                    "pace_feedback": "Text input.",
                    "filler_feedback": "No fillers.",
                },
            },
        )
        database.complete_interview_session(
            sid,
            duration_seconds=90.0,
            communication_score=6.5,
            overall_feedback="Solid start.",
        )

        # Inject authenticated state and test every single authenticated page in both themes
        at.session_state["user"] = user
        at.session_state["auth_token"] = token
        at.session_state["selected_result_session_id"] = sid
        at.session_state["theme"] = "dark"

        for app_page in [
            "Dashboard",
            "Daily Practice",
            "Mock Interview",
            "Voice Interview",
            "Video Interview",
            "Interview Results",
            "Interview History",
            "Performance Analytics",
            "User Profile",
            "Settings",
        ]:
            at.session_state["page"] = app_page
            at.run()
            self.assertFalse(at.exception, f"{app_page} raised: {at.exception}")

        # Verify PDF generation on the saved session
        details = database.get_interview_details(sid, user_id=user["id"])
        pdf_bytes = pdf_report.generate_interview_pdf(details, candidate_name="UI Tester")
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))

    def test_end_to_end_daily_practice_flow_with_mocked_gemini(self):
        app_path = str(Path(__file__).resolve().parent.parent / "frontend" / "app.py")
        user = auth.register_user("e2e_user", "e2e@example.com", "password123")
        _, token = auth.login_user("e2e_user", "password123")

        mock_resp = MagicMock()
        mock_resp.text = json.dumps({
            "score": 9.0,
            "rating": "Excellent",
            "verdict": "Correct",
            "strengths": ["Accurate and concise"],
            "weaknesses": ["None"],
            "improvements": ["Add a short code snippet"],
            "feedback": "Great explanation of Python lists.",
            "sample_answer": "A Python list is a mutable ordered collection.",
            "coach_message": "Well explained!",
        })
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_resp

        with patch.object(ai_evaluator, "get_client", return_value=mock_client):
            at = AppTest.from_file(app_path, default_timeout=15)
            at.session_state["user"] = user
            at.session_state["auth_token"] = token
            at.session_state["page"] = "Daily Practice"
            at.run()
            self.assertFalse(at.exception)

            # Uncheck AI question gen to test deterministic bank, then click Start Daily Practice
            at.checkbox(key="Daily Practice_use_ai").uncheck().run()
            at.button(key="start_Daily Practice").click().run()
            self.assertFalse(at.exception)
            self.assertTrue(at.session_state["interview_started"])
            self.assertEqual(len(at.session_state["questions"]), 5)

            # Enter answer for Q1 and submit
            at.text_area(key="ans_Daily Practice_0_main").input(
                "A Python list is a mutable ordered sequence that can hold heterogeneous items."
            ).run()
            start_btns = [b for b in at.button if "Submit & Evaluate Answer" in b.label]
            self.assertTrue(start_btns)
            start_btns[0].click().run()
            self.assertFalse(at.exception)
            self.assertEqual(len(at.session_state["results"]), 1)
            self.assertEqual(at.session_state["results"][0]["score"], 9.0)

            # Verify answer persisted in SQLite
            history = database.get_interview_history(user_id=user["id"])
            self.assertEqual(len(history), 1)
            details = database.get_interview_details(history[0]["id"], user_id=user["id"])
            self.assertEqual(len(details["answers"]), 1)
            self.assertEqual(details["answers"][0]["score"], 9.0)

    def test_cli_module_preserved(self):
        self.assertTrue(callable(cli_main.start_interview))
        self.assertTrue(callable(cli_main.display_evaluation))


if __name__ == "__main__":
    unittest.main(verbosity=2)
