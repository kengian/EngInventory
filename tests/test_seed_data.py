import tempfile
import unittest
from pathlib import Path

from src.db.db_manager import DatabaseManager
from src.services.image_service import ImageService
from src.services.item_service import ItemService
from src.services.seed_data import SAMPLE_ITEMS, seed_sample_items


class TestSeedData(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        folder = Path(self.tmp.name)
        self.db = DatabaseManager(folder / "test.db")
        self.db.initialize()
        self.images = ImageService(data_dir=folder / "appdata")
        self.items = ItemService(self.db, self.images)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def test_seeds_every_sample_item_with_a_picture(self):
        added = seed_sample_items(self.items)
        self.assertEqual(added, len(SAMPLE_ITEMS))
        self.assertEqual(self.items.count(), len(SAMPLE_ITEMS))
        for item in self.items.list_items_by_name():
            self.assertTrue(self.images.get_image_path(item["image_file"]).exists())
            self.assertTrue(self.images.get_thumbnail_path(item["image_file"]).exists())

    def test_seeding_twice_adds_nothing_new(self):
        seed_sample_items(self.items)
        self.assertEqual(seed_sample_items(self.items), 0)
        self.assertEqual(self.items.count(), len(SAMPLE_ITEMS))

    def test_sample_items_can_be_searched(self):
        seed_sample_items(self.items)
        names = [item["name"] for item in self.items.search("ard")]
        self.assertEqual(names, ["Arduino Uno Board"])
        self.assertIn("Electronics", self.items.list_categories())


if __name__ == "__main__":
    unittest.main()