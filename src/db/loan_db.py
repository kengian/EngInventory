# Loan database helper: the SQL for loans and the waitlist.
#
# These methods do NOT commit. LoanService puts several of them inside ONE
# transaction ("with db.conn:"), so a crash can never leave a half-finished
# change in the database (PDF section 4.2, data safety).
#
# Complexity: every single-row call is O(log n); the get_* lists are O(n).

import sqlite3
from typing import Any, Dict, List, Optional


class LoanDatabase:
    """SQL for the loans and waitlist tables."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    # ---------- loans ----------

    def create_loan(self, item_id: int, borrower: Dict[str, Any],
                    borrowed_date: str, due_date: str) -> int:
        """Save a new loan and return its loan_id. O(log n)"""
        cursor = self.conn.execute(
            "INSERT INTO loans (item_id, borrower_id, borrower_name, role, "
            "purpose, borrowed_date, due_date) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (item_id, borrower["borrower_id"], borrower["borrower_name"],
             borrower["role"], borrower["purpose"], borrowed_date, due_date))
        return cursor.lastrowid

    def mark_returned(self, loan_id: int, returned_date: str, condition: str) -> None:
        """Record the return date and condition. O(log n)"""
        self.conn.execute(
            "UPDATE loans SET returned_date = ?, return_condition = ? WHERE loan_id = ?",
            (returned_date, condition, loan_id))

    def reopen_loan(self, loan_id: int) -> None:
        """Undo a return: the loan is active again. O(log n)"""
        self.conn.execute(
            "UPDATE loans SET returned_date = NULL, return_condition = NULL "
            "WHERE loan_id = ?", (loan_id,))

    def delete_loan(self, loan_id: int) -> None:
        """Delete a loan row. O(log n)"""
        self.conn.execute("DELETE FROM loans WHERE loan_id = ?", (loan_id,))

    def get_loan(self, loan_id: int) -> Optional[Dict[str, Any]]:
        """One loan as a dictionary, or None. O(log n)"""
        row = self.conn.execute(
            "SELECT * FROM loans WHERE loan_id = ?", (loan_id,)).fetchone()
        if row is None:
            return None
        return dict(row)

    def get_active_loans(self) -> List[Dict[str, Any]]:
        """Every loan that has not been returned. O(n)"""
        rows = self.conn.execute(
            "SELECT * FROM loans WHERE returned_date IS NULL ORDER BY loan_id").fetchall()
        return [dict(row) for row in rows]

    def get_loan_history(self) -> List[Dict[str, Any]]:
        """Every loan ever made, with the item name (for reports). O(n)"""
        rows = self.conn.execute(
            "SELECT loans.*, items.name AS item_name FROM loans "
            "JOIN items ON items.item_id = loans.item_id "
            "ORDER BY loans.loan_id").fetchall()
        return [dict(row) for row in rows]

    # ---------- waitlist ----------

    def add_waiting(self, entry: Dict[str, Any], wait_id: Optional[int] = None) -> int:
        """Add someone to a waitlist and return the wait_id.
        Giving wait_id puts a person back in their ORIGINAL place (used by undo). O(log n)"""
        columns = ("item_id", "borrower_id", "borrower_name", "role",
                   "purpose", "due_date", "requested_date")
        values = [entry[name] for name in columns]
        if wait_id is None:
            cursor = self.conn.execute(
                "INSERT INTO waitlist (item_id, borrower_id, borrower_name, role, "
                "purpose, due_date, requested_date) VALUES (?, ?, ?, ?, ?, ?, ?)",
                values)
        else:
            cursor = self.conn.execute(
                "INSERT INTO waitlist (wait_id, item_id, borrower_id, borrower_name, "
                "role, purpose, due_date, requested_date) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", [wait_id] + values)
        return cursor.lastrowid

    def delete_waiting(self, wait_id: int) -> None:
        """Remove someone from a waitlist. O(log n)"""
        self.conn.execute("DELETE FROM waitlist WHERE wait_id = ?", (wait_id,))

    def get_waiting(self) -> List[Dict[str, Any]]:
        """Everyone waiting, in line order. O(n)"""
        rows = self.conn.execute(
            "SELECT * FROM waitlist ORDER BY wait_id").fetchall()
        return [dict(row) for row in rows]

    # ---------- stock ----------

    def adjust_stock(self, item_id: int, available_delta: int, quantity_delta: int) -> None:
        """Add (or subtract) from an item's available and quantity. O(log n)"""
        self.conn.execute(
            "UPDATE items SET available = available + ?, quantity = quantity + ? "
            "WHERE item_id = ?", (available_delta, quantity_delta, item_id))