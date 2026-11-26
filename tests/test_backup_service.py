import re
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image

from src.db.db_manager import DatabaseManager
from src.services.backup_service import BackupService
from src.services.image_service import ImageService
from src.services.item_service import ItemService


def item_data(serial, name="Multimeter"):
    return {
        "name": name, "category": "Electronics", "manufacturer": "Fluke",
        "model": "117", "serial_no": serial, "quantity": "2",
        "item_condition": "Good", "storage_location": "Shelf A1",
        "date_acquired": "2025-12-01",
    }


class TestBackupService(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.data_dir = self.folder / "appdata"
        self.db = DatabaseManager(self.folder / "test.db")
        self.db.initialize()
        self.images = ImageService(data_dir=self.data_dir)
        self.items = ItemService(self.db, self.images)
        self.backups = BackupService(self.db, data_dir=self.data_dir)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def make_picture(self, name="photo.jpg") -> Path:
        path = self.folder / name
        Image.new("RGB", (300, 200), "blue").save(path)
        return path

    def fresh_service(self):
        """A new ItemService, as the app builds one after a restart."""
        return ItemService(self.db, self.images)

    # ----- creating backups -----

    def test_backup_contains_database_and_pictures(self):
        item = self.items.add_item(item_data("S1"), image_path=self.make_picture())
        zip_path = self.folder / "backup.zip"
        count = self.backups.create_backup(zip_path)

        with zipfile.ZipFile(zip_path) as archive:
            names = archive.namelist()
        self.assertIn("inventory.db", names)
        self.assertIn("images/" + item["image_file"], names)
        self.assertIn("thumbnails/" + item["image_file"], names)
        self.assertEqual(count, 3)

    def test_backup_of_empty_database_works(self):
        zip_path = self.folder / "empty.zip"
        self.assertEqual(self.backups.create_backup(zip_path), 1)
        self.assertTrue(zipfile.is_zipfile(zip_path))

    def test_default_backup_name_has_the_date(self):
        name = self.backups.default_backup_name()
        self.assertTrue(re.match(r"^EngInventory_backup_\d{4}-\d{2}-\d{2}_\d{6}\.zip$", name))

    # ----- restoring -----

    def test_restore_brings_back_a_deleted_item_and_its_picture(self):
        item = self.items.add_item(item_data("S1"), image_path=self.make_picture())
        zip_path = self.folder / "backup.zip"
        self.backups.create_backup(zip_path)

        self.items.delete_item(item["item_id"])                   # oops!
        self.assertFalse(self.images.get_image_path(item["image_file"]).exists())

        self.backups.restore_backup(zip_path)
        restored = self.fresh_service().get_item_by_serial("S1")
        self.assertIsNotNone(restored)
        self.assertTrue(self.images.get_image_path(item["image_file"]).exists())
        self.assertTrue(self.images.get_thumbnail_path(item["image_file"]).exists())

    def test_restore_removes_changes_made_after_the_backup(self):
        self.items.add_item(item_data("S1", "Caliper"))
        zip_path = self.folder / "backup.zip"
        self.backups.create_backup(zip_path)
        self.items.add_item(item_data("S2", "Oscilloscope"))

        self.backups.restore_backup(zip_path)
        service = self.fresh_service()
        self.assertEqual(service.count(), 1)
        self.assertIsNone(service.get_item_by_serial("S2"))

    def test_restore_saves_a_safety_copy_first(self):
        self.items.add_item(item_data("S1"))
        zip_path = self.folder / "backup.zip"
        self.backups.create_backup(zip_path)
        self.backups.restore_backup(zip_path)
        safety = list((self.data_dir / "backups").glob("before_restore_*.zip"))
        self.assertEqual(len(safety), 1)

    # ----- bad backups are refused, and nothing changes -----

    def test_restore_rejects_a_file_that_is_not_a_zip(self):
        fake = self.folder / "fake.zip"
        fake.write_text("hello")
        with self.assertRaises(ValueError):
            self.backups.restore_backup(fake)

    def test_restore_rejects_a_zip_without_the_database(self):
        path = self.folder / "other.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("notes.txt", "hi")
        with self.assertRaises(ValueError):
            self.backups.restore_backup(path)

    def test_restore_rejects_path_tricks(self):
        path = self.folder / "evil.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("inventory.db", "x")
            archive.writestr("../evil.txt", "boom")
        with self.assertRaises(ValueError):
            self.backups.restore_backup(path)
        self.assertFalse((self.folder / "evil.txt").exists())

    def test_restore_rejects_a_damaged_database(self):
        path = self.folder / "damaged.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("inventory.db", b"this is not a database")
        with self.assertRaises(ValueError):
            self.backups.restore_backup(path)

    def test_failed_restore_leaves_current_data_untouched(self):
        item = self.items.add_item(item_data("S1"), image_path=self.make_picture())
        bad = self.folder / "damaged.zip"
        with zipfile.ZipFile(bad, "w") as archive:
            archive.writestr("inventory.db", b"this is not a database")
        with self.assertRaises(ValueError):
            self.backups.restore_backup(bad)

        self.assertIsNotNone(self.fresh_service().get_item_by_serial("S1"))
        self.assertTrue(self.images.get_image_path(item["image_file"]).exists())


if __name__ == "__main__":
    unittest.main()