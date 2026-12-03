
import sqlite3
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

    def test_users_table_is_initialized(self):
        with database.get_connection() as connection:
            table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'users'
                """
            ).fetchone()

            columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(users)")
            }

        self.assertIsNotNone(table)
        self.assertEqual(
            columns,
            {"id", "username", "password_hash", "created_at"}
        )

    def test_interview_sessions_have_user_id_and_index(self):
        with database.get_connection() as connection:
            columns = {
                row["name"]
                for row in connection.execute(
                    "PRAGMA table_info(interview_sessions)"
                )
            }

            index = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'index' AND name = 'idx_sessions_user_id'
                """
            ).fetchone()

        self.assertIn("user_id", columns)
        self.assertIsNotNone(index)

    def test_create_user_and_get_by_username(self):
        password_hash = "pbkdf2_sha256$600000$salt$digest"

        user_id = database.create_user("alice", password_hash)
        user = database.get_user_by_username("alice")

        self.assertEqual(user["id"], user_id)
        self.assertEqual(user["username"], "alice")
        self.assertEqual(user["password_hash"], password_hash)
        self.assertIsNotNone(user["created_at"])

    def test_get_user_by_username_returns_none_when_missing(self):
        self.assertIsNone(database.get_user_by_username("missing"))
        self.assertIsNone(database.get_user_by_username(" "))

    def test_duplicate_username_is_rejected_by_database(self):
        database.create_user("alice", "hash-one")

        with self.assertRaises(sqlite3.IntegrityError):
            database.create_user("alice", "hash-two")

    def test_create_user_rejects_empty_values(self):
        with self.assertRaises(ValueError):
            database.create_user(" ", "hash")

        with self.assertRaises(ValueError):
            database.create_user("alice", "")

    def test_initialize_database_is_idempotent(self):
        user_id = database.create_user("alice", "hash")
        session_id = database.create_interview_session(
            "Python Developer",
            user_id=user_id
        )

        database.initialize_database()

        user = database.get_user_by_username("alice")
        details = database.get_interview_details(session_id)

        self.assertIsNotNone(user)
        self.assertIsNotNone(details)
        self.assertEqual(details["session"]["user_id"], user_id)

    def test_anonymous_session_has_null_user_id(self):
        session_id = database.create_interview_session(
            "Python Developer"
        )

        details = database.get_interview_details(session_id)

        self.assertIsNone(details["session"]["user_id"])

    def test_create_interview_session_with_user(self):
        user_id = database.create_user("alice", "hash")
        session_id = database.create_interview_session(
            "Python Developer",
            user_id=user_id
        )

        details = database.get_interview_details(session_id)

        self.assertEqual(details["session"]["user_id"], user_id)

    def test_invalid_user_id_is_rejected_by_foreign_key(self):
        with self.assertRaises(sqlite3.IntegrityError):
            database.create_interview_session(
                "Python Developer",
                user_id=99999
            )

    def test_get_interview_history_filters_by_user(self):
        alice_id = database.create_user("alice", "hash-a")
        bob_id = database.create_user("bob", "hash-b")

        alice_session = database.create_interview_session(
            "Python Developer",
            user_id=alice_id
        )
        bob_session = database.create_interview_session(
            "Java Developer",
            user_id=bob_id
        )
        database.create_interview_session("Anonymous Role")

        alice_history = database.get_interview_history(user_id=alice_id)
        bob_history = database.get_interview_history(user_id=bob_id)
        all_history = database.get_interview_history()

        self.assertEqual(
            [session["id"] for session in alice_history],
            [alice_session]
        )
        self.assertEqual(
            [session["id"] for session in bob_history],
            [bob_session]
        )
        self.assertEqual(len(all_history), 3)

    def test_get_interview_details_enforces_ownership(self):
        alice_id = database.create_user("alice", "hash-a")
        bob_id = database.create_user("bob", "hash-b")
        anonymous_session = database.create_interview_session(
            "Python Developer"
        )
        alice_session = database.create_interview_session(
            "Python Developer",
            user_id=alice_id
        )

        self.assertIsNotNone(
            database.get_interview_details(
                alice_session,
                user_id=alice_id
            )
        )
        self.assertIsNone(
            database.get_interview_details(
                alice_session,
                user_id=bob_id
            )
        )
        self.assertIsNone(
            database.get_interview_details(
                anonymous_session,
                user_id=alice_id
            )
        )
        self.assertIsNotNone(
            database.get_interview_details(alice_session)
        )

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


    def test_deleting_user_nulls_session_user_id(self):
        user_id = database.create_user("alice", "hash")
        session_id = database.create_interview_session(
            "Python Developer",
            user_id=user_id
        )

        with database.get_connection() as connection:
            connection.execute(
                "DELETE FROM users WHERE id = ?",
                (user_id,)
            )

        details = database.get_interview_details(session_id)

        self.assertIsNotNone(details)
        self.assertIsNone(details["session"]["user_id"])

    def test_interview_sessions_foreign_key_is_set_null(self):
        with database.get_connection() as connection:
            foreign_keys = connection.execute(
                "PRAGMA foreign_key_list(interview_sessions)"
            ).fetchall()

        matching_keys = [
            dict(row)
            for row in foreign_keys
            if row["table"] == "users" and row["from"] == "user_id"
        ]

        self.assertEqual(len(matching_keys), 1)
        self.assertEqual(matching_keys[0]["to"], "id")
        self.assertEqual(matching_keys[0]["on_delete"], "SET NULL")

    def test_sessions_user_id_index_targets_user_id(self):
        with database.get_connection() as connection:
            index_columns = connection.execute(
                "PRAGMA index_info(idx_sessions_user_id)"
            ).fetchall()

        self.assertEqual(
            [row["name"] for row in index_columns],
            ["user_id"]
        )

    def test_users_table_enforces_not_null_credentials(self):
        with database.get_connection() as connection:
            columns = {
                row["name"]: row
                for row in connection.execute(
                    "PRAGMA table_info(users)"
                )
            }

        self.assertEqual(columns["username"]["notnull"], 1)
        self.assertEqual(columns["password_hash"]["notnull"], 1)

    def test_filtered_history_respects_limit_and_excludes_others(self):
        alice_id = database.create_user("alice", "hash-a")
        bob_id = database.create_user("bob", "hash-b")

        alice_sessions = [
            database.create_interview_session(
                "Python Developer",
                user_id=alice_id
            )
            for _ in range(3)
        ]
        bob_sessions = [
            database.create_interview_session(
                "Java Developer",
                user_id=bob_id
            )
            for _ in range(2)
        ]
        anonymous_session = database.create_interview_session(
            "Anonymous Role"
        )

        history = database.get_interview_history(
            limit=2,
            user_id=alice_id
        )
        returned_ids = {session["id"] for session in history}
        excluded_ids = set(bob_sessions) | {anonymous_session}

        self.assertEqual(len(history), 2)
        self.assertTrue(
            all(session["user_id"] == alice_id for session in history)
        )
        self.assertTrue(returned_ids.issubset(set(alice_sessions)))
        self.assertTrue(returned_ids.isdisjoint(excluded_ids))

    def test_owner_can_retrieve_details_and_answers(self):
        user_id = database.create_user("alice", "hash")
        session_id = database.create_interview_session(
            "Python Developer",
            user_id=user_id
        )
        database.save_interview_answer(
            session_id,
            1,
            "What is Python?",
            "Python is a programming language."
        )

        details = database.get_interview_details(
            session_id,
            user_id=user_id
        )

        self.assertIsNotNone(details)
        self.assertEqual(details["session"]["id"], session_id)
        self.assertEqual(details["session"]["user_id"], user_id)
        self.assertEqual(len(details["answers"]), 1)
        self.assertEqual(
            details["answers"][0]["candidate_answer"],
            "Python is a programming language."
        )


