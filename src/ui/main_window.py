# Main window: search, details, borrow, return, overdue, undo and delete

import time
from typing import Optional

from PySide6.QtCore import QSize, QStringListModel, Qt
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (QComboBox, QCompleter, QDialog, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMainWindow, QMessageBox, QPushButton,
                               QVBoxLayout, QWidget)

from src.services.item_service import ItemService
from src.services.loan_service import LoanService
from src.ui.add_item_dialog import AddItemDialog
from src.ui.borrow_dialog import BorrowDialog
from src.ui.item_detail_dialog import ItemDetailDialog
from src.ui.overdue_dialog import OverdueDialog
from src.ui.return_dialog import ReturnDialog


class MainWindow(QMainWindow):
    """The main screen of the app."""

    def __init__(self, service: ItemService, loans: LoanService) -> None:
        super().__init__()
        self.service = service
        self.loans = loans
        self.setWindowTitle("EngInventory - Equipment & Tools Dispensing")
        self.resize(1100, 680)

        # ----- search row -----
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search by name or exact Item ID...")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self.on_search_changed)

        # autocomplete suggestions come from the Trie
        self.suggestion_model = QStringListModel()
        completer = QCompleter(self.suggestion_model, self)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.search_edit.setCompleter(completer)

        self.category_box = QComboBox()
        self.category_box.currentIndexChanged.connect(lambda _index: self.refresh_list())

        self.sort_box = QComboBox()
        self.sort_box.addItems(["Sort: A-Z by name", "Sort: by category"])
        self.sort_box.currentIndexChanged.connect(lambda _index: self.refresh_list())

        search_row = QHBoxLayout()
        search_row.addWidget(self.search_edit, 1)
        search_row.addWidget(self.category_box)
        search_row.addWidget(self.sort_box)

        # ----- button row -----
        self.add_button = QPushButton("Add Item")
        self.add_button.clicked.connect(self.on_add_item)

        self.delete_button = QPushButton("Delete Item")
        self.delete_button.setEnabled(False)
        self.delete_button.clicked.connect(self.on_delete_item)

        self.borrow_button = QPushButton("Borrow")
        self.borrow_button.setEnabled(False)
        self.borrow_button.clicked.connect(self.on_borrow)

        self.return_button = QPushButton("Return")
        self.return_button.clicked.connect(self.on_return)

        self.undo_button = QPushButton("Undo Last Return (Ctrl+Z)")
        self.undo_button.setEnabled(False)
        self.undo_button.clicked.connect(self.on_undo)

        self.overdue_button = QPushButton("Overdue (0)")
        self.overdue_button.clicked.connect(self.on_show_overdue)

        self.count_label = QLabel("")

        button_row = QHBoxLayout()
        button_row.addWidget(self.add_button)
        button_row.addWidget(self.delete_button)
        button_row.addSpacing(20)
        button_row.addWidget(self.borrow_button)
        button_row.addWidget(self.return_button)
        button_row.addWidget(self.undo_button)
        button_row.addWidget(self.overdue_button)
        button_row.addStretch()
        button_row.addWidget(self.count_label)

        # ----- the list -----
        self.item_list = QListWidget()
        self.item_list.setIconSize(QSize(64, 64))
        self.item_list.setSpacing(4)
        self.item_list.setToolTip("Double-click an item to see its details")
        self.item_list.itemSelectionChanged.connect(self.on_selection_changed)
        self.item_list.itemDoubleClicked.connect(self.on_item_double_clicked)

        layout = QVBoxLayout()
        layout.addLayout(search_row)
        layout.addLayout(button_row)
        layout.addWidget(self.item_list)

        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)

        # Ctrl+Z does the same as the Undo button
        # (when the cursor is in the search box, Ctrl+Z undoes typing instead)
        self.undo_shortcut = QShortcut(QKeySequence("Ctrl+Z"), self)
        self.undo_shortcut.activated.connect(self.on_undo)

        self.reload_categories()
        self.refresh_list()
        self.update_buttons()

    # ================= drawing =================

    def reload_categories(self) -> None:
        """Refill the category drop-down, keeping the current choice."""
        current = self.category_box.currentText()
        self.category_box.blockSignals(True)          # don't trigger a search yet
        self.category_box.clear()
        self.category_box.addItem("All")
        self.category_box.addItems(self.service.list_categories())
        index = self.category_box.findText(current)
        if index < 0:
            index = 0
        self.category_box.setCurrentIndex(index)
        self.category_box.blockSignals(False)

    def refresh_list(self) -> None:
        """Search with the current text, category and sort, then redraw."""
        sort_by = "category" if self.sort_box.currentIndex() == 1 else "name"

        start = time.perf_counter()
        items = self.service.find(self.search_edit.text(),
                                  self.category_box.currentText(), sort_by)
        elapsed_ms = (time.perf_counter() - start) * 1000

        self.item_list.clear()
        for item in items:
            text = (item["name"] + "   (ID " + str(item["item_id"]) + ", "
                    + item["category"] + ")\n"
                    + "Available: " + str(item["available"])
                    + " of " + str(item["quantity"])
                    + "   |   Condition: " + item["item_condition"]
                    + "   |   Location: " + item["storage_location"])
            waiting = self.loans.waitlist_size(item["item_id"])
            if waiting > 0:
                text += "   |   Waiting: " + str(waiting)

            row = QListWidgetItem(text)
            row.setData(Qt.ItemDataRole.UserRole, item["item_id"])
            if item["image_file"]:
                thumbnail = self.service.images.get_thumbnail_path(item["image_file"])
                row.setIcon(QIcon(str(thumbnail)))
            self.item_list.addItem(row)

        self.count_label.setText(str(len(items)) + " of "
                                 + str(self.service.count()) + " item(s)")
        self.statusBar().showMessage("Search: " + str(len(items)) + " result(s) in "
                                     + format(elapsed_ms, ".2f") + " ms")

    def update_buttons(self) -> None:
        """Update the Undo and Overdue buttons."""
        self.undo_button.setEnabled(self.loans.can_undo())
        self.overdue_button.setText("Overdue (" + str(len(self.loans.get_overdue())) + ")")

    def refresh_all(self) -> None:
        """Redraw the list and the buttons after a change."""
        self.refresh_list()
        self.update_buttons()

    def selected_item_id(self) -> Optional[int]:
        """The item_id of the selected row, or None."""
        row = self.item_list.currentItem()
        if row is None:
            return None
        return row.data(Qt.ItemDataRole.UserRole)

    # ================= search =================

    def on_search_changed(self, text: str) -> None:
        """Runs on every key press: update the suggestions and the list."""
        if text.strip() == "":
            self.suggestion_model.setStringList([])
        else:
            self.suggestion_model.setStringList(self.service.suggest_names(text))
        self.refresh_list()

    def on_selection_changed(self) -> None:
        """Turn the item buttons on only when a row is selected."""
        has_selection = self.item_list.currentItem() is not None
        self.delete_button.setEnabled(has_selection)
        self.borrow_button.setEnabled(has_selection)

    # ================= item actions =================

    def on_item_double_clicked(self, row: QListWidgetItem) -> None:
        """Open the detail view for the double-clicked item."""
        item_id = row.data(Qt.ItemDataRole.UserRole)
        dialog = ItemDetailDialog(self.service, item_id, self)
        dialog.exec()
        if dialog.photo_changed:
            self.refresh_list()

    def on_add_item(self) -> None:
        """Open the Add Item form. If an item was saved, redraw everything."""
        dialog = AddItemDialog(self.service, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.reload_categories()
            self.refresh_all()

    def on_delete_item(self) -> None:
        """Delete the selected item (not allowed while it is on loan)."""
        item_id = self.selected_item_id()
        if item_id is None:
            return
        item = self.service.get_item(item_id)
        if item is None:
            return

        if not self.loans.can_delete_item(item_id):
            QMessageBox.warning(
                self, "Cannot delete",
                'You cannot delete "' + item["name"] + '" because it is on loan '
                "or people are waiting for it.")
            return

        answer = QMessageBox.question(
            self, "Delete item",
            'Delete "' + item["name"] + '" permanently?\n\n'
            "Its photo and loan history will be deleted too. This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)

        if answer == QMessageBox.StandardButton.Yes:
            self.service.delete_item(item_id, user="admin")
            self.reload_categories()
            self.refresh_all()

    # ================= loan actions =================

    def on_borrow(self) -> None:
        """Borrow the selected item (or join its waitlist)."""
        item_id = self.selected_item_id()
        if item_id is None:
            return
        item = self.service.get_item(item_id)
        if item is None:
            return

        dialog = BorrowDialog(self.loans, item, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        outcome = dialog.outcome
        if outcome["status"] == "borrowed":
            loan = outcome["loan"]
            QMessageBox.information(
                self, "Borrowed",
                item["name"] + " was borrowed by " + loan["borrower_name"]
                + ".\nDue date: " + loan["due_date"])
        else:
            entry = outcome["entry"]
            QMessageBox.information(
                self, "Added to waitlist",
                "None are available, so " + entry["borrower_name"] + " is number "
                + str(outcome["position"]) + " in line for " + item["name"] + ".")
        self.refresh_all()

    def on_return(self) -> None:
        """Open the Return window (shows only the selected item's loans, if any)."""
        dialog = ReturnDialog(self.loans, self.selected_item_id(), self)
        dialog.exec()
        if dialog.changed:
            self.refresh_all()

    def on_undo(self) -> None:
        """Undo the most recent return (F9)."""
        if not self.loans.can_undo():
            QMessageBox.information(self, "Undo", "There is no return to undo.")
            return
        try:
            loan = self.loans.undo_last_return(user="admin")
        except ValueError as error:
            QMessageBox.warning(self, "Cannot undo", str(error))
            self.update_buttons()
            return

        QMessageBox.information(
            self, "Undone",
            "The return was undone. " + loan["borrower_name"] + " has the item again.")
        self.refresh_all()

    def on_show_overdue(self) -> None:
        """Open the overdue list (F8, on demand)."""
        OverdueDialog(self.loans, self).exec()

    def show_overdue_on_launch(self) -> None:
        """Called once after the window opens: show overdue items if there are any."""
        if self.loans.get_overdue():
            self.on_show_overdue()