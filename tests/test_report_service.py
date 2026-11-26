import csv
import tempfile
import unittest
from datetime import date
from pathlib import Path

from src.db.db_manager import DatabaseManager
from src.services.image_service import ImageService
from src.services.item_service import ItemService
from src.services.loan_service import LoanService
from src.services.report_service import INVENTORY_COLUMNS, ReportService

TODAY = date(2026, 1, 1)


def item_data(serial, name, category="Electronics", quantity="2"):
    return {
        "name": name, "category": category, "manufacturer": "Acme",
        "model": "X1", "serial_no": serial, "quantity": quantity,
        "item_condition": "Good", "storage_location": "Shelf A1",
        "date_acquired": "2025-12-01",
    }


def person(who, due):
    return {"borrower_id": "ID-" + who, "borrower_name": "Person " + who,
            "role": "Student", "purpose": "Lab work", "due_date": due}


class TestReportService(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        self.db = DatabaseManager(self.folder / "test.db")
        self.db.initialize()
        self.items = ItemService(self.db, ImageService(data_dir=self.folder / "appdata"))
        self.loans = LoanService(self.db, self.items)
        self.reports = ReportService(self.items, self.loans)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def add_three_items(self):
        self.items.add_item(item_data("S1", "Oscilloscope", "Electronics"))
        self.items.add_item(item_data("S2", "Caliper", "Measuring"))
        self.items.add_item(item_data("S3", "Multimeter", "Electronics"))

    def names(self, rows, field="name"):
        return [row[field] for row in rows]

    def read_csv(self, path):
        with open(path, newline="", encoding="utf-8-sig") as file:
            return list(csv.reader(file))

    # ----- the rows -----

    def test_inventory_sorted_by_name(self):
        self.add_three_items()
        rows = self.reports.inventory_rows("name")
        self.assertEqual(self.names(rows), ["Caliper", "Multimeter", "Oscilloscope"])

    def test_inventory_sort_by_category_is_stable(self):
        self.add_three_items()
        rows = self.reports.inventory_rows("category")
        # Electronics first; inside it the name order (Multimeter, Oscilloscope) is kept
        self.assertEqual(self.names(rows), ["Multimeter", "Oscilloscope", "Caliper"])

    def test_inventory_rows_have_the_expected_columns(self):
        self.add_three_items()
        rows = self.reports.inventory_rows()
        self.assertEqual(list(rows[0].keys()), [c[0] for c in INVENTORY_COLUMNS])

    def test_history_status(self):
        item = self.items.add_item(item_data("S1", "Multimeter", quantity="3"))
        a = self.loans.borrow(item["item_id"], person("A", "2026-01-10"), today=TODAY)
        b = self.loans.borrow(item["item_id"], person("B", "2026-01-05"), today=TODAY)
        self.loans.borrow(item["item_id"], person("C", "2026-01-20"), today=TODAY)
        self.loans.return_item(b["loan"]["loan_id"], "Good", today=TODAY)

        rows = self.reports.history_rows(today=date(2026, 1, 15))
        self.assertEqual(self.names(rows, "status"), ["Overdue", "Returned", "Active"])
        self.assertEqual(rows[1]["return_condition"], "Good")
        self.assertEqual(rows[0]["returned_date"], "")

    def test_history_sorted_by_item_name(self):
        first = self.items.add_item(item_data("S1", "Multimeter"))
        second = self.items.add_item(item_data("S2", "Caliper"))
        self.loans.borrow(first["item_id"], person("A", "2026-01-10"), today=TODAY)
        self.loans.borrow(second["item_id"], person("A", "2026-01-10"), today=TODAY)
        rows = self.reports.history_rows("item_name")
        self.assertEqual(self.names(rows, "item_name"), ["Caliper", "Multimeter"])

    # ----- CSV -----

    def test_csv_export_writes_header_and_rows(self):
        self.add_three_items()
        path = self.folder / "inventory.csv"
        count = self.reports.export("inventory", "name", "csv", path)
        lines = self.read_csv(path)
        self.assertEqual(count, 3)
        self.assertEqual(len(lines), 4)                 # header + 3 rows
        self.assertEqual(lines[0][0], "ID")
        self.assertEqual(lines[1][1], "Caliper")

    def test_csv_protects_against_formula_injection(self):
        self.items.add_item(item_data("S1", "=SUM(1)"))
        path = self.folder / "inventory.csv"
        self.reports.export("inventory", "name", "csv", path)
        lines = self.read_csv(path)
        self.assertEqual(lines[1][1], "'=SUM(1)")

    def test_csv_with_no_rows_writes_only_the_header(self):
        path = self.folder / "empty.csv"
        count = self.reports.export("inventory", "name", "csv", path)
        self.assertEqual(count, 0)
        self.assertEqual(len(self.read_csv(path)), 1)

    def test_history_csv_export(self):
        item = self.items.add_item(item_data("S1", "Multimeter"))
        self.loans.borrow(item["item_id"], person("A", "2026-01-10"), today=TODAY)
        path = self.folder / "history.csv"
        count = self.reports.export("history", "loan_id", "csv", path)
        lines = self.read_csv(path)
        self.assertEqual(count, 1)
        self.assertEqual(lines[0][0], "Loan")
        self.assertEqual(lines[1][1], "Multimeter")

    # ----- PDF -----

    def test_pdf_export_creates_a_pdf(self):
        self.add_three_items()
        path = self.folder / "inventory.pdf"
        count = self.reports.export("inventory", "category", "pdf", path)
        self.assertEqual(count, 3)
        data = path.read_bytes()
        self.assertTrue(data.startswith(b"%PDF"))
        self.assertTrue(len(data) > 500)

    def test_pdf_with_no_rows_still_works(self):
        path = self.folder / "empty.pdf"
        self.assertEqual(self.reports.export("history", "loan_id", "pdf", path), 0)
        self.assertTrue(path.read_bytes().startswith(b"%PDF"))

    def test_pdf_handles_special_characters(self):
        self.items.add_item(item_data("S1", "A&B <Tool>"))
        path = self.folder / "special.pdf"
        self.reports.export("inventory", "name", "pdf", path)
        self.assertTrue(path.read_bytes().startswith(b"%PDF"))

    # ----- bad options -----

    def test_unknown_options_are_rejected(self):
        path = self.folder / "x.csv"
        with self.assertRaises(ValueError):
            self.reports.export("inventory", "colour", "csv", path)
        with self.assertRaises(ValueError):
            self.reports.export("secrets", "name", "csv", path)
        with self.assertRaises(ValueError):
            self.reports.export("inventory", "name", "docx", path)


if __name__ == "__main__":
    unittest.main()