# Backup and restore (feature F12)
#
# A backup is one zip file with:
#   inventory.db          (a consistent snapshot made with SQLite's backup feature)
#   images/<files>        (the photos)
#   thumbnails/<files>    (the small copies)
#
# Restore checks the zip carefully, saves a safety copy of the current data,
# then replaces the database and the pictures.
# After a restore the app must be restarted (the in-memory structures are stale).
#
# Complexity: O(f + d) where f = number of picture files and d = database size.

import logging
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.db.db_manager import DatabaseManager
from src.services.app_paths import (ensure_folders, get_backups_dir,
                                    get_images_dir, get_thumbnails_dir)

logger = logging.getLogger("enginventory")

DB_NAME = "inventory.db"
PICTURE_FOLDERS = ["images", "thumbnails"]
MAX_BACKUP_BYTES = 1024 * 1024 * 1024          # refuse backups bigger than 1 GB


class BackupService:
    """Creates and restores backup zip files."""

    def __init__(self, db: DatabaseManager, data_dir: Optional[Path] = None) -> None:
        self.db = db
        base = ensure_folders(data_dir)
        self.backups_dir = get_backups_dir(base)
        self.folders = [("images", get_images_dir(base)),
                        ("thumbnails", get_thumbnails_dir(base))]

    def default_backup_name(self) -> str:
        """A file name with the date and time in it. O(1)"""
        return "EngInventory_backup_" + datetime.now().strftime("%Y-%m-%d_%H%M%S") + ".zip"

    def create_backup(self, zip_path: Path, user: str = "admin") -> int:
        """Write a backup zip. Returns the number of files inside it.
        Raises OSError if the file cannot be written. O(f + d)"""
        count = 0
        with tempfile.TemporaryDirectory() as temp:
            snapshot = Path(temp) / DB_NAME
            target = sqlite3.connect(str(snapshot))
            try:
                self.db.conn.backup(target)         # consistent copy, even while in use
            finally:
                target.close()

            with zipfile.ZipFile(Path(zip_path), "w", zipfile.ZIP_DEFLATED) as archive:
                archive.write(snapshot, DB_NAME)
                count += 1
                for folder_name, folder in self.folders:
                    for file in sorted(folder.iterdir()):
                        if file.is_file():
                            archive.write(file, folder_name + "/" + file.name)
                            count += 1

        logger.info("BACKUP user=%s file=%s files=%s", user, Path(zip_path).name, count)
        return count

    def restore_backup(self, zip_path: Path, user: str = "admin") -> None:
        """Replace ALL current data with the data in a backup zip.
        Raises ValueError (clear message) if the zip is not a good backup.
        Nothing is changed unless every check passes. O(f + d)"""
        zip_path = Path(zip_path)
        if not zipfile.is_zipfile(zip_path):
            raise ValueError("That file is not a zip backup")

        with tempfile.TemporaryDirectory() as temp:
            temp_dir = Path(temp)

            # ----- 1. check everything BEFORE touching the real data -----
            with zipfile.ZipFile(zip_path) as archive:
                self._check_archive(archive)
                archive.extractall(temp_dir)
            restored_db = temp_dir / DB_NAME
            self._check_database(restored_db)

            # ----- 2. a safety copy of the current data -----
            stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
            self.create_backup(self.backups_dir / ("before_restore_" + stamp + ".zip"), user)

            # ----- 3. replace the database (works while the app is open) -----
            source = sqlite3.connect(str(restored_db))
            try:
                source.backup(self.db.conn)
            finally:
                source.close()

            # ----- 4. replace the pictures -----
            for folder_name, folder in self.folders:
                self._replace_folder(temp_dir / folder_name, folder)

        logger.info("RESTORE user=%s file=%s", user, zip_path.name)

    # ---------- checks and helpers ----------

    def _check_archive(self, archive: zipfile.ZipFile) -> None:
        """Make sure the zip looks like one of our backups. O(f)"""
        if DB_NAME not in archive.namelist():
            raise ValueError("This zip file is not an EngInventory backup "
                             "(inventory.db is missing)")

        total_size = 0
        for info in archive.infolist():
            if info.is_dir():
                continue
            name = info.filename.replace("\\", "/")
            parts = name.split("/")
            allowed = (name == DB_NAME) or (
                len(parts) == 2 and parts[0] in PICTURE_FOLDERS
                and parts[1] not in ["", ".", ".."])
            if not allowed or ":" in name:
                raise ValueError("This backup contains unexpected files "
                                 "and was not restored")
            total_size += info.file_size

        if total_size > MAX_BACKUP_BYTES:
            raise ValueError("This backup is too large (over 1 GB)")

    def _check_database(self, path: Path) -> None:
        """Run SQLite's own integrity check on the database from the backup. O(d)"""
        connection = sqlite3.connect(str(path))
        try:
            result = connection.execute("PRAGMA integrity_check").fetchone()[0]
            tables = [row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")]
        except sqlite3.DatabaseError:
            raise ValueError("The database inside this backup is damaged")
        finally:
            connection.close()

        if result != "ok" or "items" not in tables:
            raise ValueError("The database inside this backup is damaged")

    def _replace_folder(self, new_folder: Path, live_folder: Path) -> None:
        """Delete the files in the live folder, then copy the backup's files in. O(f)"""
        for old_file in live_folder.iterdir():
            if old_file.is_file():
                old_file.unlink()
        if new_folder.is_dir():
            for file in new_folder.iterdir():
                if file.is_file():
                    shutil.copy2(file, live_folder / file.name)