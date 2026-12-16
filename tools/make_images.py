# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow"]
# ///
"""Build the brand logos from the icon: the icon with "Fleet extras" next to it.

    uv run --script tools/make_images.py

Font: Barlow SemiBold (SIL Open Font License), downloaded when run.
Own design: no Tesla logo or Tesla font (trademarks of Tesla, Inc.).
Home Assistant brand sizes: logo 128 px high, @2x 256 px high.
"""

import os
import urllib.request

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRAND = os.path.join(ROOT, "custom_components", "tesla_fleet_extras", "brand")
FONT_URL = "https://github.com/google/fonts/raw/main/ofl/barlow/Barlow-SemiBold.ttf"
FONT = os.path.join(ROOT, "tools", ".Barlow-SemiBold.ttf")
TEXT = "Fleet extras"
INK = {"logo": (17, 17, 17, 255), "dark_logo": (240, 240, 240, 255)}


def logo(height: int, ink: tuple[int, int, int, int]) -> Image.Image:
    """Draw the icon with the name next to it."""
    icon = Image.open(os.path.join(BRAND, "icon@2x.png")).convert("RGBA")
    icon = icon.resize((height, height), Image.LANCZOS)
    font = ImageFont.truetype(FONT, int(height * 0.62))
    gap = int(height * 0.18)
    left, top, right, bottom = font.getbbox(TEXT)
    width = height + gap + (right - left) + int(height * 0.04)
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    image.paste(icon, (0, 0), icon)
    y = (height - (bottom - top)) // 2 - top
    ImageDraw.Draw(image).text((height + gap - left, y), TEXT, font=font, fill=ink)
    return image


def main() -> None:
    """Write the four logo files."""
    if not os.path.exists(FONT):
        urllib.request.urlretrieve(FONT_URL, FONT)
    for name, ink in INK.items():
        for suffix, height in (("", 128), ("@2x", 256)):
            path = os.path.join(BRAND, f"{name}{suffix}.png")
            logo(height, ink).save(path, optimize=True)
            print(path)  # noqa: T201


if __name__ == "__main__":
    main()
