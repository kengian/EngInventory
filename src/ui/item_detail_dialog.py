# Item detail view (feature F2: the photo also shows in the detail view)

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog, QFileDialog, QFormLayout, QHBoxLayout,
                               QLabel, QMessageBox, QPushButton, QVBoxLayout,
                               QWidget)

from src.services.item_service import ItemService
from src.services.session import current_username



class ItemDetailDialog(QDialog):
    """Shows one item with its big photo and all its specifications."""

    def __init__(self, service: ItemService, item_id: int,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.service = service
        self.item_id = item_id
        self.photo_changed = False          # the main window checks this afterwards

        self.setWindowTitle("Item Details")
        self.setMinimumWidth(420)

        self.photo_label = QLabel()
        self.photo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo_label.setMinimumHeight(340)
        self.photo_label.setStyleSheet("border: 1px solid gray;")

        self.form = QFormLayout()           # the rows are filled in by load_item()

        self.change_button = QPushButton("Change Photo...")
        self.change_button.clicked.connect(self.on_change_photo)
        close_button = QPushButton("Close")
        close_button.clicked.connect(self.accept)

        button_row = QHBoxLayout()
        button_row.addWidget(self.change_button)
        button_row.addStretch()
        button_row.addWidget(close_button)

        layout = QVBoxLayout()
        layout.addWidget(self.photo_label)
        layout.addLayout(self.form)
        layout.addLayout(button_row)
        self.setLayout(layout)

        self.load_item()

    def load_item(self) -> None:
        """Fill the photo and the specification rows from the service."""
        item = self.service.get_item(self.item_id)
        if item is None:
            self.photo_label.setText("This item no longer exists")
            return

        # ----- the big photo -----
        file_name = item["image_file"]
        pixmap = QPixmap()
        if file_name:
            pixmap = QPixmap(str(self.service.images.get_image_path(file_name)))

        if file_name and not pixmap.isNull():
            self.photo_label.setPixmap(pixmap.scaled(
                320, 320, Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))
        else:
            self.photo_label.setText("No photo")

        # ----- the specifications -----
        while self.form.rowCount() > 0:               # clear the old rows
            self.form.removeRow(0)

        rows = [
            ("Item ID", str(item["item_id"])),
            ("Name", item["name"]),
            ("Category", item["category"]),
            ("Manufacturer", item["manufacturer"]),
            ("Model", item["model"]),
            ("Serial No.", item["serial_no"]),
            ("Quantity", str(item["quantity"])),
            ("Available", str(item["available"])),
            ("Condition", item["item_condition"]),
            ("Storage Location", item["storage_location"]),
            ("Date Acquired", item["date_acquired"]),
        ]
        for label, value in rows:
            self.form.addRow(label + ":", QLabel(value))

    def on_change_photo(self) -> None:
        """Pick a new photo. The old photo files are deleted by the service."""
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose a new photo", "", "Images (*.jpg *.jpeg *.png)")
        if path == "":
            return

        try:
                        self.service.replace_item_image(self.item_id, Path(path), user=current_username())
        except ValueError as error:
            QMessageBox.warning(self, "Cannot use this photo", str(error))
            return

        self.photo_changed = True
        self.load_item()