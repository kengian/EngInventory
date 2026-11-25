# Loan service (features F5, F6, F7, F8, F9)
#
# DSA used here:
#   Linked List -> the store of all ACTIVE loans            (D7)
#   Hash Table  -> find a loan by id, catch duplicates      (D1)
#   Queue       -> one FIFO waitlist per item               (D4)
#   Min-Heap    -> overdue loans, most overdue first        (D6)
#   Stack       -> the returns that can be undone           (D5)
#
# Every change goes to SQLite first (in ONE transaction), and only if that
# worked do we update the in-memory structures (write-through).
#
# Complexity table (n = active loans, m = overdue loans, k = people waiting):
# borrow                  -> O(1) average + SQL O(log n)
# return_item             -> O(n)   (removing from the linked list)
# undo_last_return        -> O(n + k)
# get_overdue             -> O(n + m log m)   (heapify, then extract_min m times)
# get_active_loans        -> O(n)
# waitlist_size/next      -> O(1)
# loading at start-up     -> O(n + w)

import logging
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from src.db.db_manager import DatabaseManager
from src.db.loan_db import LoanDatabase
from src.dsa.hash_table import HashTable
from src.dsa.linked_list import LinkedList
from src.dsa.min_heap import MinHeap
from src.dsa.my_queue import Queue
from src.dsa.stack import Stack
from src.services.item_service import ItemService

logger = logging.getLogger("enginventory")

ROLES = ["Student", "Faculty"]
RETURN_CONDITIONS = ["Good", "Damaged", "Lost"]
DEFAULT_LOAN_DAYS = 7
MAX_TEXT_LENGTH = 100


