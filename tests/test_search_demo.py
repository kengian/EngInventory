import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.db.db_manager import DatabaseManager
from src.services.image_service import ImageService
from src.services.item_service import ItemService
from src.services.search_demo import _slow_find, install_search_demo_tools


def item_data(serial, name, category):
    return {
        "name": name, "category": category, "manufacturer": "Acme",
        "model": "X1", "serial_no": serial, "quantity": "2",
        "item_condition": "Good", "storage_location": "Shelf A1",
        "date_acquired": "2025-12-01",
    }


class TestSearchDemo(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        folder = Path(self.tmp.name)
        self.db = DatabaseManager(folder / "test.db")
        self.db.initialize()
        self.items = ItemService(self.db, ImageService(data_dir=folder / "appdata"))
        self.items.add_item(item_data("S1", "Caliper", "Measuring"))
        self.items.add_item(item_data("S2", "Calculator", "Electronics"))
        self.items.add_item(item_data("S3", "Oscilloscope", "Electronics"))
        self.items.add_item(item_data("S4", "Anvil", "Hand Tools"))

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def names(self, rows):
        return [row["name"] for row in rows]

    def test_slow_search_gives_the_same_results_as_the_fast_search(self):
        for text, category in [("cal", None), ("", None), ("c", "Measuring"), ("1", None)]:
            with self.subTest(text=text, category=category):
                fast = self.items.find(text, category)
                slow = _slow_find(self.items, text, category, "name")
                self.assertEqual(self.names(fast), self.names(slow))

    def test_slow_mode_uses_the_linear_scan_and_logs_it(self):
        with patch.dict(os.environ, {"ENGINVENTORY_SLOW_SEARCH": "1"}):
            install_search_demo_tools(self.items)
        with self.assertLogs("enginventory", level="INFO") as captured:
            results = self.items.find("cal")
        self.assertEqual(self.names(results), ["Calculator", "Caliper"])
        self.assertTrue(any("slow-linear" in line for line in captured.output))

    def test_log_mode_keeps_the_fast_search_and_logs_the_time(self):
        with patch.dict(os.environ, {"ENGINVENTORY_LOG_SEARCH": "1"}):
            install_search_demo_tools(self.items)
        with self.assertLogs("enginventory", level="INFO") as captured:
            self.items.find("cal")
        self.assertTrue(any("fast-avl" in line and "ms=" in line
                            for line in captured.output))

    def test_nothing_changes_when_the_variables_are_not_set(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ENGINVENTORY_SLOW_SEARCH", None)
            os.environ.pop("ENGINVENTORY_LOG_SEARCH", None)
            install_search_demo_tools(self.items)
        self.assertNotIn("find", vars(self.items))


if __name__ == "__main__":
    unittest.main()