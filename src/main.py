# EngInventory - main entry point

import logging
import sys

from PySide6.QtCore import QLockFile, QTimer
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from src.db.db_manager import DatabaseManager
from src.services.app_logger import setup_logging
from src.services.app_paths import ensure_folders, get_db_path
from src.services.auth_service import AuthService
from src.services.backup_service import BackupService
from src.services.db_check import database_problem
from src.services.image_service import ImageService
from src.services.item_service import ItemService
from src.services.loan_service import LoanService
from src.services.seed_data import seed_sample_items
from src.services.search_demo import install_search_demo_tools
from src.services.session import is_admin, set_current_user
from src.ui.admin_menu import install_admin_menu
from src.ui.login_dialog import LoginDialog
from src.ui.main_window import MainWindow


def main() -> int:
    """Set everything up, log in, show the window, and clean up when it closes."""
    data_dir = ensure_folders()                 # %LOCALAPPDATA%\EngInventory
    setup_logging(data_dir)
    logger = logging.getLogger("enginventory")

    app = QApplication(sys.argv)

    # Single instance: only one copy of the app may run at a time (PDF 4.2)
    lock = QLockFile(str(data_dir / "app.lock"))
    if not lock.tryLock(100):
        logger.info("SECOND_INSTANCE_BLOCKED")
        QMessageBox.warning(None, "EngInventory",
                            "EngInventory is already running.\n\n"
                            "Only one copy can run at a time.")
        return 1

    # Is there an old database from another version? Explain instead of crashing.
    problem = database_problem(get_db_path(data_dir))
    if problem is not None:
        logger.info("INCOMPATIBLE_DATABASE %s", problem)
        QMessageBox.critical(
            None, "EngInventory",
            "The data folder contains a database that this version of EngInventory "
            "cannot use.\n\n" + problem + "\n\nFolder:\n" + str(data_dir)
            + "\n\nTo fix this, close this message, rename that folder "
            "(for example to EngInventory_old) and start EngInventory again.\n"
            "Your old data is not touched.")
        lock.unlock()
        return 1

    logger.info("APP_START")
    first_run = not get_db_path(data_dir).exists()      # no database yet = first run

    db = DatabaseManager(get_db_path(data_dir))
    db.initialize()
    auth = AuthService(db)
    auth.ensure_default_admin()                 # first run: admin / Admin@123
    images = ImageService(data_dir)
    items = ItemService(db, images)
    install_search_demo_tools(items)            # video demo only; off by default
    loans = LoanService(db, items)
    backups = BackupService(db, data_dir)

    if first_run:                               # PDF 7.3: seed a small sample dataset
        added = seed_sample_items(items)
        logger.info("SAMPLE_DATA_ADDED count=%s", added)

    exit_code = 0

    while True:                                 # login -> use the app -> log out -> repeat
        login = LoginDialog(auth)
        if login.exec() != QDialog.DialogCode.Accepted:
            break

        set_current_user(login.user)
        window = MainWindow(items, loans)
        if is_admin():
            install_admin_menu(window, backups)
        window.show()
        QTimer.singleShot(300, window.show_overdue_on_launch)    # F8: check on launch
        exit_code = app.exec()
        set_current_user(None)

        if not window.logged_out:
            break

    db.close()
    lock.unlock()
    logger.info("APP_STOP")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())