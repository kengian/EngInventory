# Return window (feature F7)
# Pick an active loan, choose the condition, and press Return.
# If someone is waiting, the first person in line is promoted automatically.
# Student/Faculty only see (and can only return) their OWN loans.

from datetime import date
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QMessageBox,
                               QPushButton, QVBoxLayout, QWidget)

from src.services.loan_service import RETURN_CONDITIONS, LoanService
from src.services.session import current_username, is_admin, only_mine


class ReturnDialog(QDialog):
    """Lists the active loans so one can be returned."""

    def __init__(self, loans: LoanService, item_id: Optional[int] = None,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.loans = loans
        self.item_id = item_id          # None means: show the loans of ALL items
        self.changed = False            # the main window checks this afterwards

        self.setWindowTitle("Return Item")
        self.setMinimumSize(660, 420)

        if not is_admin():
            heading_text = "Your active loans. Pick one to return."
        elif item_id is None:
            heading_text = "All active loans. Pick one to return."
        else:
            heading_text = "Active loans for the selected item. Pick one to return."
        heading = QLabel(heading_text)

        self.loan_list = QListWidget()
        self.loan_list.itemSelectionChanged.connect(self.on_selection_changed)

        self.condition_box = QComboBox()
        self.condition_box.addItems(RETURN_CONDITIONS)

        self.return_button = QPushButton("Return")
        self.return_button.setEnabled(False)
        self.return_button.clicked.connect(self.on_return)

        close_button = QPushButton("Close")
        close_button.clicked.connect(self.accept)

        bottom_row = QHBoxLayout()
        bottom_row.addWidget(QLabel("Condition:"))
        bottom_row.addWidget(self.condition_box)
        bottom_row.addWidget(self.return_button)
        bottom_row.addStretch()
        bottom_row.addWidget(close_button)

        layout = QVBoxLayout()
        layout.addWidget(heading)
        layout.addWidget(self.loan_list)
        layout.addLayout(bottom_row)
        self.setLayout(layout)

        self.load_loans()

    def load_loans(self) -> None:
        """Fill the list with the active loans this user may return."""
        self.loan_list.clear()
        today_text = date.today().isoformat()

        for loan in only_mine(self.loans.get_active_loans()):
            if self.item_id is not None and loan["item_id"] != self.item_id:
                continue
            item = self.loans.items.get_item(loan["item_id"])
            name = item["name"] if item is not None else "(deleted item)"
            text = (name + "   |   " + loan["borrower_name"]
                    + " (" + loan["borrower_id"] + ", " + loan["role"] + ")"
                    + "   |   due " + loan["due_date"])
            if loan["due_date"] < today_text:
                text += "   |   OVERDUE"
            row = QListWidgetItem(text)
            row.setData(Qt.ItemDataRole.UserRole, loan["loan_id"])
            self.loan_list.addItem(row)

        if self.loan_list.count() == 0:
            empty = QListWidgetItem("No active loans")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)       # cannot be selected
            self.loan_list.addItem(empty)

    def on_selection_changed(self) -> None:
        """Turn the Return button on only when a loan is selected."""
        self.return_button.setEnabled(self.loan_list.currentItem() is not None)

    def on_return(self) -> None:
        """Return the selected loan."""
        row = self.loan_list.currentItem()
        if row is None:
            return
        loan_id = row.data(Qt.ItemDataRole.UserRole)
        condition = self.condition_box.currentText()

        if condition == "Lost":
            answer = QMessageBox.question(
                self, "Mark as lost",
                "Mark this item as LOST?\n\nThe quantity of this item will go down by 1.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                return

        try:
            result = self.loans.return_item(loan_id, condition, user=current_username())
        except ValueError as error:
            QMessageBox.warning(self, "Cannot return", str(error))
            return

        self.changed = True
        message = "Returned. Condition: " + condition + "."
        promoted = result["promoted_loan"]
        if promoted is not None:
            message += ("\n\nNext in line: " + promoted["borrower_name"]
                        + " (" + promoted["borrower_id"] + ") now has this item."
                        + "\nDue date: " + promoted["due_date"])
        QMessageBox.information(self, "Item returned", message)
        self.load_loans()