def validate_borrower(data: Dict[str, Any], today: date) -> Dict[str, Any]:
    """Check the borrow form. Returns a clean copy, or raises ValueError
    with a clear message. O(1)"""
    clean: Dict[str, Any] = {}
    for field, label in [("borrower_id", "ID number"),
                         ("borrower_name", "Name"),
                         ("purpose", "Purpose")]:
        text = str(data.get(field, "")).strip()
        if text == "":
            raise ValueError(label + " is required")
        if len(text) > MAX_TEXT_LENGTH:
            raise ValueError(label + " must be at most 100 characters")
        clean[field] = text
    clean["borrower_id"] = clean["borrower_id"].upper()

    role = str(data.get("role", "")).strip()
    if role not in ROLES:
        raise ValueError("Role must be Student or Faculty")
    clean["role"] = role

    due_text = str(data.get("due_date", "")).strip()
    try:
        due = datetime.strptime(due_text, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("Due date must look like YYYY-MM-DD (example: 2026-01-15)")
    if due < today:
        raise ValueError("Due date cannot be in the past")
    clean["due_date"] = due.isoformat()
    return clean


def _key(item_id: int, borrower_id: str) -> str:
    """One text key for 'this borrower + this item'. O(1)"""
    return str(item_id) + "|" + borrower_id


class LoanService:
    """Borrow, waitlist, return, overdue and undo."""

    def __init__(self, db: DatabaseManager, items: ItemService) -> None:
        self.db = db
        self.items = items
        self.loan_db = LoanDatabase(db.conn)

        self.active_loans = LinkedList()      # D7: loans not yet returned
        self.loans_by_id = HashTable()        # loan_id -> loan
        self.borrowed_keys = HashTable()      # "item|borrower" -> loan_id
        self.waitlists = HashTable()          # item_id -> Queue of waiting entries
        self.waiting_keys = HashTable()       # "item|borrower" -> True
        self.undo_stack = Stack()             # D5: returns that can be undone

        self._load_from_database()

    # ================= borrow (F5) and waitlist (F6) =================

    def borrow(self, item_id: int, borrower: Dict[str, Any], user: str = "admin",
               today: Optional[date] = None) -> Dict[str, Any]:
        """Borrow an item, or join its waitlist if none is available.
        Returns {"status": "borrowed", "loan": ...} or
                {"status": "waitlisted", "entry": ..., "position": ...}.
        Raises ValueError with a clear message if something is wrong. O(1) average"""
        today = today or date.today()

        item = self.items.get_item(item_id)
        if item is None:
            raise ValueError("Item not found")

        clean = validate_borrower(borrower, today)
        key = _key(item_id, clean["borrower_id"])
        if self.borrowed_keys.contains(key):
            raise ValueError("This borrower already has this item")
        if self.waiting_keys.contains(key):
            raise ValueError("This borrower is already on the waitlist for this item")
        if item["quantity"] == 0:
            raise ValueError("No units of this item are left (all were lost)")

        if item["available"] > 0:
            with self.db.conn:                            # ONE transaction
                loan_id = self.loan_db.create_loan(
                    item_id, clean, today.isoformat(), clean["due_date"])
                self.loan_db.adjust_stock(item_id, -1, 0)
            loan = self.loan_db.get_loan(loan_id)

            self._track_loan(loan)
            self._change_stock(item_id, -1, 0)
            logger.info("BORROW user=%s loan_id=%s item_id=%s borrower=%s due=%s",
                        user, loan_id, item_id, clean["borrower_id"], clean["due_date"])
            return {"status": "borrowed", "loan": loan}

        entry = {
            "item_id": item_id,
            "borrower_id": clean["borrower_id"],
            "borrower_name": clean["borrower_name"],
            "role": clean["role"],
            "purpose": clean["purpose"],
            "due_date": clean["due_date"],
            "requested_date": today.isoformat(),
        }
        with self.db.conn:
            entry["wait_id"] = self.loan_db.add_waiting(entry)

        self._track_waiting(entry)
        position = self._queue_for(item_id).size()
        logger.info("WAITLIST user=%s item_id=%s borrower=%s position=%s",
                    user, item_id, clean["borrower_id"], position)
        return {"status": "waitlisted", "entry": entry, "position": position}

    # ================= return (F7) and undo (F9) =================

    def return_item(self, loan_id: int, condition: str, user: str = "admin",
                    today: Optional[date] = None) -> Dict[str, Any]:
        """Return a loan. condition is Good, Damaged or Lost.
        If someone is waiting, the first in line becomes the borrower.
        Returns {"loan": ..., "promoted_loan": ... or None}. O(n)"""
        today = today or date.today()

        if condition not in RETURN_CONDITIONS:
            raise ValueError("Condition must be Good, Damaged or Lost")
        if not self.loans_by_id.contains(loan_id):
            raise ValueError("Loan not found, or it was already returned")

        loan = self.loans_by_id.get(loan_id)
        item_id = loan["item_id"]

        lost = (condition == "Lost")
        available_delta = 0 if lost else 1       # a lost unit can't be lent again
        quantity_delta = -1 if lost else 0

        queue = self._queue_for(item_id)
        entry = None
        if not lost and not queue.is_empty():
            entry = queue.front()                # promote the first person in line

        new_loan_id = None
        with self.db.conn:                                    # ONE transaction
            self.loan_db.mark_returned(loan_id, today.isoformat(), condition)
            self.loan_db.adjust_stock(item_id, available_delta, quantity_delta)
            if entry is not None:
                due_date = self._promotion_due_date(entry, today)
                new_loan_id = self.loan_db.create_loan(
                    item_id, entry, today.isoformat(), due_date)
                self.loan_db.delete_waiting(entry["wait_id"])
                self.loan_db.adjust_stock(item_id, -1, 0)

        # ----- the database worked, now update memory -----
        self._untrack_loan(loan)
        loan["returned_date"] = today.isoformat()
        loan["return_condition"] = condition
        self._change_stock(item_id, available_delta, quantity_delta)

        promoted_loan = None
        if entry is not None:
            queue.dequeue()
            self.waiting_keys.delete(_key(item_id, entry["borrower_id"]))
            promoted_loan = self.loan_db.get_loan(new_loan_id)
            self._track_loan(promoted_loan)
            self._change_stock(item_id, -1, 0)

        self.undo_stack.push({
            "loan": loan,
            "item_id": item_id,
            "available_delta": available_delta,
            "quantity_delta": quantity_delta,
            "promoted_loan": promoted_loan,
            "entry": entry,
        })
        logger.info("RETURN user=%s loan_id=%s item_id=%s condition=%s promoted=%s",
                    user, loan_id, item_id, condition,
                    promoted_loan["borrower_id"] if promoted_loan else "none")
        return {"loan": loan, "promoted_loan": promoted_loan}

    def undo_last_return(self, user: str = "admin") -> Dict[str, Any]:
        """Reverse the most recent return (and its promotion, if there was one).
        Raises ValueError if there is nothing to undo or it is no longer safe. O(n + k)"""
        if self.undo_stack.is_empty():
            raise ValueError("There is no return to undo")

        record = self.undo_stack.peek()          # look first, remove only if it works
        loan = record["loan"]
        item_id = record["item_id"]
        promoted = record["promoted_loan"]
        entry = record["entry"]

        item = self.items.get_item(item_id)
        if item is None:
            raise ValueError("Cannot undo: the item no longer exists")

        # ----- safety checks: refuse instead of corrupting the data -----
        if promoted is not None and not self.loans_by_id.contains(promoted["loan_id"]):
            raise ValueError("Cannot undo: the next borrower already returned the item")
        if self.borrowed_keys.contains(_key(item_id, loan["borrower_id"])):
            raise ValueError("Cannot undo: this borrower has borrowed the item again")
        net_available = record["available_delta"] - (1 if promoted is not None else 0)
        if item["available"] - net_available < 0:
            raise ValueError("Cannot undo: the returned item has been borrowed again")

        with self.db.conn:                                    # ONE transaction
            if promoted is not None:
                self.loan_db.delete_loan(promoted["loan_id"])
                self.loan_db.adjust_stock(item_id, 1, 0)
                self.loan_db.add_waiting(entry, wait_id=entry["wait_id"])
            self.loan_db.reopen_loan(loan["loan_id"])
            self.loan_db.adjust_stock(item_id, -record["available_delta"],
                                      -record["quantity_delta"])

        # ----- the database worked, now update memory -----
        if promoted is not None:
            self._untrack_loan(promoted)
            self._change_stock(item_id, 1, 0)
            self._put_back_in_front(item_id, entry)

        loan["returned_date"] = None
        loan["return_condition"] = None
        self._track_loan(loan)
        self._change_stock(item_id, -record["available_delta"], -record["quantity_delta"])

        self.undo_stack.pop()
        logger.info("UNDO_RETURN user=%s loan_id=%s item_id=%s",
                    user, loan["loan_id"], item_id)
        return loan

    def can_undo(self) -> bool:
        """True if there is a return that can be undone. O(1)"""
        return not self.undo_stack.is_empty()

    # ================= overdue (F8) =================

    def get_overdue(self, today: Optional[date] = None) -> List[Dict[str, Any]]:
        """Overdue loans, MOST overdue first, each with a days_overdue number.
        Uses the Min-Heap: the earliest due date comes out first. O(n + m log m)"""
        today = today or date.today()
        today_text = today.isoformat()

        entries = []
        for loan in self.active_loans.traverse():
            if loan["due_date"] < today_text:
                entries.append((loan["due_date"], loan["loan_id"]))

        heap = MinHeap()
        heap.heapify(entries)                    # O(m)

        result: List[Dict[str, Any]] = []
        while not heap.is_empty():
            due_text, loan_id = heap.extract_min()          # O(log m)
            row = dict(self.loans_by_id.get(loan_id))
            row["days_overdue"] = (today - date.fromisoformat(due_text)).days
            result.append(row)
        return result

    # ================= reading =================

    def get_active_loans(self) -> List[Dict[str, Any]]:
        """All loans not yet returned, newest first. O(n)"""
        return self.active_loans.traverse()

    def get_active_loans_for_borrower(self, borrower_id: str) -> List[Dict[str, Any]]:
        """Active loans of one person. O(n)"""
        wanted = str(borrower_id).strip().upper()
        result = []
        for loan in self.active_loans.traverse():
            if loan["borrower_id"] == wanted:
                result.append(loan)
        return result

    def get_loan_history(self) -> List[Dict[str, Any]]:
        """Every loan ever made, from the database (for reports). O(n)"""
        return self.loan_db.get_loan_history()

    def waitlist_size(self, item_id: int) -> int:
        """How many people wait for this item. O(1)"""
        if self.waitlists.contains(item_id):
            return self.waitlists.get(item_id).size()
        return 0

    def next_in_line(self, item_id: int) -> Optional[Dict[str, Any]]:
        """Who is first in line for this item, or None. O(1)"""
        if self.waitlist_size(item_id) == 0:
            return None
        return self.waitlists.get(item_id).front()

    def can_delete_item(self, item_id: int) -> bool:
        """An item can be deleted only if nobody holds it or waits for it. O(n)"""
        if self.waitlist_size(item_id) > 0:
            return False
        for loan in self.active_loans.traverse():
            if loan["item_id"] == item_id:
                return False
        return True

    # ================= helpers =================

    def _load_from_database(self) -> None:
        """Fill the structures from SQLite when the app starts. O(n + w)"""
        for loan in self.loan_db.get_active_loans():
            self._track_loan(loan)
        for entry in self.loan_db.get_waiting():          # already in line order
            self._track_waiting(entry)

    def _track_loan(self, loan: Dict[str, Any]) -> None:
        """Put an active loan into the memory structures. O(1) average"""
        self.active_loans.insert(loan)
        self.loans_by_id.insert(loan["loan_id"], loan)
        self.borrowed_keys.insert(_key(loan["item_id"], loan["borrower_id"]),
                                  loan["loan_id"])

    def _untrack_loan(self, loan: Dict[str, Any]) -> None:
        """Take a loan out of the memory structures. O(n)"""
        self.active_loans.remove(loan)
        self.loans_by_id.delete(loan["loan_id"])
        self.borrowed_keys.delete(_key(loan["item_id"], loan["borrower_id"]))

    def _track_waiting(self, entry: Dict[str, Any]) -> None:
        """Add someone to the back of an item's queue. O(1)"""
        self._queue_for(entry["item_id"]).enqueue(entry)
        self.waiting_keys.insert(_key(entry["item_id"], entry["borrower_id"]), True)

    def _queue_for(self, item_id: int) -> Queue:
        """The waitlist queue of an item (created when first needed). O(1) average"""
        if not self.waitlists.contains(item_id):
            self.waitlists.insert(item_id, Queue())
        return self.waitlists.get(item_id)

    def _put_back_in_front(self, item_id: int, entry: Dict[str, Any]) -> None:
        """Put a person back at the FRONT of the line (used by undo).
        A queue only adds at the back, so we build a new queue. O(k)"""
        old_queue = self._queue_for(item_id)
        new_queue = Queue()
        new_queue.enqueue(entry)
        while not old_queue.is_empty():
            new_queue.enqueue(old_queue.dequeue())
        self.waitlists.insert(item_id, new_queue)
        self.waiting_keys.insert(_key(item_id, entry["borrower_id"]), True)

    def _change_stock(self, item_id: int, available_delta: int, quantity_delta: int) -> None:
        """Update the item that the lists on screen use. O(1)"""
        item = self.items.get_item(item_id)
        if item is not None:
            item["available"] += available_delta
            item["quantity"] += quantity_delta

    def _promotion_due_date(self, entry: Dict[str, Any], today: date) -> str:
        """The requested due date, or 7 days from today if it already passed. O(1)"""
        if entry["due_date"] >= today.isoformat():
            return entry["due_date"]
        return (today + timedelta(days=DEFAULT_LOAN_DAYS)).isoformat()