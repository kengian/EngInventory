# Who is logged in right now (feature F11).
# The screens ask this module what the user is allowed to do.
#
# Complexity: everything here is O(1), except only_mine which is O(n).

from typing import Any, Dict, List, Optional

_current_user: Optional[Dict[str, Any]] = None


def set_current_user(user: Optional[Dict[str, Any]]) -> None:
    """Remember the logged-in user (None means nobody). O(1)"""
    global _current_user
    _current_user = user


def get_current_user() -> Optional[Dict[str, Any]]:
    """The logged-in user, or None. O(1)"""
    return _current_user


def current_username() -> str:
    """The username for the audit log. O(1)"""
    if _current_user is None:
        return "system"
    return _current_user["username"]


def is_admin() -> bool:
    """True if the logged-in user is an Admin. O(1)"""
    return _current_user is not None and _current_user["role"] == "Admin"


def only_mine(loans: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Admin sees every loan. Student/Faculty see only their own. O(n)"""
    if _current_user is None:
        return []
    if _current_user["role"] == "Admin":
        return loans
    mine = []
    for loan in loans:
        if loan["borrower_id"] == _current_user["id_number"]:
            mine.append(loan)
    return mine