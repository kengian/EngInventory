# Benchmark (PDF 4.2 and video guideline 5)
# Shows how fast search is with thousands of items, and compares the slow way
# (linear scan, O(n)) with our own data structures.
#
#   python -m tests.benchmark_search               8,000 items in a temporary database
#   python -m tests.benchmark_search 5000          a different number of items
#   python -m tests.benchmark_search --fill 8000   add demo items to the REAL app database
#   python -m tests.benchmark_search --clear       remove those demo items again
#   (close the app before using --fill or --clear)

import random
import sqlite3
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import List, Tuple

from src.db.db_manager import DatabaseManager
from src.dsa.binary_search import binary_search
from src.dsa.merge_sort import merge_sort
from src.services.app_paths import get_db_path
from src.services.image_service import ImageService
from src.services.item_service import ItemService

BASE_NAMES = [
    "Digital Multimeter", "Oscilloscope", "Vernier Caliper", "Soldering Station",
    "Breadboard Kit", "Arduino Board", "Function Generator", "Power Supply",
    "Logic Analyzer", "Heat Gun", "Wire Stripper", "Torque Wrench",
    "Safety Goggles", "Calculator", "Cable Tester", "Spectrum Analyzer",
    "Micrometer", "Drill Press", "Hand Saw", "Laser Level",
]
CATEGORIES = ["Electronics", "Measuring", "Hand Tools", "Safety", "Power Tools"]
DEMO_PREFIX = "DEMO-"
QUERY_COUNT = 200           # how many searches we time
LOOKUP_COUNT = 2000         # how many exact lookups we time
TARGET_SEARCH_MS = 100      # PDF 4.2
TARGET_START_MS = 5000      # PDF 4.2