class TestDatabaseMigration(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "legacy.db"

        self.data_patcher = patch.object(
            database, "DATA_DIR", Path(self.temp_dir.name)
        )
        self.db_patcher = patch.object(
            database, "DB_PATH", self.db_path
        )

        self.data_patcher.start()
        self.db_patcher.start()

    def tearDown(self):
        self.db_patcher.stop()
        self.data_patcher.stop()
        self.temp_dir.cleanup()

    def _create_legacy_database(self):
        connection = sqlite3.connect(self.db_path)

        try:
            with connection:
                connection.execute("""
                    CREATE TABLE interview_sessions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        role TEXT NOT NULL,
                        started_at TEXT NOT NULL,
                        completed_at TEXT,
                        total_score REAL DEFAULT 0,
                        status TEXT NOT NULL DEFAULT 'in_progress'
                    )
                """)

                connection.execute("""
                    CREATE TABLE interview_answers (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id INTEGER NOT NULL,
                        question_number INTEGER NOT NULL,
                        question TEXT NOT NULL,
                        candidate_answer TEXT,
                        score REAL,
                        rating TEXT,
                        strengths TEXT,
                        improvements TEXT,
                        feedback TEXT,
                        sample_answer TEXT,
                        created_at TEXT NOT NULL
                    )
                """)

                connection.execute(
                    """
                    INSERT INTO interview_sessions (role, started_at)
                    VALUES (?, ?)
                    """,
                    ("Legacy Role", "2026-01-01T00:00:00+00:00")
                )

                connection.execute(
                    """
                    INSERT INTO interview_answers (
                        session_id, question_number, question,
                        candidate_answer, created_at
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        1,
                        1,
                        "Legacy question",
                        "Legacy answer",
                        "2026-01-01T00:00:01+00:00"
                    )
                )
        finally:
            connection.close()

    def test_initialize_migrates_legacy_database_without_data_loss(self):
        self._create_legacy_database()

        database.initialize_database()

        with database.get_connection() as connection:
            table = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name = 'users'
                """
            ).fetchone()

            session_columns = {
                row["name"]: row
                for row in connection.execute(
                    "PRAGMA table_info(interview_sessions)"
                )
            }

            index = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'index' AND name = 'idx_sessions_user_id'
                """
            ).fetchone()

            session = connection.execute(
                "SELECT * FROM interview_sessions WHERE id = 1"
            ).fetchone()

            answer = connection.execute(
                "SELECT * FROM interview_answers WHERE id = 1"
            ).fetchone()

        self.assertIsNotNone(table)
        self.assertIn("user_id", session_columns)
        self.assertEqual(session_columns["user_id"]["notnull"], 0)
        self.assertIsNotNone(index)
        self.assertEqual(session["role"], "Legacy Role")
        self.assertIsNone(session["user_id"])
        self.assertEqual(answer["candidate_answer"], "Legacy answer")

    def test_repeated_initialization_preserves_migrated_data(self):
        self._create_legacy_database()

        database.initialize_database()
        database.initialize_database()

        with database.get_connection() as connection:
            session_count = connection.execute(
                "SELECT COUNT(*) FROM interview_sessions"
            ).fetchone()[0]
            answer_count = connection.execute(
                "SELECT COUNT(*) FROM interview_answers"
            ).fetchone()[0]

        self.assertEqual(session_count, 1)
        self.assertEqual(answer_count, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
