import tempfile
import unittest
from datetime import date
from pathlib import Path

from src.db.db_manager import DatabaseManager
from src.services.image_service import ImageService
from src.services.item_service import ItemService
from src.services.loan_service import LoanService

TODAY = date(2026, 1, 1)


def item_data(serial, name="Multimeter", quantity="2"):
    return {
        "name": name, "category": "Electronics", "manufacturer": "Fluke",
        "model": "117", "serial_no": serial, "quantity": quantity,
        "item_condition": "Good", "storage_location": "Shelf A1",
        "date_acquired": "2025-12-01",
    }


def person(who="A", due="2026-01-10"):
    return {
        "borrower_id": "ID-" + who, "borrower_name": "Person " + who,
        "role": "Student", "purpose": "Lab work", "due_date": due,
    }


class TestLoanService(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        folder = Path(self.tmp.name)
        self.db_path = folder / "test.db"
        self.db = DatabaseManager(self.db_path)
        self.db.initialize()
        self.images = ImageService(data_dir=folder / "appdata")
        self.items = ItemService(self.db, self.images)
        self.loans = LoanService(self.db, self.items)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def new_item(self, serial="S1", quantity="2", name="Multimeter"):
        return self.items.add_item(item_data(serial, name, quantity))

    def borrow(self, item, who="A", due="2026-01-10"):
        return self.loans.borrow(item["item_id"], person(who, due), today=TODAY)

    # ----- borrow and waitlist (F5, F6) -----

    def test_borrow_creates_loan_and_lowers_available(self):
        item = self.new_item(quantity="2")
        result = self.borrow(item)
        self.assertEqual(result["status"], "borrowed")
        self.assertEqual(result["loan"]["due_date"], "2026-01-10")
        self.assertEqual(item["available"], 1)
        self.assertEqual(len(self.loans.get_active_loans()), 1)

    def test_borrow_when_none_available_joins_waitlist(self):
        item = self.new_item(quantity="1")
        self.borrow(item, "A")
        second = self.borrow(item, "B")
        third = self.borrow(item, "C")
        self.assertEqual(second["status"], "waitlisted")
        self.assertEqual(second["position"], 1)
        self.assertEqual(third["position"], 2)
        self.assertEqual(item["available"], 0)
        self.assertEqual(self.loans.waitlist_size(item["item_id"]), 2)

    def test_borrow_validation(self):
        item = self.new_item()
        bad_forms = [
            dict(person(), borrower_name=""),
            dict(person(), borrower_id="  "),
            dict(person(), purpose=""),
            dict(person(), role="Teacher"),
            dict(person(), due_date="2025-12-31"),      # in the past
            dict(person(), due_date="tomorrow"),
        ]
        for form in bad_forms:
            with self.subTest(form=form):
                with self.assertRaises(ValueError):
                    self.loans.borrow(item["item_id"], form, today=TODAY)
        self.assertEqual(item["available"], 2)          # nothing was borrowed

    def test_same_borrower_cannot_borrow_twice(self):
        item = self.new_item()
        self.borrow(item, "A")
        with self.assertRaises(ValueError):
            self.borrow(item, "A")

    def test_same_borrower_cannot_wait_twice(self):
        item = self.new_item(quantity="1")
        self.borrow(item, "A")
        self.borrow(item, "B")
        with self.assertRaises(ValueError):
            self.borrow(item, "B")

    def test_borrow_unknown_item(self):
        with self.assertRaises(ValueError):
            self.loans.borrow(999, person(), today=TODAY)

    def test_item_with_no_units_left_cannot_be_borrowed(self):
        item = self.new_item(quantity="1")
        loan = self.borrow(item, "A")["loan"]
        self.loans.return_item(loan["loan_id"], "Lost", today=TODAY)
        self.assertEqual(item["quantity"], 0)
        with self.assertRaises(ValueError):
            self.borrow(item, "B")

    # ----- return (F7) -----

    def test_return_good_restores_available(self):
        item = self.new_item(quantity="1")
        loan = self.borrow(item)["loan"]
        self.assertEqual(item["available"], 0)
        self.loans.return_item(loan["loan_id"], "Good", today=date(2026, 1, 5))
        self.assertEqual(item["available"], 1)
        self.assertEqual(self.loans.get_active_loans(), [])
        saved = self.db.conn.execute(
            "SELECT returned_date FROM loans WHERE loan_id = ?",
            (loan["loan_id"],)).fetchone()[0]
        self.assertEqual(saved, "2026-01-05")

    def test_return_damaged_is_saved_in_history(self):
        item = self.new_item(quantity="1")
        loan = self.borrow(item)["loan"]
        self.loans.return_item(loan["loan_id"], "Damaged", today=TODAY)
        history = self.loans.get_loan_history()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["return_condition"], "Damaged")
        self.assertEqual(history[0]["item_name"], "Multimeter")
        self.assertEqual(item["available"], 1)

    def test_return_lost_lowers_quantity(self):
        item = self.new_item(quantity="2")
        loan = self.borrow(item)["loan"]                 # available 1
        self.loans.return_item(loan["loan_id"], "Lost", today=TODAY)
        self.assertEqual(item["quantity"], 1)
        self.assertEqual(item["available"], 1)
        saved = self.db.get_item(item["item_id"])
        self.assertEqual(saved["quantity"], 1)
        self.assertEqual(saved["available"], 1)

    def test_return_promotes_first_in_line(self):
        item = self.new_item(quantity="1")
        first = self.borrow(item, "A")["loan"]
        self.borrow(item, "B")
        self.borrow(item, "C")
        result = self.loans.return_item(first["loan_id"], "Good", today=TODAY)
        self.assertEqual(result["promoted_loan"]["borrower_id"], "ID-B")
        self.assertEqual(self.loans.waitlist_size(item["item_id"]), 1)
        self.assertEqual(self.loans.next_in_line(item["item_id"])["borrower_id"], "ID-C")
        self.assertEqual(item["available"], 0)
        self.assertEqual(len(self.loans.get_active_loans()), 1)

    def test_promotion_due_date(self):
        # the requested due date is still in the future: keep it
        first_item = self.new_item("S1", "1")
        a_loan = self.borrow(first_item, "A")["loan"]
        self.borrow(first_item, "B", due="2026-01-10")
        result = self.loans.return_item(a_loan["loan_id"], "Good", today=date(2026, 1, 5))
        self.assertEqual(result["promoted_loan"]["due_date"], "2026-01-10")

        # the requested due date already passed: use 7 days from today
        second_item = self.new_item("S2", "1")
        c_loan = self.borrow(second_item, "A")["loan"]
        self.borrow(second_item, "B", due="2026-01-03")
        result = self.loans.return_item(c_loan["loan_id"], "Good", today=date(2026, 1, 5))
        self.assertEqual(result["promoted_loan"]["due_date"], "2026-01-12")

    def test_lost_return_does_not_promote(self):
        item = self.new_item(quantity="1")
        loan = self.borrow(item, "A")["loan"]
        self.borrow(item, "B")
        result = self.loans.return_item(loan["loan_id"], "Lost", today=TODAY)
        self.assertIsNone(result["promoted_loan"])
        self.assertEqual(item["quantity"], 0)
        self.assertEqual(self.loans.waitlist_size(item["item_id"]), 1)

    def test_return_unknown_or_twice(self):
        with self.assertRaises(ValueError):
            self.loans.return_item(999, "Good", today=TODAY)
        item = self.new_item()
        loan = self.borrow(item)["loan"]
        self.loans.return_item(loan["loan_id"], "Good", today=TODAY)
        with self.assertRaises(ValueError):
            self.loans.return_item(loan["loan_id"], "Good", today=TODAY)

    def test_bad_return_condition(self):
        item = self.new_item()
        loan = self.borrow(item)["loan"]
        with self.assertRaises(ValueError):
            self.loans.return_item(loan["loan_id"], "Broken", today=TODAY)

    # ----- overdue (F8) -----

    def test_overdue_most_overdue_first(self):
        item = self.new_item(quantity="3")
        self.borrow(item, "A", due="2026-01-10")
        self.borrow(item, "B", due="2026-01-05")
        self.borrow(item, "C", due="2026-01-20")          # not overdue yet
        overdue = self.loans.get_overdue(today=date(2026, 1, 15))
        self.assertEqual([row["borrower_id"] for row in overdue], ["ID-B", "ID-A"])
        self.assertEqual([row["days_overdue"] for row in overdue], [10, 5])

    def test_no_overdue_returns_empty(self):
        item = self.new_item()
        self.borrow(item, "A", due="2026-01-10")
        self.assertEqual(self.loans.get_overdue(today=date(2026, 1, 5)), [])

    # ----- undo (F9) -----

    def test_undo_restores_loan(self):
        item = self.new_item(quantity="1")
        loan = self.borrow(item)["loan"]
        self.loans.return_item(loan["loan_id"], "Good", today=TODAY)
        self.assertEqual(item["available"], 1)
        self.loans.undo_last_return()
        self.assertEqual(item["available"], 0)
        self.assertEqual(len(self.loans.get_active_loans()), 1)
        self.assertIsNone(loan["returned_date"])
        saved = self.db.conn.execute(
            "SELECT returned_date FROM loans WHERE loan_id = ?",
            (loan["loan_id"],)).fetchone()[0]
        self.assertIsNone(saved)

    def test_undo_with_nothing_raises(self):
        self.assertFalse(self.loans.can_undo())
        with self.assertRaises(ValueError):
            self.loans.undo_last_return()

    def test_undo_after_promotion_keeps_waitlist_order(self):
        item = self.new_item(quantity="1")
        a_loan = self.borrow(item, "A")["loan"]
        self.borrow(item, "B")
        self.borrow(item, "C")
        self.loans.return_item(a_loan["loan_id"], "Good", today=TODAY)   # B promoted
        self.loans.undo_last_return()

        holders = [loan["borrower_id"] for loan in self.loans.get_active_loans()]
        self.assertEqual(holders, ["ID-A"])
        self.assertEqual(self.loans.next_in_line(item["item_id"])["borrower_id"], "ID-B")
        self.assertEqual(self.loans.waitlist_size(item["item_id"]), 2)
        self.assertEqual(item["available"], 0)

        again = self.loans.return_item(a_loan["loan_id"], "Good", today=TODAY)
        self.assertEqual(again["promoted_loan"]["borrower_id"], "ID-B")   # B is still first

    def test_undo_blocked_if_borrowed_again(self):
        item = self.new_item(quantity="1")
        loan = self.borrow(item, "A")["loan"]
        self.loans.return_item(loan["loan_id"], "Good", today=TODAY)
        self.borrow(item, "B")                            # takes the returned unit
        with self.assertRaises(ValueError):
            self.loans.undo_last_return()

    def test_undo_lost_return_restores_quantity(self):
        item = self.new_item(quantity="2")
        loan = self.borrow(item)["loan"]
        self.loans.return_item(loan["loan_id"], "Lost", today=TODAY)
        self.assertEqual(item["quantity"], 1)
        self.loans.undo_last_return()
        self.assertEqual(item["quantity"], 2)
        self.assertEqual(item["available"], 1)
        self.assertEqual(self.db.get_item(item["item_id"])["quantity"], 2)
        self.assertEqual(len(self.loans.get_active_loans()), 1)

    # ----- other rules -----

    def test_can_delete_item(self):
        item = self.new_item(quantity="1")
        self.assertTrue(self.loans.can_delete_item(item["item_id"]))
        a_loan = self.borrow(item, "A")["loan"]
        self.assertFalse(self.loans.can_delete_item(item["item_id"]))
        self.borrow(item, "B")
        result = self.loans.return_item(a_loan["loan_id"], "Good", today=TODAY)
        self.assertFalse(self.loans.can_delete_item(item["item_id"]))   # B holds it now
        self.loans.return_item(result["promoted_loan"]["loan_id"], "Good", today=TODAY)
        self.assertTrue(self.loans.can_delete_item(item["item_id"]))

    def test_state_survives_restart(self):
        item = self.new_item(quantity="1")
        a_loan = self.borrow(item, "A")["loan"]
        self.borrow(item, "B")

        second_db = DatabaseManager(self.db_path)         # "start the app again"
        try:
            second_items = ItemService(second_db, self.images)
            second_loans = LoanService(second_db, second_items)
            self.assertEqual(len(second_loans.get_active_loans()), 1)
            self.assertEqual(second_loans.waitlist_size(item["item_id"]), 1)
            result = second_loans.return_item(a_loan["loan_id"], "Good", today=TODAY)
            self.assertEqual(result["promoted_loan"]["borrower_id"], "ID-B")
        finally:
            second_db.close()

    def test_active_loans_for_borrower(self):
        first = self.new_item("S1")
        second = self.new_item("S2", name="Caliper")
        self.borrow(first, "A")
        self.borrow(second, "A")
        self.borrow(first, "B")
        self.assertEqual(len(self.loans.get_active_loans_for_borrower("id-a")), 2)
        self.assertEqual(len(self.loans.get_active_loans_for_borrower("ID-B")), 1)


if __name__ == "__main__":
    unittest.main()