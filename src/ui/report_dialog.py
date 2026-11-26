# Reports window (feature F10) - Admin only

from datetime import date
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QFormLayout,
                               QHBoxLayout, QMessageBox, QPushButton,
                               QVBoxLayout, QWidget)

from src.services.report_service import (HISTORY_SORTS, INVENTORY_SORTS,
                                         ReportService)
from src.services.session import current_username


class ReportDialog(QDialog):
    """Choose a report, a sort order and a format, then save it."""

    def __init__(self, reports: ReportService, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.reports = reports
        self.setWindowTitle("Reports")
        self.setMinimumWidth(420)

        self.type_box = QComboBox()
        self.type_box.addItems(["Current inventory", "Borrowing history"])
        self.type_box.currentIndexChanged.connect(self.fill_sort_options)

        self.sort_box = QComboBox()

        self.format_box = QComboBox()
        self.format_box.addItems(["CSV (opens in Excel)", "PDF"])

        form = QFormLayout()
        form.addRow("Report:", self.type_box)
        form.addRow("Sort by:", self.sort_box)
        form.addRow("Format:", self.format_box)

        export_button = QPushButton("Export...")
        export_button.clicked.connect(self.on_export)
        close_button = QPushButton("Close")
        close_button.clicked.connect(self.accept)

        button_row = QHBoxLayout()
        button_row.addStretch()
        button_row.addWidget(export_button)
        button_row.addWidget(close_button)

        layout = QVBoxLayout()
        layout.addLayout(form)
        layout.addLayout(button_row)
        self.setLayout(layout)

        self.fill_sort_options()

    def sort_options(self):
        """The sort choices for the selected report."""
        if self.type_box.currentIndex() == 0:
            return INVENTORY_SORTS
        return HISTORY_SORTS

    def fill_sort_options(self) -> None:
        """Refill the Sort by box when the report type changes."""
        self.sort_box.clear()
        for label, _field in self.sort_options():
            self.sort_box.addItem(label)

    def on_export(self) -> None:
        """Ask where to save, then write the file."""
        is_inventory = self.type_box.currentIndex() == 0
        is_csv = self.format_box.currentIndex() == 0
        sort_field = self.sort_options()[self.sort_box.currentIndex()][1]

        report_type = "inventory" if is_inventory else "history"
        file_format = "csv" if is_csv else "pdf"
        extension = "." + file_format

        default_name = ("inventory_" if is_inventory else "borrowing_history_") \
            + date.today().isoformat() + extension
        file_filter = "CSV files (*.csv)" if is_csv else "PDF files (*.pdf)"

        path, _ = QFileDialog.getSaveFileName(
            self, "Save report", str(Path.home() / default_name), file_filter)
        if path == "":                                   # the admin pressed Cancel
            return
        if not path.lower().endswith(extension):
            path += extension

        try:
            count = self.reports.export(report_type, sort_field, file_format,
                                        Path(path), user=current_username())
        except (OSError, ValueError) as error:
            QMessageBox.warning(
                self, "Cannot save report",
                "The report could not be saved.\n\n" + str(error)
                + "\n\nIf the file is open in Excel or a PDF viewer, close it and try again.")
            return

        QMessageBox.information(self, "Report saved",
                                str(count) + " row(s) saved to:\n" + path)