import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend import auth, database


class TestAuthAndUserScoping(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_auth.db"
        self.data_patcher = patch.object(database, "DATA_DIR", Path(self.temp_dir.name))
        self.db_patcher = patch.object(database, "DB_PATH", self.db_path)
        self.data_patcher.start()
        self.db_patcher.start()
        database.initialize_database()

    def tearDown(self):
        self.data_patcher.stop()
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def test_register_and_login_with_hashed_password(self):
        user = auth.register_user(
            username="alice_dev",
            email="Alice@Example.com",
            password="securePassword123",
            full_name="Alice Dev",
            security_question="What city were you born in?",
            security_answer="Bengaluru",
        )
        self.assertEqual(user["username"], "alice_dev")
        self.assertEqual(user["email"], "alice@example.com")
        self.assertNotIn("password_hash", user)

        raw = database.get_user_by_id(user["id"])
        self.assertNotEqual(raw["password_hash"], "securePassword123")
        self.assertTrue(raw["password_hash"].startswith("pbkdf2_sha256$"))

        logged_in, token = auth.login_user("alice@example.com", "securePassword123")
        self.assertEqual(logged_in["id"], user["id"])
        self.assertIsNotNone(auth.verify_session(token))

        auth.logout_user(token)
        self.assertIsNone(auth.verify_session(token))

    def test_wrong_password_rejected(self):
        auth.register_user("bob", "bob@example.com", "password123")
        with self.assertRaises(ValueError):
            auth.login_user("bob", "wrongpass")

    def test_password_reset_via_security_answer_and_code(self):
        auth.register_user(
            username="charlie",
            email="charlie@example.com",
            password="oldpassword",
            security_question="First pet?",
            security_answer="Rex",
        )
        auth.reset_password_with_security_answer("charlie@example.com", "rex", "newpass456")
        user, _ = auth.login_user("charlie", "newpass456")
        self.assertEqual(user["username"], "charlie")

        code = auth.issue_password_reset_code("charlie@example.com")
        auth.reset_password_with_code("charlie@example.com", code, "finalpass789")
        user2, _ = auth.login_user("charlie@example.com", "finalpass789")
        self.assertEqual(user2["username"], "charlie")

        with self.assertRaises(ValueError):
            auth.reset_password_with_code("charlie@example.com", code, "reusedcode999")

    def test_user_scoping_isolates_sessions(self):
        u1 = auth.register_user("user1", "u1@example.com", "pass1234")
        u2 = auth.register_user("user2", "u2@example.com", "pass1234")

        s1 = database.create_interview_session("Python Developer", user_id=u1["id"])
        s2 = database.create_interview_session("Java Developer", user_id=u2["id"])

        u1_history = database.get_interview_history(user_id=u1["id"])
        self.assertEqual(len(u1_history), 1)
        self.assertEqual(u1_history[0]["id"], s1)

        self.assertIsNotNone(database.get_interview_details(s1, user_id=u1["id"]))
        self.assertIsNone(database.get_interview_details(s2, user_id=u1["id"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
