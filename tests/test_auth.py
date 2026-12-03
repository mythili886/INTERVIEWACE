import base64
import hashlib
import importlib.util
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend import auth, database


PASSWORD = "SecurePass1"


def _encode(value):
    return base64.b64encode(value).decode("ascii")


def _make_stored_hash(password, iterations, algorithm=None, salt=None):
    if algorithm is None:
        algorithm = auth.PBKDF2_ALGORITHM
    if salt is None:
        salt = b"\x01" * auth.SALT_BYTES

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
        dklen=auth.DIGEST_BYTES,
    )
    return (
        f"{algorithm}${iterations}$"
        f"{_encode(salt)}${_encode(digest)}"
    )


def _make_raw_stored_hash(
    iterations_text,
    algorithm=None,
    salt=None,
    digest=None,
):
    if algorithm is None:
        algorithm = auth.PBKDF2_ALGORITHM
    if salt is None:
        salt = b"\x00" * auth.SALT_BYTES
    if digest is None:
        digest = b"\x00" * auth.DIGEST_BYTES

    return (
        f"{algorithm}${iterations_text}$"
        f"{_encode(salt)}${_encode(digest)}"
    )


class AuthHashTests(unittest.TestCase):

    def setUp(self):
        self.iterations_patcher = patch.object(
            auth, "PBKDF2_ITERATIONS", 1000
        )
        self.min_patcher = patch.object(
            auth, "PBKDF2_MIN_ITERATIONS", 1000
        )
        self.max_patcher = patch.object(
            auth, "PBKDF2_MAX_ITERATIONS", 2000
        )
        self.iterations_patcher.start()
        self.min_patcher.start()
        self.max_patcher.start()
        self.addCleanup(self.max_patcher.stop)
        self.addCleanup(self.min_patcher.stop)
        self.addCleanup(self.iterations_patcher.stop)

    def test_hash_format_and_algorithm(self):
        stored_hash = auth.hash_password(PASSWORD)
        parts = stored_hash.split("$")

        self.assertEqual(len(parts), 4)
        self.assertEqual(parts[0], "pbkdf2_sha256")
        self.assertEqual(parts[1], "1000")

        salt = base64.b64decode(parts[2], validate=True)
        digest = base64.b64decode(parts[3], validate=True)

        self.assertEqual(len(salt), auth.SALT_BYTES)
        self.assertEqual(len(digest), auth.DIGEST_BYTES)

    def test_same_password_uses_fresh_random_salt(self):
        first = auth.hash_password(PASSWORD)
        second = auth.hash_password(PASSWORD)

        self.assertNotEqual(first, second)
        self.assertTrue(auth.verify_password(PASSWORD, first))
        self.assertTrue(auth.verify_password(PASSWORD, second))

    def test_correct_password_verifies(self):
        stored_hash = auth.hash_password(PASSWORD)

        self.assertTrue(auth.verify_password(PASSWORD, stored_hash))

    def test_incorrect_password_fails(self):
        stored_hash = auth.hash_password(PASSWORD)

        self.assertFalse(
            auth.verify_password("WrongPass1", stored_hash)
        )

    def test_verification_reads_stored_iteration_count(self):
        stored_hash = _make_stored_hash(PASSWORD, 1500)

        self.assertEqual(stored_hash.split("$")[1], "1500")
        self.assertTrue(auth.verify_password(PASSWORD, stored_hash))

    def test_rejects_invalid_and_excessive_iteration_counts(self):
        invalid_counts = (
            "0",
            "-1",
            "abc",
            "1.5",
            "",
            str(auth.PBKDF2_MAX_ITERATIONS + 1),
        )

        for count in invalid_counts:
            with self.subTest(iterations=count):
                stored_hash = _make_raw_stored_hash(count)
                self.assertFalse(
                    auth.verify_password(PASSWORD, stored_hash)
                )

    def test_pbkdf2_is_not_called_for_invalid_iteration_counts(self):
        invalid_counts = (
            "0",
            "-1",
            "abc",
            "1.5",
            "",
            str(auth.PBKDF2_MIN_ITERATIONS - 1),
            str(auth.PBKDF2_MAX_ITERATIONS + 1),
        )

        for count in invalid_counts:
            with self.subTest(iterations=count):
                stored_hash = _make_raw_stored_hash(count)
                with patch.object(auth, "_derive_key") as derive_key:
                    self.assertFalse(
                        auth.verify_password(PASSWORD, stored_hash)
                    )
                    derive_key.assert_not_called()

    def test_oversized_hash_is_rejected_without_pbkdf2(self):
        oversized_hash = "x" * (auth.MAX_STORED_HASH_LENGTH + 1)

        with patch.object(auth, "_derive_key") as derive_key:
            self.assertFalse(
                auth.verify_password(PASSWORD, oversized_hash)
            )
            derive_key.assert_not_called()

    def test_valid_128_character_password_is_hashed_and_verified(self):
        password = "A" * auth.PASSWORD_MAX_LENGTH
        stored_hash = auth.hash_password(password)

        self.assertTrue(auth.verify_password(password, stored_hash))

    def test_rejects_malformed_and_unsupported_hashes(self):
        malformed_hashes = [
            None,
            123,
            "",
            "not-a-hash",
            "pbkdf2_sha256$1000$only-three-parts",
            _make_raw_stored_hash(
                "1000", algorithm="argon2id"
            ),
            _make_raw_stored_hash("1000", salt=b"short"),
            _make_raw_stored_hash("1000", digest=b"short"),
            "pbkdf2_sha256$1000$!!!!$!!!!",
        ]

        for stored_hash in malformed_hashes:
            with self.subTest(stored_hash=stored_hash):
                self.assertFalse(
                    auth.verify_password(PASSWORD, stored_hash)
                )

    def test_password_validation_types_and_boundaries(self):
        invalid_passwords = (
            None,
            123,
            b"Password1",
            "a" * 7,
            "a" * 129,
            "        ",
        )

        for password in invalid_passwords:
            with self.subTest(password=password):
                with self.assertRaises(ValueError):
                    auth.hash_password(password)

        self.assertIsInstance(auth.hash_password("a" * 8), str)
        self.assertIsInstance(auth.hash_password("a" * 128), str)

    def test_password_spaces_are_preserved(self):
        password = "  secret  "
        stored_hash = auth.hash_password(password)

        self.assertTrue(auth.verify_password(password, stored_hash))
        self.assertFalse(auth.verify_password("secret", stored_hash))
        self.assertFalse(
            auth.verify_password("  secret ", stored_hash)
        )

    def test_invalid_password_inputs_do_not_raise_on_verify(self):
        stored_hash = auth.hash_password(PASSWORD)

        for password in (None, 123, "short", "        "):
            with self.subTest(password=password):
                self.assertFalse(
                    auth.verify_password(password, stored_hash)
                )


