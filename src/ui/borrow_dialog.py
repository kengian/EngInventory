# Borrow form (features F5 and F6)
# If no unit is available, the same form puts the person on the waitlist.
# Student/Faculty borrow as themselves (their details are filled in and locked).

from typing import Any, Dict, Optional

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (QComboBox, QDateEdit, QDialog, QDialogButtonBox,
                               QFormLayout, QLabel, QLineEdit, QMessageBox,
                               QVBoxLayout, QWidget)

from src.services.loan_service import DEFAULT_LOAN_DAYS, ROLES, LoanService
from src.services.session import current_username, get_current_user, is_admin


class BorrowDialog(QDialog):
    """A popup form for borrowing one item."""

    def __init__(self, loans: LoanService, item: Dict[str, Any],
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.loans = loans
        self.item = item
        self.outcome: Optional[Dict[str, Any]] = None     # filled in after saving

        self.setWindowTitle("Borrow: " + item["name"])
        self.setMinimumWidth(440)

        if item["available"] > 0:
            info_text = ("Available: " + str(item["available"])
                         + " of " + str(item["quantity"]))
        else:
            waiting = loans.waitlist_size(item["item_id"])
            info_text = ("None available right now. The borrower will join the "
                         "waitlist (" + str(waiting) + " already waiting).")
        info = QLabel(info_text)
        info.setWordWrap(True)

        self.id_edit = QLineEdit()
        self.name_edit = QLineEdit()
        self.role_box = QComboBox()
        self.role_box.addItems(ROLES)
        self.purpose_edit = QLineEdit()
        self.due_edit = QDateEdit(QDate.currentDate().addDays(DEFAULT_LOAN_DAYS))
        self.due_edit.setCalendarPopup(True)
        self.due_edit.setDisplayFormat("yyyy-MM-dd")
        self.due_edit.setMinimumDate(QDate.currentDate())     # not in the past

        # Student/Faculty can only borrow as themselves
        user = get_current_user()
        if user is not None and not is_admin():
            self.id_edit.setText(user["id_number"])
            self.name_edit.setText(user["full_name"])
            self.role_box.setCurrentText(user["role"])
            self.id_edit.setReadOnly(True)
            self.name_edit.setReadOnly(True)
            self.role_box.setEnabled(False)

        form = QFormLayout()
        form.addRow("ID number *", self.id_edit)
        form.addRow("Name *", self.name_edit)
        form.addRow("Role *", self.role_box)
        form.addRow("Purpose *", self.purpose_edit)
        form.addRow("Due date *", self.due_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        ok_text = "Borrow" if item["available"] > 0 else "Join Waitlist"
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(ok_text)
        buttons.accepted.connect(self.on_accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout()
        layout.addWidget(info)
        layout.addLayout(form)
        layout.addWidget(buttons)
        self.setLayout(layout)

    def on_accept(self) -> None:
        """Send the form to the loan service. Show its message if it fails."""
        data = {
            "borrower_id": self.id_edit.text(),
            "borrower_name": self.name_edit.text(),
            "role": self.role_box.currentText(),
            "purpose": self.purpose_edit.text(),
            "due_date": self.due_edit.date().toString("yyyy-MM-dd"),
        }
        try:
            self.outcome = self.loans.borrow(self.item["item_id"], data,
                                             user=current_username())
        except ValueError as error:
            QMessageBox.warning(self, "Cannot borrow", str(error))
            return                                    # stay open so they can fix it
        self.accept()