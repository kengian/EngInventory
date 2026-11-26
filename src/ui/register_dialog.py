# Create Account form (Student / Faculty only)

from typing import Optional

from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                               QLineEdit, QMessageBox, QVBoxLayout, QWidget)

from src.services.auth_service import SELF_REGISTER_ROLES, AuthService


class RegisterDialog(QDialog):
    """A popup form for creating a Student or Faculty account."""

    def __init__(self, auth: AuthService, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.auth = auth
        self.created_username = ""

        self.setWindowTitle("Create Account")
        self.setMinimumWidth(380)

        self.username_edit = QLineEdit()
        self.full_name_edit = QLineEdit()
        self.id_edit = QLineEdit()
        self.role_box = QComboBox()
        self.role_box.addItems(SELF_REGISTER_ROLES)
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_edit = QLineEdit()
        self.confirm_edit.setEchoMode(QLineEdit.EchoMode.Password)

        form = QFormLayout()
        form.addRow("Username *", self.username_edit)
        form.addRow("Full name *", self.full_name_edit)
        form.addRow("ID number *", self.id_edit)
        form.addRow("Role *", self.role_box)
        form.addRow("Password * (min 8)", self.password_edit)
        form.addRow("Confirm password *", self.confirm_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Create")
        buttons.accepted.connect(self.on_create)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout()
        layout.addLayout(form)
        layout.addWidget(buttons)
        self.setLayout(layout)

    def on_create(self) -> None:
        """Create the account. Show the message if something is wrong."""
        if self.password_edit.text() != self.confirm_edit.text():
            QMessageBox.warning(self, "Cannot create account", "The passwords do not match")
            return

        try:
            user = self.auth.register(
                self.username_edit.text(), self.password_edit.text(),
                self.full_name_edit.text(), self.id_edit.text(),
                self.role_box.currentText())
        except ValueError as error:
            QMessageBox.warning(self, "Cannot create account", str(error))
            return

        self.created_username = user["username"]
        QMessageBox.information(self, "Account created",
                                "Your account was created. You can log in now.")
        self.accept()