class AuthPolicyTests(unittest.TestCase):

    def test_production_iteration_constants(self):
        self.assertEqual(auth.PBKDF2_ITERATIONS, 600_000)
        self.assertEqual(auth.PBKDF2_MIN_ITERATIONS, 600_000)
        self.assertEqual(auth.PBKDF2_MAX_ITERATIONS, 2_000_000)

    def test_one_iteration_is_rejected_by_production_minimum(self):
        stored_hash = _make_raw_stored_hash("1")

        with patch.object(auth, "_derive_key") as derive_key:
            self.assertFalse(
                auth.verify_password(PASSWORD, stored_hash)
            )
            derive_key.assert_not_called()


class AuthDatabaseTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.data_patcher = patch.object(
            database, "DATA_DIR", Path(self.temp_dir.name)
        )
        self.db_patcher = patch.object(
            database,
            "DB_PATH",
            Path(self.temp_dir.name) / "auth_test.db",
        )
        self.data_patcher.start()
        self.db_patcher.start()
        self.addCleanup(self.db_patcher.stop)
        self.addCleanup(self.data_patcher.stop)

        database.initialize_database()

        self.iterations_patcher = patch.object(
            auth, "PBKDF2_ITERATIONS", 1000
        )
        self.min_patcher = patch.object(
            auth, "PBKDF2_MIN_ITERATIONS", 1000
        )
        self.max_patcher = patch.object(
            auth, "PBKDF2_MAX_ITERATIONS", 2000
        )
        self.iterations_patcher.start()
        self.min_patcher.start()
        self.max_patcher.start()
        self.addCleanup(self.max_patcher.stop)
        self.addCleanup(self.min_patcher.stop)
        self.addCleanup(self.iterations_patcher.stop)

    def test_successful_registration(self):
        result = auth.register_user("  Alice_1  ", PASSWORD)

        self.assertEqual(
            set(result),
            {"id", "username", "created_at"},
        )
        self.assertIsInstance(result["id"], int)
        self.assertEqual(result["username"], "alice_1")
        self.assertIsInstance(result["created_at"], str)
        self.assertNotIn("password_hash", result)

        stored_user = database.get_user_by_username("alice_1")

        self.assertIsNotNone(stored_user)
        self.assertNotEqual(stored_user["password_hash"], PASSWORD)
        self.assertNotIn(PASSWORD, stored_user["password_hash"])

    def test_duplicate_registration(self):
        auth.register_user("alice", PASSWORD)

        with self.assertRaises(auth.DuplicateUserError):
            auth.register_user("alice", PASSWORD)

    def test_case_and_whitespace_duplicate_registration(self):
        auth.register_user("Alice", PASSWORD)

        with self.assertRaises(auth.DuplicateUserError):
            auth.register_user("  ALICE  ", PASSWORD)

    def test_username_trimming_and_lowercase_normalization(self):
        result = auth.register_user("  User.Name-1_  ", PASSWORD)

        self.assertEqual(result["username"], "user.name-1_")
        self.assertIsNotNone(
            database.get_user_by_username("user.name-1_")
        )

    def test_username_length_and_allowed_characters(self):
        valid_usernames = (
            "abc",
            "a" * auth.USERNAME_MAX_LENGTH,
            "user_name-1.2",
        )

        for index, username in enumerate(valid_usernames):
            with self.subTest(username=username):
                result = auth.register_user(
                    username, f"Password{index + 1}"
                )
                self.assertEqual(result["username"], username)

        invalid_usernames = (
            None,
            123,
            "",
            "   ",
            "ab",
            "a" * (auth.USERNAME_MAX_LENGTH + 1),
            "bad user",
            "bad!",
            "bad@name",
            "café",
        )

        for username in invalid_usernames:
            with self.subTest(username=username):
                with self.assertRaises(ValueError):
                    auth.register_user(username, PASSWORD)

    def test_authenticate_success(self):
        registered = auth.register_user("Alice_1", PASSWORD)

        result = auth.authenticate_user("  ALICE_1  ", PASSWORD)

        self.assertIsNotNone(result)
        self.assertEqual(result["id"], registered["id"])
        self.assertEqual(result["username"], "alice_1")
        self.assertEqual(
            set(result),
            {"id", "username", "created_at"},
        )
        self.assertNotIn("password_hash", result)

    def test_authenticate_wrong_password(self):
        auth.register_user("alice", PASSWORD)

        self.assertIsNone(
            auth.authenticate_user("alice", "WrongPass1")
        )

    def test_authenticate_unknown_username(self):
        self.assertIsNone(
            auth.authenticate_user("missing", PASSWORD)
        )

    def test_unknown_user_login_performs_dummy_verification(self):
        with patch.object(
            auth, "_perform_dummy_verification"
        ) as dummy_verification:
            result = auth.authenticate_user("missing", PASSWORD)

        self.assertIsNone(result)
        dummy_verification.assert_called_once_with(PASSWORD)

    def test_malformed_stored_hash_during_login_returns_none(self):
        auth.register_user("alice", PASSWORD)

        with database.get_connection() as connection:
            connection.execute(
                """
                UPDATE users
                SET password_hash = ?
                WHERE username = ?
                """,
                ("not-a-valid-hash", "alice"),
            )

        self.assertIsNone(
            auth.authenticate_user("alice", PASSWORD)
        )

    def test_invalid_login_inputs_return_none(self):
        auth.register_user("alice", PASSWORD)

        invalid_cases = (
            ("a", PASSWORD),
            ("bad user", PASSWORD),
            ("alice", "short"),
            ("alice", "        "),
            (None, PASSWORD),
        )

        for username, password in invalid_cases:
            with self.subTest(username=username, password=password):
                self.assertIsNone(
                    auth.authenticate_user(username, password)
                )

    def test_get_user_by_id_success_and_missing(self):
        registered = auth.register_user("alice", PASSWORD)

        result = auth.get_user_by_id(registered["id"])

        self.assertEqual(
            result,
            {
                "id": registered["id"],
                "username": "alice",
                "created_at": registered["created_at"],
            },
        )
        self.assertNotIn("password_hash", result)
        self.assertIsNone(auth.get_user_by_id(99999))

    def test_get_user_by_id_rejects_invalid_ids(self):
        for user_id in (None, 0, -1, "1", True):
            with self.subTest(user_id=user_id):
                self.assertIsNone(auth.get_user_by_id(user_id))

    def test_registration_database_failure_is_storage_error(self):
        with patch.object(
            auth.database,
            "create_user",
            side_effect=sqlite3.OperationalError("disk full"),
        ):
            with self.assertRaises(auth.AuthStorageError):
                auth.register_user("alice", PASSWORD)

    def test_registration_oserror_is_storage_error(self):
        with patch.object(
            auth.database,
            "create_user",
            side_effect=OSError("permission denied"),
        ):
            with self.assertRaises(auth.AuthStorageError):
                auth.register_user("alice", PASSWORD)

    def test_login_database_failure_is_storage_error(self):
        auth.register_user("alice", PASSWORD)

        with patch.object(
            auth.database,
            "get_user_by_username",
            side_effect=sqlite3.OperationalError("disk full"),
        ):
            with self.assertRaises(auth.AuthStorageError):
                auth.authenticate_user("alice", PASSWORD)

    def test_get_user_by_id_database_failure_is_storage_error(self):
        with patch.object(
            auth.database,
            "get_connection",
            side_effect=sqlite3.OperationalError("disk full"),
        ):
            with self.assertRaises(auth.AuthStorageError):
                auth.get_user_by_id(1)

    def test_duplicate_integrity_error_maps_to_duplicate_user(self):
        with patch.object(
            auth.database,
            "create_user",
            side_effect=sqlite3.IntegrityError(
                "UNIQUE constraint failed: users.username"
            ),
        ):
            with self.assertRaises(auth.DuplicateUserError):
                auth.register_user("alice", PASSWORD)

    def test_unrelated_integrity_error_is_storage_error(self):
        with patch.object(
            auth.database,
            "create_user",
            side_effect=sqlite3.IntegrityError(
                "FOREIGN KEY constraint failed"
            ),
        ):
            with self.assertRaises(auth.AuthStorageError) as context:
                auth.register_user("alice", PASSWORD)

        self.assertNotIsInstance(
            context.exception, auth.DuplicateUserError
        )


class AuthImportTests(unittest.TestCase):

    def test_imports_without_gemini_configuration(self):
        spec = importlib.util.spec_from_file_location(
            "interviewace_auth_import_test",
            auth.__file__,
        )
        module = importlib.util.module_from_spec(spec)

        with patch.dict(
            sys.modules,
            {
                "backend.config": None,
                "backend.ai_evaluator": None,
                "backend.main": None,
            },
        ):
            spec.loader.exec_module(module)

        self.assertTrue(callable(module.hash_password))
        self.assertTrue(callable(module.register_user))


if __name__ == "__main__":
    unittest.main(verbosity=2)
