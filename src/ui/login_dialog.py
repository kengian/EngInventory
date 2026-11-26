# Login screen (feature F11)

from typing import Any, Dict, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QMessageBox, QPushButton, QVBoxLayout,
                               QWidget)

from src.services.auth_service import AuthService
from src.ui.register_dialog import RegisterDialog


class LoginDialog(QDialog):
    """The first screen. self.user is filled in when the login works."""

    def __init__(self, auth: AuthService, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.auth = auth
        self.user: Optional[Dict[str, Any]] = None

        self.setWindowTitle("EngInventory - Login")
        self.setMinimumWidth(380)

        title = QLabel("School of Engineering\nEquipment & Tools Dispensing")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.username_edit = QLineEdit()
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)

        form = QFormLayout()
        form.addRow("Username", self.username_edit)
        form.addRow("Password", self.password_edit)

        login_button = QPushButton("Login")
        login_button.setDefault(True)                 # the Enter key presses it
        login_button.clicked.connect(self.on_login)

        register_button = QPushButton("Create Account...")
        register_button.clicked.connect(self.on_register)

        quit_button = QPushButton("Quit")
        quit_button.clicked.connect(self.reject)

        button_row = QHBoxLayout()
        button_row.addWidget(login_button)
        button_row.addWidget(register_button)
        button_row.addWidget(quit_button)

        layout = QVBoxLayout()
        layout.addWidget(title)
        layout.addLayout(form)
        layout.addLayout(button_row)
        self.setLayout(layout)

    def on_login(self) -> None:
        """Check the username and password."""
        try:
            self.user = self.auth.login(self.username_edit.text(),
                                        self.password_edit.text())
        except ValueError as error:
            QMessageBox.warning(self, "Login failed", str(error))
            self.password_edit.clear()
            self.password_edit.setFocus()
            return
        self.accept()

    def on_register(self) -> None:
        """Open the Create Account form, then fill in the new username."""
        dialog = RegisterDialog(self.auth, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.username_edit.setText(dialog.created_username)
            self.password_edit.clear()
            self.password_edit.setFocus()