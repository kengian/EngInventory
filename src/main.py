# EngInventory - main entry point

import logging
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QDialog

from src.db.db_manager import DatabaseManager
from src.services.app_logger import setup_logging
from src.services.app_paths import ensure_folders, get_db_path
from src.services.auth_service import AuthService
from src.services.image_service import ImageService
from src.services.item_service import ItemService
from src.services.loan_service import LoanService
from src.services.session import set_current_user
from src.ui.login_dialog import LoginDialog
from src.ui.main_window import MainWindow


def main() -> int:
    """Set everything up, log in, show the window, and clean up when it closes."""
    data_dir = ensure_folders()                 # %LOCALAPPDATA%\EngInventory
    setup_logging(data_dir)
    logger = logging.getLogger("enginventory")
    logger.info("APP_START")

    db = DatabaseManager(get_db_path(data_dir))
    db.initialize()
    auth = AuthService(db)
    auth.ensure_default_admin()                 # first run: admin / Admin@123
    images = ImageService(data_dir)
    items = ItemService(db, images)
    loans = LoanService(db, items)

    app = QApplication(sys.argv)
    exit_code = 0

    while True:                                 # login -> use the app -> log out -> repeat
        login = LoginDialog(auth)
        if login.exec() != QDialog.DialogCode.Accepted:
            break

        set_current_user(login.user)
        window = MainWindow(items, loans)
        window.show()
        QTimer.singleShot(300, window.show_overdue_on_launch)    # F8: check on launch
        exit_code = app.exec()
        set_current_user(None)

        if not window.logged_out:
            break

    db.close()
    logger.info("APP_STOP")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())