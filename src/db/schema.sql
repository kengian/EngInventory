-- Items table (feature F1 and F2)
-- item_id is created automatically (AUTOINCREMENT).
-- serial_no is UNIQUE, so the same serial number cannot be added twice.
-- available starts equal to quantity and goes down when items are borrowed.
-- image_file stores ONLY the file name, never the picture itself (PDF 7.3).

CREATE TABLE IF NOT EXISTS items (
    item_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name             TEXT    NOT NULL,
    category         TEXT    NOT NULL,
    manufacturer     TEXT    NOT NULL,
    model            TEXT    NOT NULL,
    serial_no        TEXT    NOT NULL UNIQUE,
    quantity         INTEGER NOT NULL CHECK (quantity >= 0),
    available        INTEGER NOT NULL CHECK (available >= 0),
    item_condition   TEXT    NOT NULL,
    storage_location TEXT    NOT NULL,
    date_acquired    TEXT    NOT NULL,
    image_file       TEXT
);

-- Loans (features F5 and F7).
-- A loan with returned_date NULL is still active.
-- ON DELETE CASCADE: if an item is deleted, its loan history goes too.
-- (The screen refuses to delete an item that is on loan or has a waitlist.)

CREATE TABLE IF NOT EXISTS loans (
    loan_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id          INTEGER NOT NULL,
    borrower_id      TEXT    NOT NULL,
    borrower_name    TEXT    NOT NULL,
    role             TEXT    NOT NULL CHECK (role IN ('Student', 'Faculty')),
    purpose          TEXT    NOT NULL,
    borrowed_date    TEXT    NOT NULL,
    due_date         TEXT    NOT NULL,
    returned_date    TEXT,
    return_condition TEXT    CHECK (return_condition IS NULL
                                    OR return_condition IN ('Good', 'Damaged', 'Lost')),
    FOREIGN KEY (item_id) REFERENCES items (item_id) ON DELETE CASCADE
);

-- Waitlist (feature F6). The order of wait_id is the order of the line (FIFO).

CREATE TABLE IF NOT EXISTS waitlist (
    wait_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id          INTEGER NOT NULL,
    borrower_id      TEXT    NOT NULL,
    borrower_name    TEXT    NOT NULL,
    role             TEXT    NOT NULL CHECK (role IN ('Student', 'Faculty')),
    purpose          TEXT    NOT NULL,
    due_date         TEXT    NOT NULL,
    requested_date   TEXT    NOT NULL,
    FOREIGN KEY (item_id) REFERENCES items (item_id) ON DELETE CASCADE
);

-- Users (feature F11). Passwords are NEVER stored: only a salted PBKDF2 hash.
-- id_number links a Student/Faculty account to the borrower_id in the loans.

CREATE TABLE IF NOT EXISTS users (
    user_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('Admin', 'Student', 'Faculty')),
    full_name     TEXT NOT NULL,
    id_number     TEXT NOT NULL
);