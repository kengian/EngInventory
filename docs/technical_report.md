# EngInventory: Technical Report

School of Engineering Equipment & Tools Dispensing Inventory System
[Course name, section] | Group [NN] | [11/28/26]
Members: [Ken Gian S. Motol], [Lukas Martee Mercado], [John Kevin Advincula]

## 1. Introduction

The School of Engineering needs a simple way to lend laboratory equipment. We built
EngInventory, a standalone Windows desktop application that runs completely offline.
The project has two goals: a working application (all features F1 to F13 of the project
brief) and a demonstration of data structures and algorithms. The nine required
structures and algorithms (hash table, AVL tree, trie, queue, stack, min-heap, linked
list, merge sort, binary search) are written from scratch, each in its own file under
`src/dsa/`, with a complexity table in its header and unit tests.

Technology: Python 3.11, PySide6 (Qt) for the screens, SQLite for storage, Pillow for
images, ReportLab for PDF reports, PyInstaller and Inno Setup for the Windows installer.

## 2. Features

| # | Feature | Where it is implemented |
|---|---|---|
| F1 | Add item with specifications | `item_service.py`, `add_item_dialog.py` |
| F2 | Actual photo (JPG/PNG, up to 2 MB, thumbnail) | `image_service.py` |
| F3 | Live search, exact ID, category filter | `item_service.find`, Trie, AVL range query |
| F4 | Sorted browsing with thumbnails | AVL in-order, Merge Sort by category |
| F5 | Borrow | `loan_service.borrow` |
| F6 | Waitlist, first come first served | Queue per item |
| F7 | Return (Good, Damaged, Lost) and promotion | `loan_service.return_item` |
| F8 | Overdue alerts, most overdue first | Min-Heap |
| F9 | Undo last return | Stack |
| F10 | Reports to CSV or PDF | `report_service.py`, Merge Sort |
| F11 | Roles and hashed passwords | `auth_service.py`, `session.py` |
| F12 | Backup and restore | `backup_service.py` |
| F13 | Windows installer | `build/EngInventory.spec`, `build/installer.iss` |

## 3. Architecture

[INSERT THE ARCHITECTURE DIAGRAM SCREENSHOT HERE]

The program has four layers.

- **Screens** (`src/ui/`) show windows and collect input. They contain no business rules.
  They call a service and show its error message when it raises `ValueError`.
- **Services** (`src/services/`) hold the rules: validation, duplicate checks, who may do
  what, and the order of operations. `ItemService` and `LoanService` own the data
  structures.
- **Data structures** (`src/dsa/`) are the nine modules, kept in memory for fast queries.
- **Persistence**: SQLite (`inventory.db`) stores all records; photos are files in an
  `images` folder, and only the file name is stored in the database.

**Write-through.** Every change goes to SQLite first, inside one transaction, and only if
that succeeds the in-memory structures are updated. If the database step fails, memory is
not touched, so the two never disagree. At start-up the services load all records from
SQLite into the structures (a single O(n log n) pass).

## 4. Data structures and algorithms: mapping

[INSERT THE MAPPING TABLE FROM docs/complexity_tables.md, SECTION 2]

The choice for each structure, its alternatives, and its operation-by-operation Big-O are
given in Appendix A (`complexity_tables.md`). In short: exact lookups use the hash table
(O(1)); sorted listings and prefix ranges use the AVL tree (O(log n)); autocomplete uses
the trie (O(L)); the waitlist is a queue (fair, O(1)); undo is a stack; the overdue list
is a min-heap; active loans are a linked list; reports are ordered by a stable merge
sort (O(n log n)); binary search finds a position in a sorted array in O(log n).

## 5. Complexity analysis and measured performance

[INSERT SECTION 12 FROM docs/complexity_tables.md: THE TWO MEASUREMENT TABLES]

