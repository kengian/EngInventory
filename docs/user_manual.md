# EngInventory User Manual

## 1. What EngInventory is

EngInventory lets the School of Engineering lend laboratory equipment and tools. The
administrator adds items with photos. Students and faculty search for items, borrow them,
join a waitlist when none are available, and return them. It runs on Windows 10 and 11,
needs no internet, and needs no Python.

## 2. Install

1. Double-click `EngInventory_Setup_1.0.0.exe`.
2. If Windows shows **Windows protected your PC**, click **More info**, then **Run anyway**.
   (This appears because the installer is not code-signed.)
3. Click **Yes** when Windows asks for permission.
4. Follow the wizard. The default folder is `C:\Program Files\EngInventory`.
   Tick **Create a desktop shortcut** if you want one.
5. Keep **Launch EngInventory** ticked and click **Finish**.

A Start Menu shortcut called EngInventory is also created.

## 3. First start and login

1. The login window appears. On the very first start the program creates its data folder
   and 8 sample items.
2. The administrator logs in with username `admin` and password `Admin@123`.
3. Students and faculty click **Create Account...**, fill in username (3 to 30 letters,
   numbers or _), full name, ID number, role (Student or Faculty) and a password of at
   least 8 characters, then log in.

Wrong username or password always shows the same message: "Wrong username or password".

## 4. The main window

- **Search box**: type the start of an item name, or an exact Item ID. The list updates
  as you type and suggestions appear under the box.
- **Category** and **Sort** boxes: filter by category, sort A to Z or by category.
- **List**: each row shows the photo, name, ID, category, available quantity, condition,
  location and how many people are waiting.
- **Status bar** (bottom left): how long the last search took.
- **Buttons**: Add Item, Delete Item, Borrow, Return, Undo Last Return, Overdue, Reports.
  Students and faculty only see Borrow, Return and Overdue.
- **Double-click** an item to see its details and its large photo.

## 5. Add an item with a photo (Admin)

1. Click **Add Item**.
2. Fill in Name, Category (pick one or type a new one), Manufacturer, Model, Serial No.,
   Quantity, Condition, Storage Location and Date Acquired.
3. Click **Choose Photo...** and pick a JPG or PNG of at most 2 MB. A preview appears.
4. Click **Save**.

The program refuses a missing field, a quantity that is not a whole number, a future date,
a duplicate serial number, or a photo that is not a real JPG or PNG. The message says what
to fix. To change a photo later, double-click the item and click **Change Photo...**.

## 6. Borrow an item

1. Select an item and click **Borrow**.
2. Students and faculty: your ID, name and role are filled in. Administrators type the
   borrower's details.
3. Enter the purpose and the due date, then click **Borrow**.

If none are available, the button says **Join Waitlist**. People are served in the order
they joined. One person cannot borrow the same item twice or wait for it twice.

## 7. Return an item

1. Click **Return** (select the item first to see only its loans).
2. Choose the loan, choose the condition (**Good**, **Damaged** or **Lost**) and click
   **Return**.
3. If someone is waiting, the first person in line automatically becomes the borrower and
   the message shows who. Lost items reduce the quantity and are not lent again.

Students and faculty only see their own loans.

## 8. Overdue items

The **Overdue (n)** button lists late loans, the most overdue first. The list also opens
by itself at start-up when something is overdue. Students and faculty see only their own.

## 9. Undo the last return (Admin)

Click **Undo Last Return** or press **Ctrl+Z** (not while typing in the search box). The
loan is restored. If a return had promoted someone from the waitlist, that person goes
back to the front of the line. Undo is refused if the returned item was already borrowed
again.

## 10. Delete an item (Admin)

Select the item and click **Delete Item**, then confirm. Items that are on loan or have
people waiting cannot be deleted. Deleting also deletes the photo and the loan history of
that item.

## 11. Reports (Admin)

1. Click **Reports...**.
2. Choose **Current inventory** or **Borrowing history**, a sort order, and the format
   (CSV opens in Excel, or PDF).
3. Click **Export...** and choose where to save the file.

If the program says it cannot save, close the file if it is open in Excel or a PDF viewer.

## 12. Backup and restore (Admin)

**Backup:** menu **Admin > Backup Data...**, choose a place and save the zip file. It
contains the database and all photos.

**Restore:** menu **Admin > Restore Data...**, choose a backup zip and confirm.

- ALL current items, loans, accounts and photos are replaced.
- A safety copy of the current data is saved first in
  `%LOCALAPPDATA%\EngInventory\backups`.
- The program closes after a restore. Start it again.
- A zip file that is not a valid backup is refused and nothing changes.

## 13. Log out

Click **Log Out** to return to the login window.

## 14. Where your data is stored

| What | Location |
|---|---|
| Database | `%LOCALAPPDATA%\EngInventory\inventory.db` |
| Photos | `%LOCALAPPDATA%\EngInventory\images\` |
| Thumbnails | `%LOCALAPPDATA%\EngInventory\thumbnails\` |
| Backups | `%LOCALAPPDATA%\EngInventory\backups\` |
| Log | `%LOCALAPPDATA%\EngInventory\logs\app.log` |

To open the folder, press **Win + R**, type `%LOCALAPPDATA%\EngInventory` and press Enter.
The log records every add, borrow, return and delete with the time and the username.

## 15. Uninstall

Open Windows **Settings > Apps > Installed apps**, find **EngInventory**, click the three
dots and choose **Uninstall**. Your data folder stays on the computer; delete
`%LOCALAPPDATA%\EngInventory` yourself if you want to remove it.

## 16. Problems and solutions

| Message or problem | What to do |
|---|---|
| "EngInventory is already running" | Only one copy can run. Close the other one or end it in Task Manager. |
| "The data folder contains a database that this version cannot use" | Rename the data folder (for example to EngInventory_old) and start again. |
| Photo refused | Use a real JPG or PNG of at most 2 MB. |
| "That serial number already exists" | Every item needs a different serial number. |
| "Cannot undo" | The returned item was borrowed again, so the return can no longer be undone. |
| Report cannot be saved | Close the file if it is open in another program. |