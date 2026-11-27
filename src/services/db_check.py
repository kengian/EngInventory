# Check that an existing database file belongs to this version of EngInventory.
# Used at start-up so the user sees a clear message instead of a crash.
#
# Complexity: O(1)

import sqlite3
from pathlib import Path
from typing import Optional

REQUIRED_ITEM_COLUMNS = ["item_id", "name", "serial_no", "quantity", "available"]


def database_problem(db_path: Path) -> Optional[str]:
    """Return None if the database file is fine (or does not exist yet).
    Otherwise return a short text that says what is wrong. O(1)"""
    db_path = Path(db_path)
    if not db_path.exists():
        return None                                   # first run: nothing to check

    try:
        connection = sqlite3.connect(str(db_path))
        try:
            columns = [row[1] for row in connection.execute("PRAGMA table_info(items)")]
        finally:
            connection.close()
    except sqlite3.DatabaseError:
        return "The file inventory.db is not a valid database."

    if columns == []:
        return None                                   # no items table yet: it will be created

    for needed in REQUIRED_ITEM_COLUMNS:
        if needed not in columns:
            return "inventory.db was made by a different version of the program."
    return None