Targets from the brief: every user-facing operation is O(1) or O(log n), search responds
in under 100 ms with at least 5,000 items, and the app is interactive within 5 seconds.
Measured on 5,000 items, a prefix search took 0.127 ms and start-up took 128.4 ms. On
50,000 items they took 2.513 ms and 1873.6 ms. The growth test confirms the expected
behaviour: linear search became 34 times slower for ten times more data, binary search
1.5 times slower, and the hash lookup stayed almost constant.

## 6. Trade-offs

- **Hash table versus AVL tree.** The hash table is the fastest for exact lookups but has
  no order, so it cannot give a sorted list or a prefix range. We keep both: the hash
  table for ID and serial lookups, the AVL tree for sorted listings and prefix search.
  The price is memory and a second update on every change.
- **AVL balance.** The AVL tree stays O(log n) only while balanced. Each insert and
  delete updates heights and sometimes rotates. Our test inserts 1,000 sorted keys and
  the height stays within 14, where a plain tree would be 1,000 deep.
- **Queue is fair but not searchable.** To refuse "this person is already waiting" in
  O(1) we keep a separate hash table of waiting people. Undo of a promotion must put a
  person back at the front, which a queue cannot do, so the queue is rebuilt in O(k).
- **Stack and undo.** The undo history lives in memory only, so it is empty after a
  restart. Undo is refused when the returned unit has been borrowed again.
- **Min-heap versus sorting.** Building the heap of overdue loans costs O(n) and reading
  all of them costs O(m log m), the same as sorting, but the most urgent one is always
  available in O(1).
- **Linked list.** Inserting a loan is O(1), but removing one on return is O(n). A hash
  table of loans by ID gives O(1) lookup next to it.
- **Merge sort.** It needs O(n) extra memory but is stable and always O(n log n), so
  equal rows keep their order (for example the borrowing order inside one category).
- **Trie.** It uses more memory than a list of names, but a search depends on the word
  length and not on the number of items.
- **Memory versus database.** SQLite gives durability; the structures give speed. The
  cost is that all records are held in memory, which is fine for thousands of items.
- **Python-level cost.** At 5,000 items binary search was slightly faster than the
  service-level hash lookup because our hash function is written in Python. Big-O
  describes growth; at 50,000 items the hash table is the fastest.

## 7. Persistence and data safety

- Every change is committed to SQLite immediately, and multi-step changes (return plus
  promotion, undo) run in one transaction, so a forced close leaves either the old state
  or the new state. [TEST RESULT: add an item, end the program in Task Manager, start it
  again, and check that the item is there. Write the result here.]
- Photos are copied to `%LOCALAPPDATA%\EngInventory\images`, renamed
  `{ItemID}_{random8}.{ext}`, and only the file name is stored in the database. The old
  file is deleted when an item is deleted or its photo is replaced.
- The program never writes to Program Files at run time. Data, photos, backups and the
  log all live in `%LOCALAPPDATA%\EngInventory`.
- First run: the program creates the folders, the database and 8 sample items.
- Backup and restore are described in section 9.
- The log file records every add, borrow, return, undo and delete with the time and
  the username.

## 8. Security

- Passwords are never stored. We store a PBKDF2-HMAC-SHA256 hash with a random 16-byte
  salt and 200,000 rounds, and compare with a constant-time function.
- Every login failure shows the same message, so usernames cannot be guessed.
- All SQL uses parameters, which prevents SQL injection.
- CSV exports prefix cells that start with `=`, `+`, `-` or `@` so spreadsheet programs
  do not run them as formulas. PDF text is escaped.
- A restore only accepts a zip that contains `inventory.db` and files in `images/` or
  `thumbnails/` (no path tricks), runs SQLite's integrity check, and saves a safety copy
  of the current data first.
- Photos must be real images (verified with Pillow), JPG or PNG, up to 2 MB.

## 9. Testing results

All tests are standard `unittest` tests; run them with
`python -m unittest discover -s tests -t .`. Result: **223 tests, all passing**.

