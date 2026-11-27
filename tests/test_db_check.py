import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.db.db_manager import DatabaseManager
from src.services.db_check import database_problem


class TestDatabaseCheck(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_file_is_fine(self):
        self.assertIsNone(database_problem(self.folder / "nothing.db"))

    def test_our_own_database_is_fine(self):
        path = self.folder / "ours.db"
        db = DatabaseManager(path)
        db.initialize()
        db.close()
        self.assertIsNone(database_problem(path))

    def test_database_from_another_version_is_reported(self):
        path = self.folder / "foreign.db"
        connection = sqlite3.connect(str(path))
        connection.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, title TEXT)")
        connection.commit()
        connection.close()
        self.assertIn("different version", database_problem(path))

    def test_file_that_is_not_a_database_is_reported(self):
        path = self.folder / "text.db"
        path.write_text("this is just text, not a database")
        self.assertIn("not a valid database", database_problem(path))


if __name__ == "__main__":
    unittest.main()