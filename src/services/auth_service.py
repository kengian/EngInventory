# Authentication (feature F11)
# Passwords are hashed with PBKDF2-HMAC-SHA256 and a random salt.
# Stored format:  pbkdf2_sha256$iterations$salt_hex$hash_hex
#
# Complexity: every call is O(1) in the number of users (SQLite uses an index on
# username). The hashing itself is deliberately slow (200,000 rounds).

import hashlib
import hmac
import logging
import secrets
import sqlite3
from typing import Any, Dict

from src.db.db_manager import DatabaseManager

logger = logging.getLogger("enginventory")

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 200000
DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "Admin@123"
SELF_REGISTER_ROLES = ["Student", "Faculty"]
MIN_PASSWORD_LENGTH = 8


def hash_password(password: str) -> str:
    """Turn a password into a salted hash text. O(1)"""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return ALGORITHM + "$" + str(ITERATIONS) + "$" + salt.hex() + "$" + digest.hex()


def verify_password(password: str, stored: str) -> bool:
    """Check a typed password against the stored hash text. O(1)"""
    try:
        algorithm, iterations_text, salt_hex, digest_hex = stored.split("$")
        if algorithm != ALGORITHM:
            return False
        iterations = int(iterations_text)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return False

    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)       # safe comparison


class AuthService:
    """Create accounts and log in."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def ensure_default_admin(self) -> bool:
        """First run: if there are no users, create the admin account.
        Returns True if it was created. O(1)"""
        count = self.db.conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count > 0:
            return False
        self._insert_user(DEFAULT_ADMIN_USERNAME, DEFAULT_ADMIN_PASSWORD,
                          "Admin", "Administrator", "ADMIN")
        logger.info("DEFAULT_ADMIN_CREATED")
        return True

    def register(self, username: str, password: str, full_name: str,
                 id_number: str, role: str) -> Dict[str, Any]:
        """Create a Student or Faculty account. Raises ValueError with a clear
        message if something is wrong. O(1)"""
        if role not in SELF_REGISTER_ROLES:
            raise ValueError("Only Student or Faculty accounts can be created here")

        name = username.strip().lower()
        if len(name) < 3 or len(name) > 30:
            raise ValueError("Username must be 3 to 30 characters")
        if not name.isascii() or not name.replace("_", "").isalnum():
            raise ValueError("Username can only have letters, numbers and _")

        if len(password) < MIN_PASSWORD_LENGTH:
            raise ValueError("Password must be at least " + str(MIN_PASSWORD_LENGTH)
                             + " characters")

        full_name = full_name.strip()
        if full_name == "" or len(full_name) > 100:
            raise ValueError("Full name is required (at most 100 characters)")

        id_number = id_number.strip().upper()
        if id_number == "" or len(id_number) > 50:
            raise ValueError("ID number is required (at most 50 characters)")

        user = self._insert_user(name, password, role, full_name, id_number)
        logger.info("REGISTER user=%s role=%s", name, role)
        return user

    def login(self, username: str, password: str) -> Dict[str, Any]:
        """Check the username and password. Returns the user (without the hash).
        Raises ValueError("Wrong username or password") for ANY failure. O(1)"""
        row = self.db.conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (username.strip().lower(),)).fetchone()

        if row is None or not verify_password(password, row["password_hash"]):
            logger.info("LOGIN_FAILED user=%s", username.strip().lower())
            raise ValueError("Wrong username or password")

        logger.info("LOGIN user=%s role=%s", row["username"], row["role"])
        return self._public_user(row)

    def _insert_user(self, username: str, password: str, role: str,
                     full_name: str, id_number: str) -> Dict[str, Any]:
        """Save a new user with a hashed password. O(1)"""
        try:
            with self.db.conn:
                cursor = self.db.conn.execute(
                    "INSERT INTO users (username, password_hash, role, full_name, id_number) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (username, hash_password(password), role, full_name, id_number))
        except sqlite3.IntegrityError:
            raise ValueError("That username is already taken")

        row = self.db.conn.execute(
            "SELECT * FROM users WHERE user_id = ?", (cursor.lastrowid,)).fetchone()
        return self._public_user(row)

    def _public_user(self, row: sqlite3.Row) -> Dict[str, Any]:
        """The user's details WITHOUT the password hash. O(1)"""
        return {
            "user_id": row["user_id"],
            "username": row["username"],
            "role": row["role"],
            "full_name": row["full_name"],
            "id_number": row["id_number"],
        }