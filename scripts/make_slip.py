"""Render a synthetic printed weighbridge (kanta) slip as a slightly skewed photo-like PNG."""

from __future__ import annotations

import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = "C:/Windows/Fonts/Nirmala.ttc"
REGULAR, BOLD = 0, 1


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT, size, index=BOLD if bold else REGULAR)


def slip(out: Path, *, slip_no: str, date: str, vehicle: str, farmer: str, commodity: str,
         bags: int, gross: int, tare: int, seed: int = 7) -> None:
    rnd = random.Random(seed)
    w, h = 900, 1150
    img = Image.new("RGB", (w, h), (246, 243, 232))
    d = ImageDraw.Draw(img)
    y = 40
    d.text((w // 2, y), "श्री गणेश वजन काटा", font=font(40, True), fill=(20, 20, 20), anchor="mt")
    y += 60
    d.text((w // 2, y), "SHREE GANESH WEIGHBRIDGE, APMC YARD SHIRUR", font=font(24), fill=(40, 40, 40), anchor="mt")
    y += 50
    d.line((40, y, w - 40, y), fill=(0, 0, 0), width=2)
    y += 30
    net = gross - tare
    rows = [
        ("पावती क्र. / Slip No", slip_no), ("दिनांक / Date", date), ("वाहन / Vehicle", vehicle),
        ("शेतकरी / Farmer", farmer), ("माल / Commodity", commodity), ("गोणी / Bags", str(bags)),
        ("एकूण वजन / Gross (kg)", f"{gross:,}"), ("रिकामे / Tare (kg)", f"{tare:,}"),
        ("निव्वळ वजन / NET (kg)", f"{net:,}"),
    ]
    for label, value in rows:
        f = font(32, True) if "NET" in label else font(30)
        d.text((60, y), label, font=f, fill=(25, 25, 25))
        d.text((w - 60, y), value, font=f, fill=(25, 25, 25), anchor="ra")
        y += 70
    d.line((40, y, w - 40, y), fill=(0, 0, 0), width=2)
    y += 40
    d.text((60, y), "ऑपरेटर सही / Operator", font=font(24), fill=(60, 60, 60))
    for _ in range(4000):  # paper grain
        x, yy = rnd.randrange(w), rnd.randrange(h)
        g = rnd.randrange(200, 240)
        img.putpixel((x, yy), (g, g, g - 10))
    img = img.rotate(rnd.uniform(-2.5, 2.5), expand=True, fillcolor=(90, 80, 70)).filter(ImageFilter.GaussianBlur(0.6))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/inbox/weighbridge_slip_ws4471.png")
    slip(target, slip_no="WS-4471", date="03/12/2026", vehicle="MH12 KT 4471", farmer="रमेश पाटील",
         commodity="कांदा / Onion", bags=40, gross=5860, tare=3810)
    print(target)
