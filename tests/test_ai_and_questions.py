import json
import unittest
from unittest.mock import MagicMock, patch

from backend import ai_evaluator, questions, resume_parser


class TestQuestionsAndEvaluator(unittest.TestCase):

    def test_roles_and_difficulty_mapping(self):
        roles = questions.get_roles()
        self.assertEqual(
            roles,
            ["Python Developer", "Java Developer", "Web Developer", "Data Analyst"],
        )
        for role in roles:
            for diff in ["Beginner", "Intermediate", "Advanced", "Easy", "Medium", "Hard"]:
                qs = questions.get_questions(role, diff, count=10)
                self.assertEqual(len(qs), 10)

    def test_mock_questions_backward_compatible(self):
        qs = questions.get_mock_questions("Python Developer")
        self.assertEqual(len(qs), 5)
        qs_10 = questions.get_mock_questions("Python Developer", "Advanced", count=8)
        self.assertEqual(len(qs_10), 8)

    def test_evaluate_answer_valid_json(self):
        mock_resp = MagicMock()
        mock_resp.text = json.dumps({
            "score": 8.5,
            "rating": "Good",
            "verdict": "Correct",
            "strengths": ["Accurate definition"],
            "weaknesses": ["Missing example"],
            "improvements": ["Add a code snippet"],
            "feedback": "Solid explanation.",
            "sample_answer": "A list is mutable while a tuple is immutable.",
            "coach_message": "Good explanation! Try adding a quick example.",
        })
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_resp

        with patch.object(ai_evaluator, "get_client", return_value=mock_client):
            result = ai_evaluator.evaluate_answer(
                "List vs tuple?",
                "Lists are mutable, tuples are immutable.",
                "Python Developer",
                difficulty="Intermediate",
            )

        self.assertEqual(result["score"], 8.5)
        self.assertEqual(result["verdict"], "Correct")
        self.assertEqual(result["weaknesses"], ["Missing example"])

    def test_evaluate_answer_raises_on_api_failure(self):
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = RuntimeError("API down")

        with patch.object(ai_evaluator, "get_client", return_value=mock_client):
            with self.assertRaises(RuntimeError):
                ai_evaluator.evaluate_answer("What is Python?", "A language", "Python Developer")

    def test_empty_answer_rejected(self):
        with self.assertRaises(ValueError):
            ai_evaluator.evaluate_answer("Q?", "   ", "Python Developer")

    def test_resume_parser_txt_and_empty(self):
        text = resume_parser.extract_text_from_upload(b"Python\nDjango\nSQL", "resume.txt")
        self.assertIn("Python", text)
        with self.assertRaises(ValueError):
            resume_parser.extract_text_from_upload(b"", "empty.txt")


if __name__ == "__main__":
    unittest.main(verbosity=2)