| Area | Test file | Tests |
|---|---|---|
| Stack | `test_stack.py` | 6 |
| Queue | `test_queue.py` | 8 |
| Linked List | `test_linked_list.py` | 10 |
| Hash Table | `test_hash_table.py` | 9 |
| Min-Heap | `test_min_heap.py` | 9 |
| Binary Search | `test_binary_search.py` | 12 |
| Merge Sort | `test_merge_sort.py` | 11 |
| Trie | `test_trie.py` | 12 |
| AVL Tree | `test_avl_tree.py` | 18 |
| Database manager | `test_db_manager.py` | 13 |
| Image service | `test_image_service.py` | 13 |
| Item service | `test_item_service.py` | 23 |
| Search | `test_item_search.py` | 8 |
| Loans, waitlist, undo | `test_loan_service.py` | 25 |
| Login and passwords | `test_auth_service.py` | 15 |
| Reports | `test_report_service.py` | 13 |
| Backup and restore | `test_backup_service.py` | 11 |
| Sample data | `test_seed_data.py` | 3 |
| Database check | `test_db_check.py` | 4 |
| **Total** | | **223** |

The data structure tests cover normal, boundary and error cases (empty structures,
duplicates, missing keys, the four AVL rotations, stability of the sort). [INSERT A
SCREENSHOT OF THE `Ran 223 tests ... OK` RESULT.]

Manual tests of the installed program were done on a clean Windows machine (see
section 10).

## 10. Windows deployment

- PyInstaller builds the program in **folder mode** (not one file) from
  `build/EngInventory.spec`: it starts faster and triggers fewer antivirus warnings.
  The spec also bundles `schema.sql`, because the program reads it at first start.
- Inno Setup (`build/installer.iss`) packs the folder into
  `EngInventory_Setup_1.0.0.exe`. It installs to `C:\Program Files\EngInventory`, creates
  a Start Menu shortcut, offers a desktop icon, and has a "Launch" checkbox.
- The program works offline; no network access is used at any point.
- Only one copy can run (a lock file in the data folder).
- **Clean-machine verification:** the installer was tested in [Windows Sandbox / virtual
  machine] by [NAME] on [DATE]. Python was not installed (`python --version` was not
  recognised). [INSERT SCREENSHOTS: the failed python command, the installer, the
  program in Program Files, the Start Menu shortcut, the login window, the main window
  with sample items, the data folder in AppData, the program working with the network
  off.]
- **SmartScreen:** when the installer is first run, Windows may show "Windows protected
  your PC" because the installer is not digitally signed. The user clicks "More info",
  then "Run anyway". A production release would need a code-signing certificate.
- During development we found that an old database from another version in the same
  data folder made the program crash. The program now checks the database at start-up and
  shows a clear message instead.

## 11. Limitations and future work

- Roles are enforced in the screens (buttons are hidden and lists are filtered). The
  services trust their caller, so a future version should check the user's role inside
  the services too.
- There is no change-password screen, and the default administrator password is known.
- If every unit of an item is marked Lost, people waiting for it stay on the waitlist.
- The undo history is lost when the program is closed.
- Deleting an item deletes its loan history.
- Waitlist promotion is shown on screen; there is no email or push notification.
- Future work: optional extensions from the brief (barcode input, a statistics
  dashboard, dark mode), and a date filter for the borrowing history report that would
  use binary search on the sorted rows.

## 12. Team contributions

[INSERT THE CONTRIBUTION MATRIX: who built which DSA module, which UI module, and which
video segment. It must match the Git commit history.]

## 13. References

PySide6 documentation (Qt for Python); Python documentation (`sqlite3`, `hashlib`,
`unittest`, `zipfile`); Pillow documentation; ReportLab user guide; PyInstaller manual;
Inno Setup documentation. All data structures and algorithms in `src/dsa/` are our own
code. [LIST ANY TUTORIAL OR IMAGE YOU USED.]

## Appendix A: Complexity tables

# EngInventory: Data Structures and Algorithms

Mapping table and complexity tables for all nine required modules (D1 to D9).
All nine are written from scratch in `src/dsa/` (no `dict`, `heapq`, `deque` or `bisect`
in the core logic). **n** = number of items or loans, **m** = number of results,
**L** = length of a word or key.

