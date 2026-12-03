import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

fake_config = types.ModuleType("backend.config")
fake_config.GEMINI_API_KEY = "test-dummy-key"
fake_config.GEMINI_MODEL = "test-model"

with patch.dict(sys.modules, {"backend.config": fake_config}):
    from backend import database
    from backend import main
    from backend.questions import get_questions


def make_evaluation(score=8.0, **overrides):
    evaluation = {
        "score": float(score),
        "rating": "Good",
        "strengths": ["Clear explanation"],
        "improvements": ["Add examples"],
        "feedback": "Good answer overall.",
        "sample_answer": "A stronger sample answer.",
    }
    evaluation.update(overrides)
    return evaluation


class MainInterviewTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.data_patcher = patch.object(
            database, "DATA_DIR", Path(self.temp_dir.name)
        )
        self.db_patcher = patch.object(
            database, "DB_PATH", Path(self.temp_dir.name) / "test.db"
        )
        self.data_patcher.start()
        self.db_patcher.start()
        self.addCleanup(self.db_patcher.stop)
        self.addCleanup(self.data_patcher.stop)

    def _run_interview(
        self,
        inputs,
        questions=None,
        evaluation_side_effect=None,
        evaluation_return=None,
    ):
        if questions is not None:
            questions_patcher = patch.object(
                main, "get_questions", return_value=questions
            )
            questions_patcher.start()
            self.addCleanup(questions_patcher.stop)

        input_patcher = patch("builtins.input", side_effect=inputs)
        self.mock_input = input_patcher.start()
        self.addCleanup(input_patcher.stop)

        print_patcher = patch("builtins.print")
        self.mock_print = print_patcher.start()
        self.addCleanup(print_patcher.stop)

        evaluate_patcher = patch.object(main, "evaluate_answer")
        self.mock_evaluate = evaluate_patcher.start()
        self.addCleanup(evaluate_patcher.stop)

        if evaluation_side_effect is not None:
            self.mock_evaluate.side_effect = evaluation_side_effect
        elif evaluation_return is not None:
            self.mock_evaluate.return_value = evaluation_return
        else:
            self.mock_evaluate.return_value = make_evaluation()

        main.start_interview()
        return self._printed_output()

    def _printed_output(self):
        return "\n".join(
            " ".join(str(arg) for arg in call.args)
            for call in self.mock_print.call_args_list
        )

    def test_successful_complete_interview_with_five_answers(self):
        scores = [8.0, 7.0, 6.0, 5.0, 4.0]
        answers = [f"Answer {i}" for i in range(1, 6)]
        evaluations = [make_evaluation(score=score) for score in scores]
        expected_questions = get_questions("Python Developer")
        original_complete = main.complete_interview_session

        with patch.object(
            main, "complete_interview_session", wraps=original_complete
        ) as mock_complete:
            output = self._run_interview(
                ["1"] + answers,
                evaluation_side_effect=evaluations,
            )
            mock_complete.assert_called_once()

        self.assertIn("Total Score: 30.0/50", output)
        self.assertEqual(self.mock_evaluate.call_count, 5)
        for index, call in enumerate(self.mock_evaluate.call_args_list):
            self.assertEqual(
                call.args,
                (expected_questions[index], answers[index], "Python Developer"),
            )

        history = database.get_interview_history()
        self.assertEqual(len(history), 1)
        session = history[0]
        self.assertEqual(session["role"], "Python Developer")
        self.assertEqual(session["status"], "completed")
        self.assertIsNotNone(session["completed_at"])
        self.assertEqual(session["total_score"], 6.0)

        details = database.get_interview_details(session["id"])
        self.assertEqual(len(details["answers"]), 5)
        self.assertEqual(
            [answer["candidate_answer"] for answer in details["answers"]],
            answers,
        )
        self.assertEqual(
            [answer["score"] for answer in details["answers"]],
            scores,
        )

    def test_session_created_after_valid_role_selection(self):
        original_create = main.create_interview_session

        with patch.object(
            main, "create_interview_session", wraps=original_create
        ) as mock_create:
            output = self._run_interview(
                ["1", "Answer"],
                questions=["Question?"],
            )
            mock_create.assert_called_once_with("Python Developer")

        history = database.get_interview_history()
        self.assertEqual(len(history), 1)
        self.assertIn("Total Score: 8.0/50", output)

    def test_answer_is_saved_before_evaluation(self):
        def evaluate_side_effect(question, answer, role):
            history = database.get_interview_history()
            self.assertEqual(len(history), 1)
            details = database.get_interview_details(history[0]["id"])
            self.assertEqual(len(details["answers"]), 1)
            self.assertEqual(details["answers"][0]["candidate_answer"], answer)
            self.assertEqual(details["answers"][0]["question"], question)
            return make_evaluation(score=8.0)

        self._run_interview(
            ["1", "Answer 1"],
            questions=["Question?"],
            evaluation_side_effect=evaluate_side_effect,
        )

        self.mock_evaluate.assert_called_once()

    def test_each_evaluation_saved_against_correct_answer_id(self):
        original_save_evaluation = main.save_evaluation
        saved = []

        def save_evaluation_spy(answer_id, evaluation):
            saved.append((answer_id, evaluation["score"]))
            return original_save_evaluation(answer_id, evaluation)

        with patch.object(
            main, "save_evaluation", side_effect=save_evaluation_spy
        ):
            self._run_interview(
                ["1", "Answer 1", "Answer 2"],
                questions=["Q1", "Q2"],
                evaluation_side_effect=[
                    make_evaluation(score=9.0),
                    make_evaluation(score=7.0),
                ],
            )

        history = database.get_interview_history()
        details = database.get_interview_details(history[0]["id"])
        answer_ids = [answer["id"] for answer in details["answers"]]
        self.assertEqual(saved, [(answer_ids[0], 9.0), (answer_ids[1], 7.0)])

    def test_empty_answers_are_skipped_and_not_persisted(self):
        output = self._run_interview(
            ["1", "", "Answer 2"],
            questions=["Q1", "Q2"],
            evaluation_side_effect=[make_evaluation(score=9.0)],
        )

        self.assertIn("Answer cannot be empty. Skipping evaluation.", output)
        self.assertEqual(self.mock_evaluate.call_count, 1)
        history = database.get_interview_history()
        details = database.get_interview_details(history[0]["id"])
        self.assertEqual(len(details["answers"]), 1)
        self.assertEqual(details["answers"][0]["question_number"], 2)
        self.assertEqual(details["answers"][0]["candidate_answer"], "Answer 2")
        self.assertIn("Total Score: 9.0/50", output)

    def test_evaluation_failure_preserves_answer_without_evaluation_or_score(self):
        with patch.object(main, "save_evaluation") as mock_save_evaluation:
            output = self._run_interview(
                ["1", "Answer 1"],
                questions=["Q1"],
                evaluation_side_effect=RuntimeError("Gemini unavailable"),
            )
            mock_save_evaluation.assert_not_called()

        self.assertIn("Evaluation failed", output)
        history = database.get_interview_history()
        session = history[0]
        details = database.get_interview_details(session["id"])
        answer = details["answers"][0]
        self.assertEqual(answer["candidate_answer"], "Answer 1")
        self.assertIsNone(answer["score"])
        self.assertIsNone(answer["rating"])
        self.assertEqual(session["status"], "completed")
        self.assertEqual(session["total_score"], 0.0)
        self.assertIn("Total Score: 0/50", output)

    def test_evaluation_failure_does_not_prevent_later_questions(self):
        output = self._run_interview(
            ["1", "Answer 1", "Answer 2"],
            questions=["Q1", "Q2"],
            evaluation_side_effect=[
                RuntimeError("Evaluation failed"),
                make_evaluation(score=9.0),
            ],
        )

        self.assertEqual(self.mock_evaluate.call_count, 2)
        history = database.get_interview_history()
        session = history[0]
        details = database.get_interview_details(session["id"])
        self.assertEqual([answer["score"] for answer in details["answers"]], [None, 9.0])
        self.assertEqual(session["status"], "completed")
        self.assertIn("Total Score: 9.0/50", output)

    def test_invalid_numeric_input_does_not_create_session(self):
        with patch.object(main, "create_interview_session") as mock_create:
            output = self._run_interview(["abc"])
            mock_create.assert_not_called()

        self.assertIn("Please enter a valid number.", output)
        self.assertEqual(database.get_interview_history(), [])
        self.mock_evaluate.assert_not_called()

    def test_invalid_role_selection_does_not_create_session(self):
        with patch.object(main, "create_interview_session") as mock_create:
            output = self._run_interview(["99"])
            mock_create.assert_not_called()

        self.assertIn("Invalid role selection.", output)
        self.assertEqual(database.get_interview_history(), [])
        self.mock_evaluate.assert_not_called()

    def test_database_initialization_failure_is_handled(self):
        with patch.object(
            main, "initialize_database",
            side_effect=sqlite3.OperationalError("boom"),
        ):
            output = self._run_interview([])

        self.assertIn("Database initialization failed", output)
        self.mock_input.assert_not_called()
        self.mock_evaluate.assert_not_called()

    def test_answer_save_failure_is_not_treated_as_evaluation_failure(self):
        with patch.object(
            main, "save_interview_answer",
            side_effect=sqlite3.OperationalError("disk full"),
        ) as mock_save_answer:
            output = self._run_interview(["1", "Answer 1"], questions=["Q1"])
            mock_save_answer.assert_called_once()

        self.mock_evaluate.assert_not_called()
        self.assertIn("Could not save your answer", output)
        self.assertNotIn("Evaluation failed", output)
        history = database.get_interview_history()
        session = history[0]
        details = database.get_interview_details(session["id"])
        self.assertEqual(details["answers"], [])
        self.assertEqual(session["status"], "completed")
        self.assertIn("Total Score: 0/50", output)

    def test_evaluation_save_failure_is_not_treated_as_evaluation_failure(self):
        with patch.object(
            main, "save_evaluation",
            side_effect=ValueError("Answer ID 1 was not found."),
        ) as mock_save_evaluation:
            output = self._run_interview(["1", "Answer 1"], questions=["Q1"])
            mock_save_evaluation.assert_called_once()

        self.mock_evaluate.assert_called_once()
        self.assertIn("evaluation could not be saved", output)
        self.assertNotIn("Evaluation failed", output)
        self.assertNotIn("AI FEEDBACK", output)
        self.assertNotIn("Please enter a valid number.", output)
        history = database.get_interview_history()
        session = history[0]
        details = database.get_interview_details(session["id"])
        self.assertIsNone(details["answers"][0]["score"])
        self.assertEqual(session["status"], "completed")
        self.assertIn("Total Score: 0/50", output)

    def test_ctrl_c_does_not_complete_session(self):
        original_complete = main.complete_interview_session

        with patch.object(
            main, "complete_interview_session", wraps=original_complete
        ) as mock_complete:
            output = self._run_interview(
                ["1", "Answer 1"],
                questions=["Q1"],
                evaluation_side_effect=KeyboardInterrupt(),
            )
            mock_complete.assert_not_called()

        self.assertIn("Interview cancelled.", output)
        history = database.get_interview_history()
        session = history[0]
        self.assertEqual(session["status"], "in_progress")
        self.assertIsNone(session["completed_at"])
        details = database.get_interview_details(session["id"])
        self.assertEqual(details["answers"][0]["candidate_answer"], "Answer 1")

    def test_session_creation_failure_is_handled(self):
        with patch.object(
            main, "create_interview_session",
            side_effect=sqlite3.OperationalError("disk full"),
        ) as mock_create:
            output = self._run_interview(["1"], questions=["Q1"])
            mock_create.assert_called_once_with("Python Developer")

        self.assertIn("Could not start an interview session", output)
        self.assertEqual(self.mock_input.call_count, 1)
        self.mock_evaluate.assert_not_called()
        self.assertEqual(database.get_interview_history(), [])

    def test_session_completion_failure_is_handled(self):
        with patch.object(
            main, "complete_interview_session",
            side_effect=sqlite3.OperationalError("disk full"),
        ) as mock_complete:
            output = self._run_interview(["1", "Answer 1"], questions=["Q1"])
            mock_complete.assert_called_once()

        self.assertIn("could not be marked as completed", output)
        self.assertIn("Total Score: 8.0/50", output)
        history = database.get_interview_history()
        session = history[0]
        self.assertEqual(session["status"], "in_progress")
        self.assertIsNone(session["completed_at"])


if __name__ == "__main__":
    unittest.main()
