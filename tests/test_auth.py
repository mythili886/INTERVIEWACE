import secrets
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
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

    def test_expired_session_token_is_rejected(self):
        user = auth.register_user("expired_user", "expired@example.com", "password123")
        _, token = auth.login_user("expired_user", "password123")
        expired_at = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        with database.get_connection() as connection:
            connection.execute(
                "UPDATE user_sessions SET expires_at = ? WHERE token_hash = ?",
                (expired_at, auth._hash_token(token)),
            )

        self.assertIsNone(auth.verify_session(token))

    def test_public_recovery_fails_closed_without_verified_delivery(self):
        auth.register_user(
            username="charlie",
            email="charlie@example.com",
            password="oldpassword",
            security_question="First pet?",
            security_answer="Rex",
        )
        with patch.object(database, "save_password_reset_token") as save_token:
            with patch.object(database, "get_user_by_email") as get_user:
                errors = []
                for email in ("charlie@example.com", "unknown@example.com"):
                    with self.assertRaises(auth.PasswordRecoveryUnavailable) as raised:
                        auth.issue_password_reset_code(email)
                    errors.append(str(raised.exception))
                self.assertEqual(errors[0], errors[1])
                get_user.assert_not_called()
            save_token.assert_not_called()

        with self.assertRaises(auth.PasswordRecoveryUnavailable):
            auth.get_recovery_question("charlie@example.com")
        with self.assertRaises(auth.PasswordRecoveryUnavailable):
            auth.reset_password_with_security_answer(
                "charlie@example.com", "rex", "attacker-chosen-password"
            )
        self.assertEqual(
            auth.login_user("charlie", "oldpassword")[0]["username"], "charlie"
        )
        with self.assertRaises(ValueError):
            auth.login_user("charlie", "attacker-chosen-password")

    def test_reset_code_verification_keeps_expiration_one_time_use_and_user_scope(self):
        first = auth.register_user("charlie", "charlie@example.com", "oldpassword")
        auth.register_user("dana", "dana@example.com", "secondpassword")
        code = str(secrets.randbelow(900_000) + 100_000)

        database.save_password_reset_token(
            first["id"],
            auth._hash_token(code),
            (
                datetime.now(timezone.utc)
                + timedelta(minutes=auth.RESET_TOKEN_TTL_MINUTES)
            ).isoformat(),
        )
        with self.assertRaisesRegex(ValueError, "Invalid or expired"):
            auth.reset_password_with_code("dana@example.com", code, "not-for-dana")
        with self.assertRaises(ValueError):
            auth.login_user("dana", "not-for-dana")

        auth.reset_password_with_code("charlie@example.com", code, "newpassword456")
        self.assertEqual(auth.login_user("charlie", "newpassword456")[0]["id"], first["id"])
        with self.assertRaisesRegex(ValueError, "Invalid or expired"):
            auth.reset_password_with_code("charlie@example.com", code, "reusedpassword")

        expired_code = str(secrets.randbelow(900_000) + 100_000)
        expired_at = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        database.save_password_reset_token(first["id"], auth._hash_token(expired_code), expired_at)
        with self.assertRaisesRegex(ValueError, "expired"):
            auth.reset_password_with_code("charlie@example.com", expired_code, "expiredpassword")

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
