# Report service (feature F10)
# Builds the rows for two reports, sorts them with OUR Merge Sort (D8, stable),
# and writes them to CSV or PDF.
#
# Complexity table (n = number of rows):
# inventory_rows / history_rows -> O(n log n)   (Merge Sort)
# CSV export                    -> O(n)
# PDF export                    -> O(n)

import csv
import logging
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from src.dsa.merge_sort import merge_sort
from src.services.item_service import ItemService
from src.services.loan_service import LoanService

logger = logging.getLogger("enginventory")

# (field name, column title, relative width in the PDF)
INVENTORY_COLUMNS = [
    ("item_id", "ID", 7), ("name", "Name", 20), ("category", "Category", 13),
    ("manufacturer", "Manufacturer", 13), ("model", "Model", 11),
    ("serial_no", "Serial No.", 13), ("quantity", "Qty", 6),
    ("available", "Avail.", 7), ("item_condition", "Condition", 10),
    ("storage_location", "Location", 15), ("date_acquired", "Acquired", 11),
]
HISTORY_COLUMNS = [
    ("loan_id", "Loan", 6), ("item_name", "Item", 18), ("borrower_id", "Borrower ID", 12),
    ("borrower_name", "Borrower", 15), ("role", "Role", 9), ("purpose", "Purpose", 17),
    ("borrowed_date", "Borrowed", 11), ("due_date", "Due", 11),
    ("returned_date", "Returned", 11), ("return_condition", "Condition", 10),
    ("status", "Status", 9),
]

# (text shown to the user, field to sort by)
INVENTORY_SORTS = [
    ("Name (A-Z)", "name"), ("Category", "category"),
    ("Storage location", "storage_location"), ("Date acquired", "date_acquired"),
    ("Item ID", "item_id"),
]
HISTORY_SORTS = [
    ("Loan order (oldest first)", "loan_id"), ("Borrowed date", "borrowed_date"),
    ("Due date", "due_date"), ("Borrower name", "borrower_name"),
    ("Item name", "item_name"), ("Status", "status"),
]

NUMBER_FIELDS = ["item_id", "loan_id", "quantity", "available"]


def _sort_key(field: str):
    """Make the key function that Merge Sort uses for this column. O(1)"""
    def key(row: Dict[str, Any]) -> Any:
        value = row[field]
        if field in NUMBER_FIELDS:
            return value
        return str(value).lower()
    return key


def _safe_cell(value: Any) -> str:
    """Stop Excel from running a cell as a formula (CSV injection). O(1)"""
    text = str(value)
    if text[:1] in ["=", "+", "-", "@", "\t", "\r"]:
        return "'" + text
    return text


class ReportService:
    """Builds, sorts and exports the reports."""

    def __init__(self, items: ItemService, loans: LoanService) -> None:
        self.items = items
        self.loans = loans

    # ---------- the rows ----------

    def inventory_rows(self, sort_by: str = "name") -> List[Dict[str, Any]]:
        """Every item as a row, sorted with Merge Sort. O(n log n)"""
        rows = []
        for item in self.items.list_items_by_name():
            row = {}
            for field, _title, _width in INVENTORY_COLUMNS:
                row[field] = item[field]
            rows.append(row)
        return self._sorted(rows, INVENTORY_COLUMNS, sort_by)

    def history_rows(self, sort_by: str = "loan_id",
                     today: Optional[date] = None) -> List[Dict[str, Any]]:
        """Every loan ever made as a row, sorted with Merge Sort. O(n log n)"""
        today_text = (today or date.today()).isoformat()
        rows = []
        for loan in self.loans.get_loan_history():
            row = {}
            for field, _title, _width in HISTORY_COLUMNS:
                if field == "status":
                    continue
                value = loan.get(field)
                row[field] = "" if value is None else value

            if row["returned_date"] != "":
                row["status"] = "Returned"
            elif row["due_date"] < today_text:
                row["status"] = "Overdue"
            else:
                row["status"] = "Active"
            rows.append(row)
        return self._sorted(rows, HISTORY_COLUMNS, sort_by)

    def _sorted(self, rows: List[Dict[str, Any]],
                columns: List[Tuple[str, str, int]], sort_by: str) -> List[Dict[str, Any]]:
        """Sort with our stable Merge Sort. Raises ValueError for a bad column. O(n log n)"""
        known = [field for field, _title, _width in columns]
        if sort_by not in known:
            raise ValueError("Unknown sort option: " + str(sort_by))
        return merge_sort(rows, key=_sort_key(sort_by))

    # ---------- exporting ----------

    def export(self, report_type: str, sort_by: str, file_format: str,
               path: Path, user: str = "admin") -> int:
        """Write a report to a file. report_type: "inventory" or "history".
        file_format: "csv" or "pdf". Returns the number of rows written.
        Raises ValueError for bad options, OSError if the file cannot be written. O(n log n)"""
        if report_type == "inventory":
            rows = self.inventory_rows(sort_by)
            columns = INVENTORY_COLUMNS
            title = "Current Inventory"
        elif report_type == "history":
            rows = self.history_rows(sort_by)
            columns = HISTORY_COLUMNS
            title = "Borrowing History"
        else:
            raise ValueError("Unknown report type: " + str(report_type))

        if file_format == "csv":
            self._write_csv(rows, columns, Path(path))
        elif file_format == "pdf":
            self._write_pdf(title, rows, columns, Path(path), user)
        else:
            raise ValueError("Unknown file format: " + str(file_format))

        logger.info("REPORT user=%s type=%s format=%s rows=%s",
                    user, report_type, file_format, len(rows))
        return len(rows)

    def _write_csv(self, rows: List[Dict[str, Any]],
                   columns: List[Tuple[str, str, int]], path: Path) -> None:
        """Write a CSV file that opens correctly in Excel. O(n)"""
        with open(path, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow([title for _field, title, _width in columns])
            for row in rows:
                writer.writerow([_safe_cell(row[field]) for field, _title, _width in columns])

    def _write_pdf(self, title: str, rows: List[Dict[str, Any]],
                   columns: List[Tuple[str, str, int]], path: Path, user: str) -> None:
        """Write a landscape A4 PDF with a table. O(n)"""
        styles = getSampleStyleSheet()
        cell_style = ParagraphStyle("cell", parent=styles["BodyText"],
                                    fontSize=7, leading=9)
        head_style = ParagraphStyle("head", parent=cell_style,
                                    fontName="Helvetica-Bold", textColor=colors.white)

        data = [[Paragraph(escape(col_title), head_style)
                 for _field, col_title, _width in columns]]
        for row in rows:
            data.append([Paragraph(escape(str(row[field])), cell_style)
                         for field, _title, _width in columns])

        page = landscape(A4)
        margin = 12 * mm
        usable_width = page[0] - 2 * margin
        total_weight = sum(width for _field, _title, width in columns)
        col_widths = [usable_width * width / total_weight
                      for _field, _title, width in columns]

        table = Table(data, colWidths=col_widths, repeatRows=1 if len(data) > 1 else 0)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2F4F6F")),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, colors.HexColor("#F2F5F8")]),
        ]))

        stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        story = [
            Paragraph(escape(title), styles["Title"]),
            Paragraph("Generated " + stamp + " by " + escape(user) + "   |   "
                      + str(len(rows)) + " row(s)", styles["Normal"]),
            Spacer(1, 6 * mm),
            table,
        ]
        document = SimpleDocTemplate(str(path), pagesize=page, leftMargin=margin,
                                     rightMargin=margin, topMargin=margin,
                                     bottomMargin=margin, title=title)
        document.build(story)