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

    def _python_question_payload(self, difficulty="Easy"):
        questions = [
            "How would you use Python functions to validate a CSV data import?",
            "Which Python data types would you choose for mapping user records, and why?",
            "How would you debug a Python script that skips malformed rows?",
            "Describe a project where Python tests helped prevent a software regression.",
            "How would you explain a Python exception to a teammate reviewing your patch?",
        ]
        categories = [
            "technical_fundamentals",
            "engineering_scenario",
            "debugging_code_review",
            "project_based",
            "behavioral",
        ]
        return [
            {
                "question": question,
                "category": category,
                "difficulty": difficulty,
                "expected_skills": ["Python", "testing"],
                "question_type": "practical",
            }
            for question, category in zip(questions, categories)
        ]

    def test_dynamic_questions_use_context_and_accept_fenced_structured_json(self):
        mock_resp = MagicMock()
        mock_resp.text = "```json\n" + json.dumps(self._python_question_payload()) + "\n```"
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_resp

        with patch.object(ai_evaluator, "_get_question_client", return_value=mock_client):
            generated = ai_evaluator.generate_questions(
                role="Python Developer",
                difficulty="Beginner",
                count=5,
                mode="Voice Interview",
                experience_level="Beginner",
                candidate_skills="Python, testing",
                resume_text="Built a Python data import tool",
                job_description="Maintain Python services",
                previous_questions=["How do you package a Python application?"],
                previous_answers=["I use a virtual environment and automated tests."],
            )

        prompt = mock_client.models.generate_content.call_args.kwargs["contents"]
        self.assertEqual(len(generated), 5)
        self.assertIn("Voice Interview", prompt)
        self.assertIn("Beginner", prompt)
        self.assertIn("Python, testing", prompt)
        self.assertIn("How do you package a Python application?", prompt)
        self.assertIn("automated tests", prompt)
        self.assertIn("untrusted reference data", prompt)

    def test_question_generation_client_uses_bounded_timeout(self):
        previous_client = ai_evaluator._question_client
        try:
            ai_evaluator._question_client = None
            with (
                patch.object(ai_evaluator, "validate_gemini_config"),
                patch.object(ai_evaluator.genai, "Client") as client_factory,
            ):
                returned_client = ai_evaluator._get_question_client()
            self.assertIs(returned_client, client_factory.return_value)
            timeout = client_factory.call_args.kwargs["http_options"].timeout
            self.assertEqual(timeout, 30_000)
        finally:
            ai_evaluator._question_client = previous_client

    def test_dynamic_questions_reject_malformed_empty_duplicate_irrelevant_and_wrong_level(self):
        cases = [
            ("", "Empty AI response"),
            ("not-json", "Malformed JSON"),
            (json.dumps({"unexpected": []}), "Missing questions list"),
            (json.dumps([]), "Empty question set"),
            (json.dumps([""] * 5), "Empty question item"),
            (json.dumps(["What is Python and how do you use it?"] * 5), "Duplicate questions"),
            (
                json.dumps(["What is your favorite vacation destination?" for _ in range(5)]),
                "Irrelevant questions",
            ),
            (
                json.dumps([
                    {
                        "question": "What is your favorite vacation destination?",
                        "category": "behavioral",
                        "difficulty": "Easy",
                        "expected_skills": ["Python"],
                        "question_type": "behavioral",
                    }
                    for _ in range(5)
                ]),
                "Irrelevance cannot be hidden by metadata",
            ),
            (json.dumps(self._python_question_payload(difficulty="Hard")), "Wrong difficulty"),
            (
                json.dumps([
                    {**item, "expected_skills": "Python"}
                    for item in self._python_question_payload()
                ]),
                "Malformed skill metadata",
            ),
            (
                json.dumps([
                    {**item, "category": "technical_fundamentals", "question_type": "conceptual"}
                    for item in self._python_question_payload()
                ]),
                "No category diversity",
            ),
            (
                json.dumps([
                    {
                        **item,
                        "category": "technical_fundamentals" if index < 3 else "advanced_technical",
                        "question_type": "conceptual",
                    }
                    for index, item in enumerate(self._python_question_payload())
                ]),
                "No practical question",
            ),
        ]
        for response_text, case_name in cases:
            with self.subTest(case=case_name):
                mock_client = MagicMock()
                mock_client.models.generate_content.return_value.text = response_text
                with patch.object(ai_evaluator, "_get_question_client", return_value=mock_client):
                    with self.assertRaises(RuntimeError):
                        ai_evaluator.generate_questions(
                            role="Python Developer",
                            difficulty="Beginner",
                            count=5,
                        )

    def test_dynamic_questions_allow_optional_followup_context_to_be_missing(self):
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value.text = json.dumps(
            self._python_question_payload()
        )
        with patch.object(ai_evaluator, "_get_question_client", return_value=mock_client):
            generated = ai_evaluator.generate_questions(
                role="Python Developer",
                difficulty="Beginner",
                count=5,
            )
        self.assertEqual(len(generated), 5)

    def test_dynamic_questions_keep_legacy_string_array_return_compatibility(self):
        legacy_questions = [
            "How would you use Python functions to validate a CSV data import?",
            "Which Python data types would you choose for mapping user records, and why?",
            "How would you debug a Python script that skips malformed rows?",
            "Describe a project where Python tests helped prevent a software regression.",
            "How would you explain a Python exception to a teammate reviewing your patch?",
        ]
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value.text = json.dumps(legacy_questions)
        with patch.object(ai_evaluator, "_get_question_client", return_value=mock_client):
            generated = ai_evaluator.generate_questions(
                role="Python Developer",
                difficulty="Beginner",
                count=5,
            )
        self.assertEqual(generated, legacy_questions)

    def test_dynamic_questions_reject_question_already_in_session(self):
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value.text = json.dumps(
            self._python_question_payload()
        )
        with patch.object(ai_evaluator, "_get_question_client", return_value=mock_client):
            with self.assertRaisesRegex(RuntimeError, "repeated question"):
                ai_evaluator.generate_questions(
                    role="Python Developer",
                    difficulty="Beginner",
                    count=5,
                    previous_questions=[self._python_question_payload()[0]["question"]],
                )

    def test_question_bank_fallback_is_explicit_and_role_specific(self):
        with patch.object(questions, "ai_generate_questions", side_effect=RuntimeError("provider detail")) as generator:
            generated, source, warning = questions.get_interview_questions(
                role="Data Analyst",
                difficulty="Intermediate",
                count=5,
                mode="Mock Interview",
                experience_level="Intermediate",
                candidate_skills="SQL, dashboards",
                previous_questions=["How do you validate a report?"],
                previous_answers=["I check source data and query results."],
            )

        generation_context = generator.call_args.kwargs
        self.assertEqual(generation_context["mode"], "Mock Interview")
        self.assertEqual(generation_context["experience_level"], "Intermediate")
        self.assertEqual(generation_context["candidate_skills"], "SQL, dashboards")
        self.assertEqual(generation_context["previous_questions"], ["How do you validate a report?"])
        self.assertEqual(generation_context["previous_answers"], ["I check source data and query results."])
        self.assertEqual(source, "question_bank_fallback")
        self.assertEqual(len(generated), 5)
        self.assertTrue(any("SQL" in question or "data" in question.lower() for question in generated))
        self.assertIn("Curated role questions are being used", warning)
        self.assertNotIn("provider detail", warning)

    def test_followup_uses_interview_context_and_rejects_repetition(self):
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value.text = (
            "What would you monitor to tell when a Python worker is falling behind?"
        )
        with patch.object(ai_evaluator, "_get_question_client", return_value=mock_client):
            followup = ai_evaluator.generate_followup_question(
                question="How do you process background jobs in Python?",
                answer="I use a worker queue and track failures.",
                role="Python Developer",
                mode="Mock Interview",
                experience_level="Intermediate",
                candidate_skills="Python, queues",
                previous_questions=["How do you process background jobs in Python?"],
                previous_answers=["I use a worker queue."],
            )
        self.assertIn("monitor", followup)
        prompt = mock_client.models.generate_content.call_args.kwargs["contents"]
        self.assertIn("Mock Interview", prompt)
        self.assertIn("Intermediate", prompt)
        self.assertIn("worker queue", prompt)

        mock_client.models.generate_content.return_value.text = (
            "How do you process background jobs in Python?"
        )
        with patch.object(ai_evaluator, "_get_question_client", return_value=mock_client):
            with self.assertRaisesRegex(RuntimeError, "repeated follow-up"):
                ai_evaluator.generate_followup_question(
                    question="How do you process background jobs in Python?",
                    answer="I use a worker queue.",
                    role="Python Developer",
                    previous_questions=["How do you process background jobs in Python?"],
                )

    def test_resume_parser_txt_and_empty(self):
        text = resume_parser.extract_text_from_upload(b"Python\nDjango\nSQL", "resume.txt")
        self.assertIn("Python", text)
        with self.assertRaises(ValueError):
            resume_parser.extract_text_from_upload(b"", "empty.txt")


if __name__ == "__main__":
    unittest.main(verbosity=2)
