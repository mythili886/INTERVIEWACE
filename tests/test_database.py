
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend import database


class TestInterviewDatabase(unittest.TestCase):

    def setUp(self):
        # Use a temporary database so real project data is untouched.
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"

        self.data_patcher = patch.object(
            database, "DATA_DIR", Path(self.temp_dir.name)
        )
        self.db_patcher = patch.object(
            database, "DB_PATH", self.db_path
        )

        self.data_patcher.start()
        self.db_patcher.start()

        database.initialize_database()

    def tearDown(self):
        self.data_patcher.stop()
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def test_database_initialization(self):
        self.assertTrue(self.db_path.exists())

    def test_create_interview_session(self):
        session_id = database.create_interview_session(
            "Python Developer"
        )

        details = database.get_interview_details(session_id)

        self.assertIsNotNone(details)
        self.assertEqual(
            details["session"]["role"], "Python Developer"
        )

    def test_empty_role_is_rejected(self):
        with self.assertRaises(ValueError):
            database.create_interview_session(" ")

    def test_save_answer_and_evaluation(self):
        session_id = database.create_interview_session(
            "Python Developer"
        )

        answer_id = database.save_interview_answer(
            session_id,
            1,
            "What is Python?",
            "Python is a programming language."
        )

        evaluation = {
            "score": 8.5,
            "rating": "Good",
            "strengths": ["Clear explanation"],
            "improvements": ["Add examples"],
            "feedback": "Good answer.",
            "sample_answer": "Python is a high-level language."
        }

        database.save_evaluation(answer_id, evaluation)

        details = database.get_interview_details(session_id)
        answer = details["answers"][0]

        self.assertEqual(answer["score"], 8.5)
        self.assertEqual(answer["rating"], "Good")
        self.assertEqual(
            answer["strengths"], ["Clear explanation"]
        )

    def test_complete_session_calculates_average_score(self):
        session_id = database.create_interview_session(
            "Python Developer"
        )

        for number, score in enumerate([8.0, 6.0], start=1):
            answer_id = database.save_interview_answer(
                session_id,
                number,
                f"Question {number}",
                f"Answer {number}"
            )

            database.save_evaluation(
                answer_id,
                {"score": score}
            )

        total_score = database.complete_interview_session(
            session_id
        )

        self.assertEqual(total_score, 7.0)

        details = database.get_interview_details(session_id)
        self.assertEqual(
            details["session"]["status"], "completed"
        )

    def test_get_interview_history(self):
        database.create_interview_session("Java Developer")

        history = database.get_interview_history()

        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["role"], "Java Developer")

    def test_missing_session_returns_none(self):
        details = database.get_interview_details(99999)

        self.assertIsNone(details)

    def test_answer_requires_valid_session(self):
        with self.assertRaises(Exception):
            database.save_interview_answer(
                99999,
                1,
                "Test question",
                "Test answer"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