## 1. How we chose: match the structure to the operation

| What the app needs to do often | Structure | Why |
|---|---|---|
| Find an item or loan by its ID or serial number | Hash Table | Exact lookup in O(1) on average |
| Show items sorted A to Z, and find all names that start with some letters | AVL Tree | Keeps order, stays O(log n) |
| Suggest names while the user types | Trie | Time depends on the word length, not on the number of items |
| Serve the waitlist fairly, first come first served | Queue | FIFO, O(1) at both ends |
| Undo the last return | Stack | LIFO, the latest action comes out first |
| Show the most overdue loans first | Min-Heap | The earliest due date is always on top |
| Keep the record of active loans | Linked List | O(1) insert, no resizing |
| Order report rows by any column, keeping ties in order | Merge Sort | Stable, always O(n log n) |
| Find a position inside an already sorted array | Binary Search | O(log n) |

## 2. Mapping table

| # | Structure | File | Serves in the app | Main Big-O | Tests |
|---|---|---|---|---|---|
| D1 | Hash Table (chaining) | `hash_table.py` | Item lookup by ID and serial number, loan lookup, duplicate checks | O(1) average | 9 |
| D2 | AVL Tree | `avl_tree.py` | Sorted browse list, name-prefix range search | O(log n) | 18 |
| D3 | Trie | `trie.py` | Search-box autocomplete | O(L) | 12 |
| D4 | Queue (linked nodes) | `my_queue.py` | FIFO waitlist, one per item | O(1) | 8 |
| D5 | Stack | `stack.py` | Undo of the last returns | O(1) | 6 |
| D6 | Min-Heap | `min_heap.py` | Overdue list, most overdue first | O(log n) | 9 |
| D7 | Linked List | `linked_list.py` | Store of active loans | O(1) insert | 10 |
| D8 | Merge Sort (stable, with key) | `merge_sort.py` | Report exports, category listing | O(n log n) | 11 |
| D9 | Binary Search | `binary_search.py` | [PENDING]: Sorted-array lookup, demonstrated in the benchmark

## 3. D1: Hash Table

**What it serves:** looking up an item by Item ID or serial number, a loan by loan ID,
and checking duplicates ("this borrower already has this item") without scanning a list.