def make_rows(count: int, serial_prefix: str) -> List[Tuple]:
    """Make `count` fake items (same every time, because of the fixed seed)."""
    rng = random.Random(42)
    rows = []
    for i in range(count):
        base = BASE_NAMES[i % len(BASE_NAMES)]
        quantity = rng.randint(1, 10)
        rows.append((
            base + " " + str(i // len(BASE_NAMES) + 1),
            rng.choice(CATEGORIES), "Acme", "M" + str(i % 50),
            serial_prefix + format(i, "05d"), quantity, quantity, "Good",
            "Shelf " + str(i % 30), "2025-09-01"))
    return rows


def insert_rows(db: DatabaseManager, rows: List[Tuple]) -> None:
    """Save many items in ONE transaction (fast)."""
    with db.conn:
        db.conn.executemany(
            "INSERT INTO items (name, category, manufacturer, model, serial_no, "
            "quantity, available, item_condition, storage_location, date_acquired) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)


def milliseconds(function) -> float:
    """How long does function() take, in milliseconds?"""
    start = time.perf_counter()
    function()
    return (time.perf_counter() - start) * 1000


def run_benchmark(count: int) -> None:
    """Build a big temporary database, then measure everything."""
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        db = DatabaseManager(folder / "bench.db")
        db.initialize()
        insert_rows(db, make_rows(count, "BM-"))
        images = ImageService(data_dir=folder / "appdata")

        # ----- 1. start-up: load everything into Hash Table, AVL Tree and Trie -----
        holder = []
        load_ms = milliseconds(lambda: holder.append(ItemService(db, images)))
        service = holder[0]
        all_items = service.list_items_by_name()

        # ----- 2. prefix search: linear scan versus AVL range query -----
        prefixes = []
        for i in range(QUERY_COUNT):
            prefixes.append(BASE_NAMES[i % len(BASE_NAMES)][:3].lower())

        linear_seconds = 0.0
        avl_seconds = 0.0
        same_results = True
        for prefix in prefixes:
            start = time.perf_counter()
            slow = []
            for item in all_items:                         # the slow way: look at EVERY item
                if item["name"].lower().startswith(prefix):
                    slow.append(item)
            linear_seconds += time.perf_counter() - start

            start = time.perf_counter()
            fast = service.find(prefix)                    # our AVL Tree range query
            avl_seconds += time.perf_counter() - start

            if len(slow) != len(fast):
                same_results = False

        linear_ms = linear_seconds * 1000 / QUERY_COUNT
        avl_ms = avl_seconds * 1000 / QUERY_COUNT

        # ----- 3. exact serial number: linear versus binary versus hash -----
        serials = [item["serial_no"] for item in all_items]
        rng = random.Random(7)
        targets = [rng.choice(serials) for _ in range(LOOKUP_COUNT)]

        sorted_holder = []
        sort_ms = milliseconds(lambda: sorted_holder.append(merge_sort(serials)))
        sorted_serials = sorted_holder[0]

        start = time.perf_counter()
        for target in targets:
            for item in all_items:
                if item["serial_no"] == target:
                    break
        linear_us = (time.perf_counter() - start) * 1e6 / LOOKUP_COUNT

        start = time.perf_counter()
        for target in targets:
            binary_search(sorted_serials, target)
        binary_us = (time.perf_counter() - start) * 1e6 / LOOKUP_COUNT

        start = time.perf_counter()
        for target in targets:
                        service.by_serial.get(target)
        hash_us = (time.perf_counter() - start) * 1e6 / LOOKUP_COUNT

        # ----- 4. autocomplete with the Trie -----
        start = time.perf_counter()
        for prefix in prefixes:
            service.suggest_names(prefix)
        trie_ms = (time.perf_counter() - start) * 1000 / QUERY_COUNT

        db.close()

    def verdict(ok: bool) -> str:
        return "PASS" if ok else "FAIL"

    lines = [
        "EngInventory benchmark   " + datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Items in the dataset: " + format(count, ","),
        "-" * 66,
        "START-UP (load every item into Hash Table + AVL Tree + Trie):",
        "   " + format(load_ms, ".1f") + " ms    target < " + str(TARGET_START_MS)
        + " ms    " + verdict(load_ms < TARGET_START_MS),
        "",
        "PREFIX SEARCH (average of " + str(QUERY_COUNT) + " searches):",
        "   linear scan, O(n):              " + format(linear_ms, ".3f") + " ms",
        "   AVL range query, O(log n + m):  " + format(avl_ms, ".3f") + " ms    ("
        + format(linear_ms / avl_ms if avl_ms > 0 else 0, ".0f") + "x faster)    target < "
        + str(TARGET_SEARCH_MS) + " ms    " + verdict(avl_ms < TARGET_SEARCH_MS),
        "   both methods found the same items: " + ("yes" if same_results else "NO - CHECK THE CODE"),
        "",
        "EXACT SERIAL NUMBER LOOKUP (average of " + str(LOOKUP_COUNT) + " lookups):",
        "   linear search, O(n):            " + format(linear_us, ".2f") + " us",
        "   binary search, O(log n):        " + format(binary_us, ".2f") + " us"
        + "    (after a one-time Merge Sort of " + format(sort_ms, ".1f") + " ms)",
        "   hash table lookup, O(1):        " + format(hash_us, ".2f") + " us",
        "",
        "AUTOCOMPLETE (Trie, average of " + str(QUERY_COUNT) + " searches):",
        "   " + format(trie_ms, ".3f") + " ms",
    ]
    text = "\n".join(lines)
    print(text)

    docs_folder = Path(__file__).resolve().parent.parent / "docs"
    docs_folder.mkdir(exist_ok=True)
    result_file = docs_folder / "benchmark_results.txt"
    result_file.write_text(text + "\n", encoding="utf-8")
    print("\nSaved to " + str(result_file))


def fill_real_database(count: int) -> None:
    """Add demo items to the REAL app database (for the video). App must be closed."""
    db = DatabaseManager(get_db_path())
    try:
        db.initialize()
        insert_rows(db, make_rows(count, DEMO_PREFIX))
        print("Added " + format(count, ",") + " demo items. Start the app and look at the "
              "status bar while you type in the search box.")
    except sqlite3.IntegrityError:
        print("Demo items are already there. Run --clear first.")
    except sqlite3.OperationalError as error:
        print("The database is busy. Close the app first. (" + str(error) + ")")
    finally:
        db.close()


def clear_demo_items() -> None:
    """Remove the demo items again. App must be closed."""
    db = DatabaseManager(get_db_path())
    try:
        with db.conn:
            cursor = db.conn.execute(
                "DELETE FROM items WHERE serial_no LIKE ?", (DEMO_PREFIX + "%",))
        print("Removed " + format(cursor.rowcount, ",") + " demo items.")
    except sqlite3.OperationalError as error:
        print("The database is busy. Close the app first. (" + str(error) + ")")
    finally:
        db.close()


def main(arguments: List[str]) -> None:
    """Read the command line and do the right thing."""
    if len(arguments) >= 1 and arguments[0] == "--fill":
        fill_real_database(int(arguments[1]) if len(arguments) > 1 else 8000)
    elif len(arguments) >= 1 and arguments[0] == "--clear":
        clear_demo_items()
    else:
        run_benchmark(int(arguments[0]) if len(arguments) >= 1 else 8000)


if __name__ == "__main__":
    main(sys.argv[1:])