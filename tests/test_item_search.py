import tempfile
import unittest
from pathlib import Path

from src.db.db_manager import DatabaseManager
from src.services.image_service import ImageService
from src.services.item_service import ItemService


def data(serial, name, category):
    return {
        "name": name, "category": category, "manufacturer": "Acme",
        "model": "X1", "serial_no": serial, "quantity": "2",
        "item_condition": "Good", "storage_location": "Shelf 1",
        "date_acquired": "2026-01-15",
    }


class TestItemSearch(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        folder = Path(self.tmp.name)
        self.db = DatabaseManager(folder / "test.db")
        self.db.initialize()
        self.service = ItemService(self.db, ImageService(data_dir=folder / "appdata"))

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def names(self, items):
        return [item["name"] for item in items]

    def test_find_by_name_prefix(self):
        self.service.add_item(data("S1", "Caliper", "Measuring"))
        self.service.add_item(data("S2", "Calculator", "Electronics"))
        self.service.add_item(data("S3", "Cable", "Electronics"))
        self.assertEqual(self.names(self.service.find("cal")), ["Calculator", "Caliper"])

    def test_find_by_exact_item_id(self):
        first = self.service.add_item(data("S1", "Caliper", "Measuring"))
        self.service.add_item(data("S2", "Oscilloscope", "Electronics"))
        result = self.service.find(str(first["item_id"]))
        self.assertEqual(self.names(result), ["Caliper"])

    def test_find_unknown_item_id_returns_nothing(self):
        self.service.add_item(data("S1", "Caliper", "Measuring"))
        self.assertEqual(self.service.find("9999"), [])

    def test_item_id_with_wrong_category_returns_nothing(self):
        item = self.service.add_item(data("S1", "Caliper", "Measuring"))
        self.assertEqual(self.service.find(str(item["item_id"]), "Electronics"), [])

    def test_find_with_category_filter(self):
        self.service.add_item(data("S1", "Caliper", "Measuring"))
        self.service.add_item(data("S2", "Calculator", "Electronics"))
        self.assertEqual(self.names(self.service.find("cal", "Measuring")), ["Caliper"])

    def test_find_sorted_by_category(self):
        self.service.add_item(data("S1", "Oscilloscope", "Electronics"))
        self.service.add_item(data("S2", "Caliper", "Measuring"))
        self.service.add_item(data("S3", "Multimeter", "Electronics"))
        self.service.add_item(data("S4", "Anvil", "Hand Tools"))
        result = self.service.find("", None, "category")
        self.assertEqual(self.names(result),
                         ["Multimeter", "Oscilloscope", "Anvil", "Caliper"])

    def test_empty_search_returns_everything(self):
        self.service.add_item(data("S1", "Caliper", "Measuring"))
        self.service.add_item(data("S2", "Anvil", "Hand Tools"))
        self.assertEqual(self.names(self.service.find("")), ["Anvil", "Caliper"])

    def test_spaces_around_search_text_are_ignored(self):
        self.service.add_item(data("S1", "Caliper", "Measuring"))
        self.assertEqual(self.names(self.service.find("  cal  ")), ["Caliper"])


if __name__ == "__main__":
    unittest.main()