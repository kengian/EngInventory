# Admin menu: Backup Data... and Restore Data... (feature F12)

import sqlite3
import zipfile
from pathlib import Path

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QFileDialog, QMainWindow, QMessageBox

from src.services.backup_service import BackupService
from src.services.session import current_username


def install_admin_menu(window: QMainWindow, backups: BackupService) -> None:
    """Add the Admin menu to the main window. Call this for Admins only."""
    menu = window.menuBar().addMenu("Admin")

    backup_action = QAction("Backup Data...", window)
    backup_action.triggered.connect(lambda _checked=False: do_backup(window, backups))
    menu.addAction(backup_action)

    restore_action = QAction("Restore Data...", window)
    restore_action.triggered.connect(lambda _checked=False: do_restore(window, backups))
    menu.addAction(restore_action)


def do_backup(window: QMainWindow, backups: BackupService) -> None:
    """Ask where to save, then write the backup zip."""
    start = str(backups.backups_dir / backups.default_backup_name())
    path, _ = QFileDialog.getSaveFileName(window, "Save backup", start, "Zip files (*.zip)")
    if path == "":                                       # the admin pressed Cancel
        return
    if not path.lower().endswith(".zip"):
        path += ".zip"

    try:
        count = backups.create_backup(Path(path), user=current_username())
    except (OSError, sqlite3.Error) as error:
        QMessageBox.warning(window, "Backup failed", "The backup could not be saved.\n\n" + str(error))
        return

    QMessageBox.information(window, "Backup saved",
                            "Backup saved (" + str(count) + " files):\n" + path)


def do_restore(window: QMainWindow, backups: BackupService) -> None:
    """Ask for a backup zip, confirm, restore it, and close the app."""
    path, _ = QFileDialog.getOpenFileName(
        window, "Choose a backup to restore", str(backups.backups_dir), "Zip files (*.zip)")
    if path == "":
        return

    answer = QMessageBox.question(
        window, "Restore backup",
        "Restore from this backup?\n\n" + path + "\n\n"
        "ALL current items, loans, accounts and photos will be REPLACED.\n"
        "A safety copy of the current data is saved first (in the backups folder).\n"
        "The app will close when the restore is done.",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No)
    if answer != QMessageBox.StandardButton.Yes:
        return

    try:
        backups.restore_backup(Path(path), user=current_username())
    except (OSError, ValueError, sqlite3.Error, zipfile.BadZipFile) as error:
        QMessageBox.warning(window, "Restore failed",
                            "Nothing was changed.\n\n" + str(error))
        return

    QMessageBox.information(window, "Restore complete",
                            "The data was restored.\n\nThe app will close now. "
                            "Please start it again.")
    window.close()                  # not a log out, so the whole app exits