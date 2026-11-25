# Main window: search, filter, sort, details and delete (features F2, F3, F4)

import time

from PySide6.QtCore import QSize, QStringListModel, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QComboBox, QCompleter, QDialog, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMainWindow, QMessageBox, QPushButton,
                               QVBoxLayout, QWidget)

from src.services.item_service import ItemService
from src.ui.add_item_dialog import AddItemDialog
from src.ui.item_detail_dialog import ItemDetailDialog          # NEW


class MainWindow(QMainWindow):
    """Shows the items with live search. The list updates as you type."""

    def __init__(self, service: ItemService) -> None:
        super().__init__()
        self.service = service
        self.setWindowTitle("EngInventory - Equipment & Tools Dispensing")
        self.resize(950, 650)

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

        self.count_label = QLabel("")

        button_row = QHBoxLayout()
        button_row.addWidget(self.add_button)
        button_row.addWidget(self.delete_button)
        button_row.addStretch()
        button_row.addWidget(self.count_label)

        # ----- the list -----
        self.item_list = QListWidget()
        self.item_list.setIconSize(QSize(64, 64))
        self.item_list.setSpacing(4)
        self.item_list.setToolTip("Double-click an item to see its details")      # NEW
        self.item_list.itemSelectionChanged.connect(self.on_selection_changed)
        self.item_list.itemDoubleClicked.connect(self.on_item_double_clicked)      # NEW

        layout = QVBoxLayout()
        layout.addLayout(search_row)
        layout.addLayout(button_row)
        layout.addWidget(self.item_list)

        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)

        self.reload_categories()
        self.refresh_list()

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

    def on_search_changed(self, text: str) -> None:
        """Runs on every key press: update the suggestions and the list."""
        if text.strip() == "":
            self.suggestion_model.setStringList([])
        else:
            self.suggestion_model.setStringList(self.service.suggest_names(text))
        self.refresh_list()

    def on_selection_changed(self) -> None:
        """Turn the Delete button on only when a row is selected."""
        self.delete_button.setEnabled(self.item_list.currentItem() is not None)

    def on_item_double_clicked(self, row: QListWidgetItem) -> None:              # NEW
        """Open the detail view for the double-clicked item."""
        item_id = row.data(Qt.ItemDataRole.UserRole)
        dialog = ItemDetailDialog(self.service, item_id, self)
        dialog.exec()
        if dialog.photo_changed:                      # the thumbnail changed too
            self.refresh_list()

    def on_add_item(self) -> None:
        """Open the Add Item form. If an item was saved, redraw everything."""
        dialog = AddItemDialog(self.service, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.reload_categories()
            self.refresh_list()

    def on_delete_item(self) -> None:
        """Ask for confirmation, then delete the selected item."""
        row = self.item_list.currentItem()
        if row is None:
            return

        item_id = row.data(Qt.ItemDataRole.UserRole)
        item = self.service.get_item(item_id)
        if item is None:
            return

        answer = QMessageBox.question(
            self, "Delete item",
            'Delete "' + item["name"] + '" permanently?\n\n'
            "Its photo will be deleted too. This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)

        if answer == QMessageBox.StandardButton.Yes:
            self.service.delete_item(item_id, user="admin")
            self.reload_categories()
            self.refresh_list()