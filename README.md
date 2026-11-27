# EngInventory

**School of Engineering Equipment & Tools Dispensing Inventory System**
A standalone, offline Windows desktop application, built for [COURSE NAME], [SECTION].

Group [NN]: [Member 1], [Member 2], [Member 3], [Member 4]

## What it does

Students and faculty borrow laboratory equipment and tools. The administrator adds items
with specifications and a photo. The app tracks availability, active loans, waitlists
and overdue items. It runs completely offline.

## Features

| # | Feature | Notes |
|---|---|---|
| F1 | Add item with specifications | Validated form, duplicate serial numbers rejected |
| F2 | Attach an actual photo | JPG/PNG up to 2 MB, copied to the app folder, thumbnail made, shown in the list and detail view |
| F3 | Search and filter | Live name-prefix search with autocomplete, exact Item ID, category filter |
| F4 | Browse inventory | Sorted A-Z or by category, with thumbnails |
| F5 | Borrow | ID number, name, role, purpose, due date |
| F6 | Waitlist | First come, first served; first in line is promoted on return |
| F7 | Return | Good / Damaged / Lost, availability restored, waitlist processed |
| F8 | Overdue alerts | On launch and on demand, most overdue first |
| F9 | Undo last return | Button or Ctrl+Z (Admin) |
| F10 | Reports | Borrowing history and current inventory to CSV or PDF |
| F11 | User roles | Admin, Student, Faculty; passwords hashed with PBKDF2 |
| F12 | Backup / Restore | Admin menu; zips the database and photos |
| F13 | Windows installer | `EngInventory_Setup_1.0.0.exe` (Inno Setup) |

## Data structures and algorithms (all written from scratch in `src/dsa/`)

| # | Structure / algorithm | Used for |
|---|---|---|
| D1 | Hash Table (separate chaining) | Item lookup by ID and serial number, loan lookup |
| D2 | AVL Tree | Sorted browse listing, name-prefix range search |
| D3 | Trie | Search-box autocomplete |
| D4 | Queue (linked nodes) | FIFO waitlist per item |
| D5 | Stack | Undo of the last returns |
| D6 | Min-Heap | Overdue list, earliest due date first |
| D7 | Linked List | Active loans record store |
| D8 | Merge Sort (stable, with key) | Sorting report exports and category listing |
| D9 | Binary Search | Fast lookup in a sorted array |

Each file starts with a complexity table. Unit tests are in `tests/`.

## Requirements

- Windows 10 or 11
- Python 3.11 (only needed to run from source; the installed app needs no Python)

## Run from source

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m src.main
```

On the first run the app creates its data folder, the database and 8 sample items.
Default administrator: username `admin`, password `Admin@123`.
Students and faculty create their own accounts with **Create Account** on the login screen.

## Run the tests

```powershell
python -m unittest discover -s tests -t .
```

## Measure the speed

```powershell
python -m tests.benchmark_search            # 8,000 items in a temporary database
python -m tests.benchmark_search 5000       # a different number of items
```

The results are saved in `docs/benchmark_results.txt`.

## Build the installer

```powershell
python build\make_icon.py                   # once: creates assets\icons\app.ico
pyinstaller --noconfirm --workpath build\work --distpath dist build\EngInventory.spec
```

Then open `build\installer.iss` in Inno Setup Compiler and press Ctrl+F9.
The installer is created in `installer\`.

Windows SmartScreen may show "Windows protected your PC" because the installer is not
code-signed. Click "More info", then "Run anyway". A production release would need a
code-signing certificate.

## Where the app keeps its data

| What | Location |
|---|---|
| Program | `C:\Program Files\EngInventory\` |
| Database | `%LOCALAPPDATA%\EngInventory\inventory.db` |
| Photos | `%LOCALAPPDATA%\EngInventory\images\` |
| Thumbnails | `%LOCALAPPDATA%\EngInventory\thumbnails\` |
| Backups | `%LOCALAPPDATA%\EngInventory\backups\` |
| Log | `%LOCALAPPDATA%\EngInventory\logs\app.log` |

The app never writes to Program Files. Uninstalling the program keeps the data folder.

## Who can do what

| Action | Admin | Student / Faculty |
|---|---|---|
| Search, browse, view details | Yes | Yes |
| Add / delete items, change photos | Yes | No |
| Borrow | For anyone | Only as themselves |
| Return | Any loan | Only their own loans |
| Undo last return | Yes | No |
| Overdue list | All loans | Only their own |
| Reports, Backup, Restore | Yes | No |

## Project structure

```
EngInventory/
  src/
    main.py          start-up, login loop, single-instance lock
    dsa/             D1-D9, one file each
    db/              schema.sql, db_manager.py, loan_db.py
    services/        item, loan, auth, image, report, backup, seed data, session
    ui/              PySide6 windows and dialogs
  tests/             unit tests and the benchmark
  build/             EngInventory.spec, installer.iss, make_icon.py
  assets/icons/      application icon
  docs/              report, complexity tables, user manual, benchmark results
  requirements.txt
```

## Known limitations

- There is no "change password" screen; the default admin password stays the same.
- If every unit of an item is marked Lost, people still waiting for it stay on the waitlist.
- Deleting an item also deletes its loan history (deleting is refused while the item is
  on loan or has a waitlist).
- The undo stack is kept in memory and is empty after the app is restarted.
- Waitlist promotion is shown on screen; there is no email or push notification.

## Credits

PySide6 (Qt), Pillow, ReportLab, SQLite, PyInstaller and Inno Setup.
All data structures and algorithms in `src/dsa/` are our own code.  