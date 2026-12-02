import json
import sys
import types
import unittest
from unittest.mock import MagicMock, patch


fake_config = types.ModuleType("backend.config")
fake_config.GEMINI_API_KEY = "test-dummy-key"
fake_config.GEMINI_MODEL = "test-model"

with patch.dict(sys.modules, {"backend.config": fake_config}):
    from backend import ai_evaluator


def make_evaluation(**overrides):
    """Return a valid evaluation payload, with optional overrides."""
    evaluation = {
        "score": 8,
        "rating": "Good",
        "strengths": ["Clear explanation"],
        "improvements": ["Add a concrete example"],
        "feedback": "Accurate answer with room to grow.",
        "sample_answer": "A more complete sample answer.",
    }
    evaluation.update(overrides)
    return evaluation


def make_response(text):
    """Create a minimal Gemini-like response object."""
    return types.SimpleNamespace(text=text)


class TestEvaluateAnswer(unittest.TestCase):

    def setUp(self):
        self.sleep_patcher = patch.object(ai_evaluator.time, "sleep")
        self.mock_sleep = self.sleep_patcher.start()
        self.addCleanup(self.sleep_patcher.stop)

        self.print_patcher = patch("builtins.print")
        self.print_patcher.start()
        self.addCleanup(self.print_patcher.stop)

        self.generate_patcher = patch.object(
            ai_evaluator.client.models, "generate_content"
        )
        self.mock_generate = self.generate_patcher.start()
        self.addCleanup(self.generate_patcher.stop)

    def _assert_generate_called_once(self):
        self.assertEqual(self.mock_generate.call_count, 1)

    def _assert_generate_not_called(self):
        self.assertEqual(self.mock_generate.call_count, 0)

    def test_valid_input_returns_validated_evaluation(self):
        self.mock_generate.return_value = make_response(
            json.dumps(make_evaluation())
        )

        result = ai_evaluator.evaluate_answer(
            "What is Python?", "Python is a language.", "Python Developer"
        )

        self.assertEqual(
            result,
            {
                "score": 8.0,
                "rating": "Good",
                "strengths": ["Clear explanation"],
                "improvements": ["Add a concrete example"],
                "feedback": "Accurate answer with room to grow.",
                "sample_answer": "A more complete sample answer.",
            },
        )
        self._assert_generate_called_once()

    def test_prompt_contains_question_answer_and_role(self):
        self.mock_generate.return_value = make_response(
            json.dumps(make_evaluation())
        )

        ai_evaluator.evaluate_answer(
            "Explain decorators.", "They wrap functions.", "Python Developer"
        )

        prompt = self.mock_generate.call_args.kwargs["contents"]
        self.assertIn("Explain decorators.", prompt)
        self.assertIn("They wrap functions.", prompt)
        self.assertIn("Python Developer", prompt)
        self.assertEqual(
            self.mock_generate.call_args.kwargs["model"],
            "test-model",
        )

    def test_empty_question_is_rejected(self):
        for value in ("", "   ", "\n\t"):
            with self.subTest(question=value):
                with self.assertRaisesRegex(ValueError, "Question"):
                    ai_evaluator.evaluate_answer(
                        value, "Some answer", "Python Developer"
                    )

        self._assert_generate_not_called()

    def test_empty_answer_is_rejected(self):
        for value in ("", "   ", "\n\t"):
            with self.subTest(answer=value):
                with self.assertRaisesRegex(ValueError, "Answer"):
                    ai_evaluator.evaluate_answer(
                        "What is Python?", value, "Python Developer"
                    )

        self._assert_generate_not_called()

    def test_empty_role_is_rejected(self):
        for value in ("", "   ", "\n\t"):
            with self.subTest(role=value):
                with self.assertRaisesRegex(ValueError, "Role"):
                    ai_evaluator.evaluate_answer(
                        "What is Python?", "Some answer", value
                    )

        self._assert_generate_not_called()

    def test_non_string_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            ai_evaluator.evaluate_answer(None, "Some answer", "Python Developer")

        with self.assertRaises(ValueError):
            ai_evaluator.evaluate_answer("What is Python?", None, "Python Developer")

        with self.assertRaises(ValueError):
            ai_evaluator.evaluate_answer("What is Python?", "Some answer", None)

        self._assert_generate_not_called()

    def test_valid_json_response_is_parsed(self):
        self.mock_generate.return_value = make_response(
            json.dumps(make_evaluation(score=7))
        )

        result = ai_evaluator.evaluate_answer(
            "What is Python?", "Python is a language.", "Python Developer"
        )

        self.assertEqual(result["score"], 7.0)
        self.assertEqual(result["rating"], "Good")

    def test_markdown_fenced_json_response_is_parsed(self):
        fenced = f"```json\n{json.dumps(make_evaluation(score=9.5))}\n```"
        self.mock_generate.return_value = make_response(fenced)

        result = ai_evaluator.evaluate_answer(
            "What is Python?", "Python is a language.", "Python Developer"
        )

        self.assertEqual(result["score"], 9.5)

    def test_markdown_fenced_json_without_language_is_parsed(self):
        fenced = f"```\n{json.dumps(make_evaluation(score=6))}\n```"
        self.mock_generate.return_value = make_response(fenced)

        result = ai_evaluator.evaluate_answer(
            "What is Python?", "Python is a language.", "Python Developer"
        )

        self.assertEqual(result["score"], 6.0)

    def test_invalid_json_response_raises_runtime_error(self):
        self.mock_generate.return_value = make_response("This is not JSON.")

        with self.assertRaisesRegex(RuntimeError, "3 attempts"):
            ai_evaluator.evaluate_answer(
                "What is Python?", "Python is a language.", "Python Developer"
            )

        self.assertEqual(
            self.mock_generate.call_count, ai_evaluator.MAX_ATTEMPTS
        )

    def test_empty_json_response_raises_runtime_error(self):
        for value in ("", "   ", "\n"):
            with self.subTest(value=value):
                self.mock_generate.reset_mock()
                self.mock_generate.return_value = make_response(value)

                with self.assertRaisesRegex(RuntimeError, "empty response"):
                    ai_evaluator.evaluate_answer(
                        "What is Python?",
                        "Python is a language.",
                        "Python Developer",
                    )

                self.assertEqual(
                    self.mock_generate.call_count,
                    ai_evaluator.MAX_ATTEMPTS,
                )

    def test_missing_response_text_raises_runtime_error(self):
        self.mock_generate.return_value = types.SimpleNamespace()

        with self.assertRaisesRegex(RuntimeError, "empty response"):
            ai_evaluator.evaluate_answer(
                "What is Python?", "Python is a language.", "Python Developer"
            )

        self.assertEqual(
            self.mock_generate.call_count, ai_evaluator.MAX_ATTEMPTS
        )

    def test_none_response_text_raises_runtime_error(self):
        self.mock_generate.return_value = make_response(None)

        with self.assertRaisesRegex(RuntimeError, "empty response"):
            ai_evaluator.evaluate_answer(
                "What is Python?", "Python is a language.", "Python Developer"
            )

        self.assertEqual(
            self.mock_generate.call_count, ai_evaluator.MAX_ATTEMPTS
        )

    def test_each_missing_required_field_is_rejected(self):
        for field in ai_evaluator.REQUIRED_FIELDS:
            with self.subTest(field=field):
                self.mock_generate.reset_mock()
                payload = make_evaluation()
                del payload[field]
                self.mock_generate.return_value = make_response(
                    json.dumps(payload)
                )

                with self.assertRaisesRegex(RuntimeError, field):
                    ai_evaluator.evaluate_answer(
                        "What is Python?",
                        "Python is a language.",
                        "Python Developer",
                    )

                self.assertEqual(
                    self.mock_generate.call_count,
                    ai_evaluator.MAX_ATTEMPTS,
                )

    def test_non_object_json_is_rejected(self):
        for payload in ("[]", '"a string"', "123", "null"):
            with self.subTest(payload=payload):
                self.mock_generate.reset_mock()
                self.mock_generate.return_value = make_response(payload)

                with self.assertRaisesRegex(RuntimeError, "JSON object"):
                    ai_evaluator.evaluate_answer(
                        "What is Python?",
                        "Python is a language.",
                        "Python Developer",
                    )

                self.assertEqual(
                    self.mock_generate.call_count,
                    ai_evaluator.MAX_ATTEMPTS,
                )

    def test_non_numeric_score_is_rejected(self):
        for value in ("8", None, [], {}, "abc"):
            with self.subTest(score=value):
                self.mock_generate.reset_mock()
                self.mock_generate.return_value = make_response(
                    json.dumps(make_evaluation(score=value))
                )

                with self.assertRaisesRegex(RuntimeError, "numeric"):
                    ai_evaluator.evaluate_answer(
                        "What is Python?",
                        "Python is a language.",
                        "Python Developer",
                    )

                self.assertEqual(
                    self.mock_generate.call_count,
                    ai_evaluator.MAX_ATTEMPTS,
                )

    def test_score_outside_range_is_rejected(self):
        for value in (-0.1, -1, 10.1, 11):
            with self.subTest(score=value):
                self.mock_generate.reset_mock()
                self.mock_generate.return_value = make_response(
                    json.dumps(make_evaluation(score=value))
                )

                with self.assertRaisesRegex(RuntimeError, "between 0 and 10"):
                    ai_evaluator.evaluate_answer(
                        "What is Python?",
                        "Python is a language.",
                        "Python Developer",
                    )

                self.assertEqual(
                    self.mock_generate.call_count,
                    ai_evaluator.MAX_ATTEMPTS,
                )

    def test_non_finite_score_is_rejected(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(score=value):
                self.mock_generate.reset_mock()
                self.mock_generate.return_value = make_response(
                    json.dumps(make_evaluation(score=value), allow_nan=True)
                )

                with self.assertRaisesRegex(RuntimeError, "finite"):
                    ai_evaluator.evaluate_answer(
                        "What is Python?",
                        "Python is a language.",
                        "Python Developer",
                    )

                self.assertEqual(
                    self.mock_generate.call_count,
                    ai_evaluator.MAX_ATTEMPTS,
                )

    def test_score_boundaries_are_accepted(self):
        for value in (0, 10):
            with self.subTest(score=value):
                self.mock_generate.reset_mock()
                self.mock_generate.return_value = make_response(
                    json.dumps(make_evaluation(score=value))
                )

                result = ai_evaluator.evaluate_answer(
                    "What is Python?",
                    "Python is a language.",
                    "Python Developer",
                )

                self.assertEqual(result["score"], float(value))

    def test_boolean_score_is_rejected(self):
        for value in (True, False):
            with self.subTest(score=value):
                self.mock_generate.reset_mock()
                self.mock_generate.return_value = make_response(
                    json.dumps(make_evaluation(score=value))
                )

                with self.assertRaisesRegex(RuntimeError, "numeric"):
                    ai_evaluator.evaluate_answer(
                        "What is Python?",
                        "Python is a language.",
                        "Python Developer",
                    )

                self.assertEqual(
                    self.mock_generate.call_count,
                    ai_evaluator.MAX_ATTEMPTS,
                )

    def test_non_string_rating_is_rejected(self):
        for value in ("", "   ", None, 5, []):
            with self.subTest(rating=value):
                self.mock_generate.reset_mock()
                self.mock_generate.return_value = make_response(
                    json.dumps(make_evaluation(rating=value))
                )

                with self.assertRaisesRegex(RuntimeError, "rating"):
                    ai_evaluator.evaluate_answer(
                        "What is Python?",
                        "Python is a language.",
                        "Python Developer",
                    )

                self.assertEqual(
                    self.mock_generate.call_count,
                    ai_evaluator.MAX_ATTEMPTS,
                )

    def test_invalid_strengths_type_is_rejected(self):
        for value in ("Good", [], None, [1], ["ok", " "]):
            with self.subTest(strengths=value):
                self.mock_generate.reset_mock()
                self.mock_generate.return_value = make_response(
                    json.dumps(make_evaluation(strengths=value))
                )

                with self.assertRaisesRegex(RuntimeError, "strengths"):
                    ai_evaluator.evaluate_answer(
                        "What is Python?",
                        "Python is a language.",
                        "Python Developer",
                    )

                self.assertEqual(
                    self.mock_generate.call_count,
                    ai_evaluator.MAX_ATTEMPTS,
                )

    def test_invalid_improvements_type_is_rejected(self):
        for value in ("Good", [], None, [1], ["ok", " "]):
            with self.subTest(improvements=value):
                self.mock_generate.reset_mock()
                self.mock_generate.return_value = make_response(
                    json.dumps(make_evaluation(improvements=value))
                )

                with self.assertRaisesRegex(RuntimeError, "improvements"):
                    ai_evaluator.evaluate_answer(
                        "What is Python?",
                        "Python is a language.",
                        "Python Developer",
                    )

                self.assertEqual(
                    self.mock_generate.call_count,
                    ai_evaluator.MAX_ATTEMPTS,
                )

    def test_missing_feedback_is_rejected(self):
        for value in ("", "   ", None, 5):
            with self.subTest(feedback=value):
                self.mock_generate.reset_mock()
                self.mock_generate.return_value = make_response(
                    json.dumps(make_evaluation(feedback=value))
                )

                with self.assertRaisesRegex(RuntimeError, "feedback"):
                    ai_evaluator.evaluate_answer(
                        "What is Python?",
                        "Python is a language.",
                        "Python Developer",
                    )

                self.assertEqual(
                    self.mock_generate.call_count,
                    ai_evaluator.MAX_ATTEMPTS,
                )

    def test_missing_sample_answer_is_rejected(self):
        for value in ("", "   ", None, 5):
            with self.subTest(sample_answer=value):
                self.mock_generate.reset_mock()
                self.mock_generate.return_value = make_response(
                    json.dumps(make_evaluation(sample_answer=value))
                )

                with self.assertRaisesRegex(RuntimeError, "sample_answer"):
                    ai_evaluator.evaluate_answer(
                        "What is Python?",
                        "Python is a language.",
                        "Python Developer",
                    )

                self.assertEqual(
                    self.mock_generate.call_count,
                    ai_evaluator.MAX_ATTEMPTS,
                )

    def test_successful_retry_after_temporary_failure(self):
        self.mock_generate.side_effect = [
            RuntimeError("Temporary API failure"),
            make_response(json.dumps(make_evaluation(score=7.5))),
        ]

        result = ai_evaluator.evaluate_answer(
            "What is Python?", "Python is a language.", "Python Developer"
        )

        self.assertEqual(result["score"], 7.5)
        self.assertEqual(self.mock_generate.call_count, 2)
        self.mock_sleep.assert_called_once()

    def test_successful_retry_after_invalid_response(self):
        self.mock_generate.side_effect = [
            make_response("not json"),
            make_response(json.dumps(make_evaluation(score=6))),
        ]

        result = ai_evaluator.evaluate_answer(
            "What is Python?", "Python is a language.", "Python Developer"
        )

        self.assertEqual(result["score"], 6.0)
        self.assertEqual(self.mock_generate.call_count, 2)

    def test_final_failure_after_all_retry_attempts(self):
        self.mock_generate.side_effect = RuntimeError("API unavailable")

        with self.assertRaisesRegex(RuntimeError, "3 attempts"):
            ai_evaluator.evaluate_answer(
                "What is Python?", "Python is a language.", "Python Developer"
            )

        self.assertEqual(
            self.mock_generate.call_count, ai_evaluator.MAX_ATTEMPTS
        )
        self.assertEqual(
            self.mock_sleep.call_count, ai_evaluator.MAX_ATTEMPTS - 1
        )

    def test_invalid_input_does_not_trigger_retries(self):
        with self.assertRaises(ValueError):
            ai_evaluator.evaluate_answer("", "answer", "Python Developer")

        self._assert_generate_not_called()
        self.mock_sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
