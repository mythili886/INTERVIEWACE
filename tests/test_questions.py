import unittest

from backend.questions import QUESTION_BANK, get_questions, get_roles


EXPECTED_ROLES = [
    "Python Developer",
    "Java Developer",
    "Web Developer",
    "Data Analyst",
]


class TestGetRoles(unittest.TestCase):

    def test_returns_all_supported_roles(self):
        self.assertEqual(get_roles(), EXPECTED_ROLES)

    def test_each_role_has_questions(self):
        for role in get_roles():
            with self.subTest(role=role):
                self.assertIn(role, QUESTION_BANK)
                self.assertGreater(len(QUESTION_BANK[role]), 0)

    def test_returns_a_new_list(self):
        roles = get_roles()
        roles.append("Unexpected Role")

        self.assertEqual(get_roles(), EXPECTED_ROLES)


class TestGetQuestions(unittest.TestCase):

    def test_retrieves_questions_for_each_supported_role(self):
        for role in EXPECTED_ROLES:
            with self.subTest(role=role):
                questions = get_questions(role)

                self.assertEqual(len(questions), 5)
                self.assertEqual(questions, QUESTION_BANK[role][:5])

    def test_default_count_is_five(self):
        questions = get_questions("Python Developer")

        self.assertEqual(len(questions), 5)

    def test_retrieves_fewer_questions(self):
        for count in (1, 2, 3, 4):
            with self.subTest(count=count):
                questions = get_questions("Python Developer", count=count)

                self.assertEqual(len(questions), count)

    def test_requests_more_questions_than_available(self):
        questions = get_questions("Python Developer", count=100)

        self.assertEqual(len(questions), len(QUESTION_BANK["Python Developer"]))
        self.assertEqual(questions, QUESTION_BANK["Python Developer"])

    def test_preserves_question_order(self):
        questions = get_questions("Java Developer", count=3)

        self.assertEqual(questions, QUESTION_BANK["Java Developer"][:3])

    def test_questions_are_unique_in_bank(self):
        for role in EXPECTED_ROLES:
            with self.subTest(role=role):
                questions = QUESTION_BANK[role]
                self.assertEqual(len(questions), len(set(questions)))

    def test_strips_surrounding_whitespace_from_role(self):
        questions = get_questions("  Python Developer  ")

        self.assertEqual(questions, QUESTION_BANK["Python Developer"][:5])

    def test_unknown_role_is_rejected(self):
        for role in ("DevOps Engineer", "python developer", "Unknown"):
            with self.subTest(role=role):
                with self.assertRaisesRegex(ValueError, "Invalid role"):
                    get_questions(role)

    def test_empty_role_is_rejected(self):
        for role in ("", "   ", "\n\t"):
            with self.subTest(role=role):
                with self.assertRaisesRegex(ValueError, "Role"):
                    get_questions(role)

    def test_non_string_role_is_rejected(self):
        for role in (None, 42, ["Python Developer"]):
            with self.subTest(role=role):
                with self.assertRaises(ValueError):
                    get_questions(role)

    def test_zero_count_is_rejected(self):
        for role in EXPECTED_ROLES:
            with self.subTest(role=role):
                with self.assertRaisesRegex(ValueError, "at least 1"):
                    get_questions(role, count=0)

    def test_negative_count_is_rejected(self):
        for count in (-1, -5, -100):
            with self.subTest(count=count):
                with self.assertRaisesRegex(ValueError, "at least 1"):
                    get_questions("Python Developer", count=count)

    def test_non_integer_count_is_rejected(self):
        for count in (1.5, 2.0, "5", None, [5], True, False):
            with self.subTest(count=count):
                with self.assertRaisesRegex(ValueError, "positive integer"):
                    get_questions("Python Developer", count=count)

    def test_retrieval_does_not_modify_question_bank(self):
        snapshot = {role: list(questions) for role, questions in QUESTION_BANK.items()}

        for role in EXPECTED_ROLES:
            get_questions(role, count=3)
            get_questions(role, count=100)

        self.assertEqual(
            {role: list(questions) for role, questions in QUESTION_BANK.items()},
            snapshot,
        )

    def test_mutating_returned_questions_does_not_affect_bank(self):
        questions = get_questions("Web Developer", count=5)
        original_first_question = QUESTION_BANK["Web Developer"][0]

        questions[0] = "A modified question"
        questions.append("An extra question")

        self.assertEqual(
            QUESTION_BANK["Web Developer"][0], original_first_question
        )
        self.assertEqual(len(QUESTION_BANK["Web Developer"]), 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
