# Overdue alerts (feature F8)
# The loans come from the Min-Heap, so the most overdue one is first.
# Student/Faculty only see their own overdue loans.

from typing import Optional

from PySide6.QtWidgets import (QDialog, QLabel, QListWidget, QPushButton,
                               QVBoxLayout, QWidget)

from src.services.loan_service import LoanService
from src.services.session import only_mine


class OverdueDialog(QDialog):
    """Shows overdue loans, most overdue first."""

    def __init__(self, loans: LoanService, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Overdue Items")
        self.setMinimumSize(700, 400)

        overdue = only_mine(loans.get_overdue())

        if overdue:
            heading = QLabel("Overdue items, most overdue first (" + str(len(overdue)) + ")")
        else:
            heading = QLabel("No overdue items.")

        loan_list = QListWidget()
        for loan in overdue:
            item = loans.items.get_item(loan["item_id"])
            name = item["name"] if item is not None else "(deleted item)"
            loan_list.addItem(
                str(loan["days_overdue"]) + " day(s) overdue   |   " + name
                + "   |   " + loan["borrower_name"] + " (" + loan["borrower_id"]
                + ", " + loan["role"] + ")   |   was due " + loan["due_date"])

        close_button = QPushButton("Close")
        close_button.clicked.connect(self.accept)

        layout = QVBoxLayout()
        layout.addWidget(heading)
        layout.addWidget(loan_list)
        layout.addWidget(close_button)
        self.setLayout(layout)