**How it works:** an array of buckets. A key is turned into a bucket number by our own hash
function (a polynomial hash of the key's text). Keys that land in the same bucket are kept
in that bucket's small list (separate chaining). When the table is more than 75 percent
full it doubles its buckets and re-places every key.

**Why chosen over alternatives**

| Alternative | Exact lookup | Why not |
|---|---|---|
| Unsorted list | O(n) | Too slow at 5,000 or more items |
| Sorted array and binary search | O(log n) | Insert is O(n) |
| AVL Tree | O(log n) | Slower than O(1); order is not needed for exact lookups |

**Complexity**

| Operation | Average | Worst case | Notes |
|---|---|---|---|
| insert | O(1) amortized | O(n) | Resize costs O(n) but happens rarely |
| get | O(1) | O(n) | Worst case only if all keys share one bucket |
| delete | O(1) | O(n) | |
| contains | O(1) | O(n) | |
| size | O(1) | O(1) | |

Space: O(n). Hashing a key costs O(L) for key length L, which is a small constant for
our short keys.

**Trade-offs:** very fast, but it keeps no order, so we pair it with the AVL Tree for sorted
listings. The speed depends on a good hash function and on the resizing rule.

## 4. D2: AVL Tree

**What it serves:** the browse list sorted A to Z, and the live name-prefix search. The key
is (name in lowercase, item ID), so all names starting with some letters form one range.

**How it works:** a binary search tree where every node's left and right heights differ by
at most 1. After each insert or delete we fix any node that breaks the rule with a left or
right rotation (four cases: left-left, right-right, left-right, right-left).

**Why chosen over alternatives**

| Alternative | Search | Why not |
|---|---|---|
| Plain binary search tree | O(n) worst | Sorted input makes it a straight line (we test 1,000 sorted inserts) |
| Sorted array | O(log n) | Insert and delete are O(n) |
| Hash Table | O(1) exact | No order and no range queries |
| Red-black tree | O(log n) | More complex; AVL is more strictly balanced, so lookups are slightly faster |

**Complexity**

| Operation | Time | Notes |
|---|---|---|
| insert | O(log n) | Includes the rotations |
| delete | O(log n) | Two-children case uses the next bigger key |
| get / contains | O(log n) | |
| in_order_traversal | O(n) | Gives all items sorted |
| range_query | O(log n + m) | Skips subtrees outside the range |
| rotation (left or right) | O(1) | |
| height | O(1) | Stored in each node |
| is_balanced | O(n) | Used in tests only |

Space: O(n) for the nodes, O(log n) recursion depth. Height is at most about 1.44 log2(n).

**Trade-offs:** stays O(log n) only while balanced, so every change pays for height updates
and sometimes rotations. Each node stores an extra height value.

## 5. D3: Trie

**What it serves:** autocomplete suggestions in the search box.

**How it works:** a tree where each step down is one letter, so names with the same start
share the same path. The children of a node are kept in a small list (no dictionary). To
autocomplete, we walk down the typed letters and collect every word below that point, then
sort the words A to Z with our own Merge Sort.

**Why chosen over alternatives**

| Alternative | Cost | Why not |
|---|---|---|
| Check every name | O(n × L) | Grows with the number of items |
| Hash Table | O(1) exact | Cannot answer "starts with" |
| AVL range query | O(log n + m) | Works (the list uses it), but the Trie gives distinct names directly and its path walk does not depend on n |

**Complexity** (σ = children per node, at most the alphabet size, so a small constant;
S = number of nodes below the prefix)

| Operation | Time | Notes |
|---|---|---|
| insert | O(L × σ), about O(L) | Scans a node's child list at each letter |
| contains | O(L × σ), about O(L) | |
| search_prefix | O(L + S + m log m) | Walk the prefix, collect the subtree, sort the m words |
| remove | O(L × σ), about O(L) | Also deletes nodes no other word uses |

Space: O(total number of letters stored).

**Trade-offs:** uses more memory than a plain list of names, and scanning a child list is
slower than a dictionary lookup, but the time never depends on how many items exist.

## 6. D4: Queue

**What it serves:** the waitlist. When an item has none available, borrowers line up; on a
return, the first in line is promoted.

**How it works:** a singly linked list of nodes with pointers to the front (head) and back
(tail).

**Why chosen over alternatives**

| Alternative | Remove from front | Why not |
|---|---|---|
| Python list with pop(0) | O(n) | Shifts every element |
| Stack | O(1) | LIFO is unfair for a waitlist |

**Complexity**

| Operation | Time |
|---|---|
| enqueue | O(1) |
| dequeue | O(1) |
| front | O(1) |
| is_empty / size | O(1) |

Space: O(n).

**Trade-offs:** fair and fast, but not searchable. To reject "already waiting" requests we
keep a separate Hash Table of waiting people. Putting a person back at the front (undo)
means rebuilding the queue in O(k).

## 7. D5: Stack

**What it serves:** "Undo last return". Each return is pushed; undo pops the latest one.

**How it works:** a list where we only add and remove at the top.

**Why chosen over alternatives:** a Queue would undo the oldest return first, which is wrong.
Undo is exactly "last in, first out".

**Complexity**

| Operation | Time |
|---|---|
| push | O(1) amortized |
| pop | O(1) |
| peek | O(1) |
| is_empty / size | O(1) |

Space: O(n).

**Trade-offs:** only the top is reachable, and in our app the undo history lives in memory
only, so it is empty after a restart.

## 8. D6: Min-Heap

**What it serves:** the overdue list, earliest due date first (most overdue first).

**How it works:** a binary tree stored in a list. Parent of position i is (i-1)//2; children
are 2i+1 and 2i+2. Insert adds at the end and swaps up; extract_min moves the last value
to the top and swaps down.

**Why chosen over alternatives**

| Alternative | Cost | Why not |
|---|---|---|
| Sorted list | O(n) insert | Slow when loans change often |
| Sort everything each time | O(n log n) | Wasteful when only the most urgent is needed |
| AVL Tree | O(log n) | Heavier than needed; we only need the minimum |

**Complexity**

| Operation | Time |
|---|---|
| insert | O(log n) |
| extract_min | O(log n) |
| peek_min | O(1) |
| heapify (build from a list) | O(n) |

Space: O(n).

**In the app:** `get_overdue` scans the n active loans (O(n)), builds a heap of the m overdue
ones with heapify (O(m)), then extracts them one by one (O(m log m)). Total: O(n + m log m).

**Trade-offs:** the heap does not keep everything sorted, only the minimum on top. When we
need the whole list, the cost equals a sort.

## 9. D7: Linked List

**What it serves:** the record store of active loans.

**How it works:** a chain of nodes; each node holds a loan and points to the next. New loans
are inserted at the head.

**Why chosen over alternatives:** an array needs resizing and O(n) to insert at the front.
A linked list inserts in O(1) with no resizing.

**Complexity**

| Operation | Time |
|---|---|
| insert (at head) | O(1) |
| remove | O(n) |
| contains | O(n) |
| traverse | O(n) |
| is_empty / size | O(1) |

Space: O(n).

**Trade-offs:** no direct access, so removing a returned loan walks the chain (O(n)). We
reduce the cost of lookups by keeping a Hash Table of loans by ID next to the list.

## 10. D8: Merge Sort

**What it serves:** sorting the rows of every report by the column the admin chooses, the
category listing, the autocomplete suggestions, and the sorted serial list in the benchmark.

**How it works:** split the list in half again and again, then merge two sorted halves by
always taking the smaller front element. On a tie it takes from the left half, which keeps
equal items in their original order (stable). A `key` function chooses what to compare.

**Why chosen over alternatives**

| Alternative | Time | Why not |
|---|---|---|
| Quicksort | O(n²) worst | Not stable and has a bad worst case |
| Insertion or bubble sort | O(n²) | Too slow for thousands of rows |
| Python `sorted` | O(n log n) | Not allowed (must be our own code) |

**Complexity**

| Case | Time |
|---|---|
| Best, average and worst | O(n log n) |
| Extra space | O(n) |

**Trade-offs:** needs extra memory (it returns a new list), but it is stable and its speed
never depends on the input order.

## 11. D9: Binary Search

**What it serves:** [PENDING: finding positions inside a sorted section, see note 1 in the chat].
Also used in the benchmark to compare against linear and hash lookups.

**How it works:** keep a low and a high end of the part still possible. Look at the middle:
if it is the target we are done; if the target is bigger, drop the left half; otherwise drop
the right half. Works with an optional `key` function.

**Why chosen over alternatives**

| Alternative | Time | Why not |
|---|---|---|
| Linear search | O(n) | Too slow |
| Hash Table | O(1) | Exact match only, no ranges or positions |

**Complexity**

| Operation | Time | Space |
|---|---|---|
| binary_search | O(log n) | O(1) (iterative) |

**Trade-offs:** the array must already be sorted. Sorting costs O(n log n) once, so it pays
off only when many searches follow.

## 12. Measured performance

Measured with `python -m tests.benchmark_search` on [NUMBER] items (full output in
`docs/benchmark_results.txt`). Computer: [YOUR PC MODEL, CPU, RAM].

| Test | Result | Target |
|---|---|---|
| Start-up (load everything into the structures) | 92.4 ms | under 5,000 ms |
| Prefix search, linear scan O(n) | 0.708 ms | |
| Prefix search, AVL range query | 0.129 ms (6 times faster) | under 100 ms |
| Serial lookup, linear search | 135.20 us | |
| Serial lookup, binary search | 1.53 us | |
| Serial lookup, hash table | 4.11 us | |
| Autocomplete (Trie) | 0.464 ms | |

### 12.2 Growth test: 5,000 versus 50,000 items

| Test | 5,000 items | 50,000 items | Grew by |
|---|---|---|---|
| Start-up | 92.4 ms | 1873.6 ms | 20 times |
| Prefix search, linear scan | 0.708 ms | 18.648 ms | 26 times |
| Prefix search, AVL range query | 0.129 ms | 2.513 ms | 19 times |
| Serial lookup, linear search | 135.20 us | 5871.78 us | 43 times |
| Serial lookup, binary search | 1.53 us | 2.19 us | 1.4 times |
| Serial lookup, hash table | [x] us | 1.35 us | [x] times |
| Autocomplete (Trie) | 0.464 ms | 5.287 ms | 11 times |

When the data grew ten times, linear search became 43 times slower, while binary
search became only 1.4 times slower and the hash table lookup stayed almost constant.
This matches O(n), O(log n) and O(1). The linear search grew by more than 10 times
because the larger data no longer fits in the processor cache; Big-O describes the
trend, not the exact factor on one machine.

The prefix search improved by about 7 times at both sizes. A 3-letter prefix matches
a fixed share of all items, so the number of results m grows with n, and the cost
O(log n + m) of## 12. Measured performance

Measured with `python -m tests.benchmark_search` on 5,000 items and on 50,000 items
(full output in `docs/benchmark_results_5000.txt` and `docs/benchmark_results_50000.txt`).
Computer: [YOUR PC MODEL, CPU, RAM, Windows 11 Home].

### 12.1 Results at 5,000 items (the size required by the project)

| Test | Result | Target |
|---|---|---|
| Start-up (load everything into the structures) | 128.4 ms | under 5,000 ms |
| Prefix search, linear scan O(n) | 0.670 ms | |
| Prefix search, AVL range query | 0.127 ms (5 times faster) | under 100 ms |
| Serial lookup, linear search O(n) | 174.85 us | |
| Serial lookup, binary search O(log n) | 1.45 us | |
| Serial lookup, hash table O(1) | 1.08 us | |
| Autocomplete (Trie) | 0.436 ms | |

### 12.2 Growth test: 5,000 versus 50,000 items

| Test | 5,000 items | 50,000 items | Grew by |
|---|---|---|---|
| Start-up | 128.4 ms | 1873.6 ms | 15 times |
| Prefix search, linear scan | 0.670 ms | 18.648 ms | 28 times |
| Prefix search, AVL range query | 0.127 ms | 2.513 ms | 20 times |
| Serial lookup, linear search | 174.85 us | 5871.78 us | 34 times |
| Serial lookup, binary search | 1.45 us | 2.19 us | 1.5 times |
| Serial lookup, hash table | 1.08 us | 1.35 us | 1.3 times |
| Autocomplete (Trie) | 0.436 ms | 5.287 ms | 12 times |

When the data grew ten times, linear search became 34 times slower, while binary search
became only 1.5 times slower and the hash table lookup stayed almost constant. This
matches O(n), O(log n) and O(1). Linear search grew by more than ten times because the
larger data no longer fits in the processor cache; Big-O describes the trend, not the
exact factor on one machine. Start-up grew 15 times because loading n items costs
O(n log n) (each AVL insert is O(log n)).

The prefix search was 5 to 7 times faster than a linear scan at both sizes. A 3-letter
prefix matches a fixed share of all items, so the number of results m grows with n and
the cost O(log n + m) of the AVL range query stays proportional to n. The tree saves the
work of scanning the non-matching items, and it would be much faster for a selective
prefix with few matches.

At 5,000 items binary search was slightly slower than the hash table only after we
measured the Hash Table directly. With the service wrapper (`get_item_by_serial`, about
four hash operations) the hash lookup measured 4.11 us, because our hash function is
written in Python and loops over every character of the key.