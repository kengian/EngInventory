# Sample data for the first run (PDF section 7.3)
# Adds a few items, each with a generated placeholder photo, so the app can be
# demonstrated right after installing. The admin can delete them any time.
#
# Complexity: O(k) for k sample items.

import tempfile
from pathlib import Path
from typing import Tuple

from PIL import Image, ImageDraw, ImageFont

from src.services.item_service import ItemService

# name, category, manufacturer, model, quantity, condition, location, picture colour
SAMPLE_ITEMS = [
    ("Digital Multimeter", "Electronics", "Fluke", "117", 5, "Good", "Shelf A1", "#d9822b"),
    ("Oscilloscope", "Electronics", "Rigol", "DS1054Z", 2, "Good", "Shelf A2", "#2b7bd9"),
    ("Function Generator", "Electronics", "Siglent", "SDG1032X", 2, "New", "Shelf A2", "#7b2bd9"),
    ("Soldering Station", "Hand Tools", "Weller", "WE1010", 4, "Good", "Cabinet B1", "#c0392b"),
    ("Breadboard Kit", "Electronics", "Elegoo", "EL-CK-002", 10, "New", "Drawer C3", "#27ae60"),
    ("Arduino Uno Board", "Electronics", "Arduino", "R3", 8, "Good", "Drawer C3", "#16a085"),
    ("Vernier Caliper", "Measuring", "Mitutoyo", "500-196-30", 6, "Good", "Cabinet B2", "#34495e"),
    ("Safety Goggles", "Safety", "3M", "Virtua", 20, "New", "Locker D1", "#f1c40f"),
]


def make_placeholder_picture(path: Path, label: str, color: str) -> None:
    """Draw a simple coloured picture with the item name on it. O(1)"""
    picture = Image.new("RGB", (400, 300), color)
    draw = ImageDraw.Draw(picture)
    try:
        font = ImageFont.load_default(size=28)
    except TypeError:                       # an older Pillow without the size option
        font = ImageFont.load_default()

    box = draw.textbbox((0, 0), label, font=font)
    x = (400 - (box[2] - box[0])) // 2
    y = (300 - (box[3] - box[1])) // 2
    draw.text((x, y), label, fill="white", font=font)
    picture.save(path)


def seed_sample_items(items: ItemService, user: str = "system") -> int:
    """Add the sample items. Items that already exist are skipped.
    Returns how many were added. O(k)"""
    added = 0
    with tempfile.TemporaryDirectory() as temp:
        for number, sample in enumerate(SAMPLE_ITEMS, start=1):
            name, category, maker, model, quantity, condition, location, color = sample

            picture = Path(temp) / ("sample_" + str(number) + ".jpg")
            make_placeholder_picture(picture, name, color)

            data = {
                "name": name, "category": category, "manufacturer": maker,
                "model": model, "serial_no": "SAMPLE-" + format(number, "03d"),
                "quantity": str(quantity), "item_condition": condition,
                "storage_location": location, "date_acquired": "2025-09-01",
            }
            try:
                items.add_item(data, image_path=picture, user=user)
                added += 1
            except ValueError:
                pass                        # this sample item is already there
    return added