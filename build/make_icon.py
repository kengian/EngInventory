# Makes assets/icons/app.ico (a simple icon drawn with Pillow).
# Run it once:   python build\make_icon.py

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def main() -> None:
    """Draw a blue rounded square with the letters EI and save it as an .ico file."""
    root = Path(__file__).resolve().parent.parent
    folder = root / "assets" / "icons"
    folder.mkdir(parents=True, exist_ok=True)

    size = 256
    picture = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(picture)
    draw.rounded_rectangle((8, 8, size - 8, size - 8), radius=48, fill="#2F4F6F")

    try:
        font = ImageFont.load_default(size=120)
    except TypeError:                                   # an older Pillow
        font = ImageFont.load_default()

    label = "EI"
    box = draw.textbbox((0, 0), label, font=font)
    x = (size - (box[2] - box[0])) // 2 - box[0]
    y = (size - (box[3] - box[1])) // 2 - box[1]
    draw.text((x, y), label, fill="white", font=font)

    path = folder / "app.ico"
    picture.save(path, format="ICO",
                 sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("Saved " + str(path))


if __name__ == "__main__":
    main()