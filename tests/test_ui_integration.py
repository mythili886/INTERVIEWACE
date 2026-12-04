import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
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

    def test_question_generation_failure_uses_curated_fallback_with_clear_notice(self):
        app_path = str(Path(__file__).resolve().parent.parent / "frontend" / "app.py")
        user = auth.register_user("fallback_user", "fallback@example.com", "password123")
        _, token = auth.login_user("fallback_user", "password123")

        at = AppTest.from_file(app_path, default_timeout=15)
        at.session_state["user"] = user
        at.session_state["auth_token"] = token
        at.session_state["page"] = "Daily Practice"
        at.run()
        self.assertFalse(at.exception)

        at.text_input(key="Daily Practice_candidate_skills").input("Python, SQL").run()
        with patch(
            "backend.questions.ai_generate_questions",
            side_effect=RuntimeError("provider detail"),
        ) as generator:
            at.button(key="start_Daily Practice").click().run()

        generation_context = generator.call_args.kwargs
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["question_source"], "question_bank_fallback")
        self.assertEqual(len(at.session_state["questions"]), 5)
        self.assertEqual(generation_context["mode"], "Daily Practice")
        self.assertEqual(generation_context["experience_level"], "Beginner")
        self.assertEqual(generation_context["candidate_skills"], "Python, SQL")
        self.assertIn("Curated role questions are being used", at.session_state["question_warning"])
        self.assertTrue(
            any("Curated role questions are being used" in item.value for item in at.warning)
        )
        self.assertNotIn("provider detail", at.session_state["question_warning"])

    def test_public_password_recovery_is_disabled_without_verified_delivery(self):
        app_path = str(Path(__file__).resolve().parent.parent / "frontend" / "app.py")
        at = AppTest.from_file(app_path, default_timeout=15)
        at.session_state["public_page"] = "Forgot Password"

        with patch.object(auth, "issue_password_reset_code") as issue_code:
            at.run()

        self.assertFalse(at.exception)
        self.assertEqual(len(at.text_input), 0)
        rendered_text = " ".join(element.value for element in at.info)
        self.assertIn(auth.PASSWORD_RECOVERY_UNAVAILABLE_MESSAGE, rendered_text)
        self.assertFalse(any("Generate Reset Code" in button.label for button in at.button))
        self.assertNotIn("Reset code", rendered_text)
        self.assertNotIn("email was sent", rendered_text.lower())
        issue_code.assert_not_called()

    def test_login_survives_reruns_and_custom_navigation_without_url_token(self):
        app_path = str(Path(__file__).resolve().parent.parent / "frontend" / "app.py")
        auth.register_user("session_user", "session@example.com", "password123")
        at = AppTest.from_file(app_path, default_timeout=15)
        at.session_state["public_page"] = "Login"
        at.run()

        at.text_input[0].input("session_user")
        at.text_input[1].input("password123")
        next(button for button in at.button if button.label == "Sign In").click().run()

        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["user"]["username"], "session_user")
        self.assertTrue(at.session_state["auth_token"])
        self.assertNotIn("token", at.query_params)

        at.run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["user"]["username"], "session_user")

        navigation = next(radio for radio in at.radio if radio.label == "NAVIGATION")
        navigation.set_value("User Profile").run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["page"], "User Profile")
        self.assertEqual(at.session_state["user"]["username"], "session_user")
        self.assertNotIn("token", at.query_params)

    def test_registration_authenticates_without_writing_token_to_url(self):
        app_path = str(Path(__file__).resolve().parent.parent / "frontend" / "app.py")
        at = AppTest.from_file(app_path, default_timeout=15)
        at.session_state["public_page"] = "Register"
        at.run()

        for label, value in (
            ("Full Name", "Test User"),
            ("Username", "register_user"),
            ("Password (min 6 chars)", "password123"),
            ("Email Address", "register@example.com"),
            ("Confirm Password", "password123"),
        ):
            next(widget for widget in at.text_input if widget.label == label).input(value)

        next(button for button in at.button if button.label == "Create Account").click().run()
        self.assertFalse(at.exception)
        self.assertEqual(at.session_state["user"]["username"], "register_user")
        self.assertTrue(at.session_state["auth_token"])
        self.assertNotIn("token", at.query_params)

    def test_legacy_url_token_is_removed_without_restoring_authentication(self):
        app_path = str(Path(__file__).resolve().parent.parent / "frontend" / "app.py")
        auth.register_user("legacy_user", "legacy@example.com", "password123")
        _, token = auth.login_user("legacy_user", "password123")

        at = AppTest.from_file(app_path, default_timeout=15)
        at.query_params["token"] = token
        at.run()

        self.assertFalse(at.exception)
        self.assertIsNone(at.session_state["user"])
        self.assertIsNone(at.session_state["auth_token"])
        self.assertNotIn("token", at.query_params)

    def test_logout_revokes_session_and_clears_auth_state(self):
        app_path = str(Path(__file__).resolve().parent.parent / "frontend" / "app.py")
        user = auth.register_user("logout_user", "logout@example.com", "password123")
        _, token = auth.login_user("logout_user", "password123")

        at = AppTest.from_file(app_path, default_timeout=15)
        at.session_state["user"] = user
        at.session_state["auth_token"] = token
        at.run()
        next(button for button in at.button if "Logout" in button.label).click().run()

        self.assertFalse(at.exception)
        self.assertIsNone(at.session_state["user"])
        self.assertIsNone(at.session_state["auth_token"])
        self.assertNotIn("token", at.query_params)
        self.assertIsNone(auth.verify_session(token))

    def test_cli_module_preserved(self):
        self.assertTrue(callable(cli_main.start_interview))
        self.assertTrue(callable(cli_main.display_evaluation))

    def test_cli_uses_dynamic_questions_and_reports_curated_fallback(self):
        generated_questions = [
            f"How would you test a Python service in scenario {index}?"
            for index in range(1, 6)
        ]
        fallback_notice = "Curated role questions are being used for this interview."
        output = StringIO()
        with (
            patch.object(cli_main, "get_roles", return_value=["Python Developer"]),
            patch.object(
                cli_main,
                "get_interview_questions",
                return_value=(generated_questions, "question_bank_fallback", fallback_notice),
            ) as generator,
            patch("builtins.input", side_effect=["1", "", "", "", "", ""]),
            redirect_stdout(output),
        ):
            cli_main.start_interview()

        self.assertEqual(generator.call_args.kwargs["role"], "Python Developer")
        self.assertEqual(generator.call_args.kwargs["mode"], "CLI Practice")
        self.assertEqual(generator.call_args.kwargs["count"], 5)
        self.assertIn(fallback_notice, output.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
