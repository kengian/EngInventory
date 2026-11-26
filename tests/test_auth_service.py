import tempfile
import unittest
from pathlib import Path

from src.db.db_manager import DatabaseManager
from src.services.auth_service import (DEFAULT_ADMIN_PASSWORD, AuthService,
                                       hash_password, verify_password)


class TestPasswordHashing(unittest.TestCase):

    def test_hash_is_salted_and_not_plain_text(self):
        first = hash_password("MySecret123")
        second = hash_password("MySecret123")
        self.assertNotEqual(first, second)               # different salt each time
        self.assertNotIn("MySecret123", first)
        self.assertTrue(first.startswith("pbkdf2_sha256$"))

    def test_verify_password_right_and_wrong(self):
        stored = hash_password("MySecret123")
        self.assertTrue(verify_password("MySecret123", stored))
        self.assertFalse(verify_password("mysecret123", stored))
        self.assertFalse(verify_password("", stored))

    def test_verify_rejects_broken_stored_text(self):
        self.assertFalse(verify_password("x", "not a real hash"))
        self.assertFalse(verify_password("x", "other$1$zz$zz"))
        self.assertFalse(verify_password("x", ""))


class TestAuthService(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = DatabaseManager(Path(self.tmp.name) / "test.db")
        self.db.initialize()
        self.auth = AuthService(self.db)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def register(self, username="ana", password="password123"):
        return self.auth.register(username, password, "Ana Cruz", "2024-001", "Student")

    def test_register_and_login(self):
        self.register()
        user = self.auth.login("ana", "password123")
        self.assertEqual(user["role"], "Student")
        self.assertEqual(user["full_name"], "Ana Cruz")
        self.assertEqual(user["id_number"], "2024-001")
        self.assertNotIn("password_hash", user)

    def test_faculty_role_works(self):
        self.auth.register("prof", "password123", "Dr. Reyes", "f-77", "Faculty")
        user = self.auth.login("prof", "password123")
        self.assertEqual(user["role"], "Faculty")
        self.assertEqual(user["id_number"], "F-77")      # saved in capitals

    def test_wrong_password_rejected(self):
        self.register()
        with self.assertRaises(ValueError) as context:
            self.auth.login("ana", "wrongpassword")
        self.assertEqual(str(context.exception), "Wrong username or password")

    def test_unknown_user_gives_the_same_message(self):
        with self.assertRaises(ValueError) as context:
            self.auth.login("nobody", "password123")
        self.assertEqual(str(context.exception), "Wrong username or password")

    def test_username_is_not_case_sensitive(self):
        self.register("Ana")
        self.assertEqual(self.auth.login("ANA", "password123")["username"], "ana")

    def test_duplicate_username_rejected(self):
        self.register("ana")
        with self.assertRaises(ValueError):
            self.register("ANA")

    def test_short_password_rejected(self):
        with self.assertRaises(ValueError):
            self.register(password="short")

    def test_bad_username_rejected(self):
        for bad in ["ab", "has space", "bad-name", "x" * 31, ""]:
            with self.subTest(username=bad):
                with self.assertRaises(ValueError):
                    self.register(username=bad)

    def test_missing_name_or_id_rejected(self):
        with self.assertRaises(ValueError):
            self.auth.register("ana", "password123", "  ", "2024-001", "Student")
        with self.assertRaises(ValueError):
            self.auth.register("ana", "password123", "Ana Cruz", "", "Student")

    def test_register_cannot_create_admin(self):
        with self.assertRaises(ValueError):
            self.auth.register("sneaky", "password123", "Sneaky", "X-1", "Admin")

    def test_default_admin_created_only_once(self):
        self.assertTrue(self.auth.ensure_default_admin())
        self.assertFalse(self.auth.ensure_default_admin())
        user = self.auth.login("admin", DEFAULT_ADMIN_PASSWORD)
        self.assertEqual(user["role"], "Admin")

    def test_password_is_not_stored_in_the_database(self):
        self.register(password="password123")
        row = self.db.conn.execute(
            "SELECT password_hash FROM users WHERE username = 'ana'").fetchone()
        self.assertNotIn("password123", row[0])
        self.assertTrue(row[0].startswith("pbkdf2_sha256$"))


if __name__ == "__main__":
    unittest.main()