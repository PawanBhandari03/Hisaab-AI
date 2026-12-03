"""Generate the synthetic demo attachments: a printed weighbridge slip, a handwritten-style sale note and a
buyer's bank statement export. Real voice notes and a real handwritten photo are recorded by hand."""

from __future__ import annotations

import csv
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent.parent / "data" / "inbox"
NIRMALA = "C:/Windows/Fonts/Nirmala.ttc"
INK = "C:/Windows/Fonts/Inkfree.ttf"


def nirmala(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(NIRMALA, size, index=1 if bold else 0)


def grain(img: Image.Image, rnd: random.Random, n: int = 4000) -> None:
    w, h = img.size
    for _ in range(n):
        x, y = rnd.randrange(w), rnd.randrange(h)
        g = rnd.randrange(200, 240)
        img.putpixel((x, y), (g, g, g - 10))


def weighbridge_slip(out: Path, *, slip_no: str, date: str, vehicle: str, farmer: str, commodity: str,
                     bags: int, gross: int, tare: int, seed: int = 7) -> None:
    rnd = random.Random(seed)
    w, h = 900, 1150
    img = Image.new("RGB", (w, h), (246, 243, 232))
    d = ImageDraw.Draw(img)
    y = 40
    d.text((w // 2, y), "श्री गणेश वजन काटा", font=nirmala(40, True), fill=(20, 20, 20), anchor="mt")
    y += 60
    d.text((w // 2, y), "SHREE GANESH WEIGHBRIDGE, APMC YARD SHIRUR", font=nirmala(24), fill=(40, 40, 40), anchor="mt")
    y += 50
    d.line((40, y, w - 40, y), fill=(0, 0, 0), width=2)
    y += 30
    rows = [
        ("पावती क्र. / Slip No", slip_no), ("दिनांक / Date", date), ("वाहन / Vehicle", vehicle),
        ("शेतकरी / Farmer", farmer), ("माल / Commodity", commodity), ("गोणी / Bags", str(bags)),
        ("एकूण वजन / Gross (kg)", f"{gross:,}"), ("रिकामे / Tare (kg)", f"{tare:,}"),
        ("निव्वळ वजन / NET (kg)", f"{gross - tare:,}"),
    ]
    for label, value in rows:
        f = nirmala(32, True) if "NET" in label else nirmala(30)
        d.text((60, y), label, font=f, fill=(25, 25, 25))
        d.text((w - 60, y), value, font=f, fill=(25, 25, 25), anchor="ra")
        y += 70
    d.line((40, y, w - 40, y), fill=(0, 0, 0), width=2)
    d.text((60, y + 40), "ऑपरेटर सही / Operator", font=nirmala(24), fill=(60, 60, 60))
    grain(img, rnd)
    img = img.rotate(rnd.uniform(-2.5, 2.5), expand=True, fillcolor=(90, 80, 70)).filter(ImageFilter.GaussianBlur(0.6))
    img.save(out)


def handwritten_note(out: Path, lines: list[str], seed: int = 11) -> None:
    """A sale chit in blue ink on lined notebook paper, slightly rotated."""
    rnd = random.Random(seed)
    w, h = 1000, 760
    img = Image.new("RGB", (w, h), (250, 248, 238))
    d = ImageDraw.Draw(img)
    for y in range(90, h, 70):
        d.line((0, y, w, y), fill=(170, 200, 230), width=2)
    d.line((90, 0, 90, h), fill=(230, 150, 150), width=2)
    y = 40
    for line in lines:
        f = ImageFont.truetype(INK, rnd.randint(46, 52))
        d.text((120 + rnd.randint(-8, 8), y + rnd.randint(-4, 4)), line, font=f, fill=(25, 45, 130))
        y += 70
    grain(img, rnd, 3000)
    img = img.rotate(rnd.uniform(-4, 4), expand=True, fillcolor=(70, 60, 50)).filter(ImageFilter.GaussianBlur(0.8))
    img.save(out)


def bank_export(out: Path) -> None:
    rows = [
        {"Date": "03/12/2026", "Narration": "UPI/CR/634812907/SAI AGRO EXPORTS/LOT0413 ONION", "Reference": "634812907",
         "Credit": "89,090.00"},
        {"Date": "03/12/2026", "Narration": "NEFT/NASHIK FRESH PVT LTD/INV LOT-0414", "Reference": "N337120045",
         "Credit": "20,460.00"},
        {"Date": "03/12/2026", "Narration": "UPI/CR/771204455/GUPTA TRD/ON ACCOUNT", "Reference": "771204455",
         "Credit": "50,000.00"},
        {"Date": "03/12/2026", "Narration": "IMPS/P2A/RAJU K/98220XXXXX", "Reference": "IM9921034", "Credit": "5,000.00"},
    ]
    with out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    weighbridge_slip(OUT / "weighbridge_slip_ws4471.png", slip_no="WS-4471", date="03/12/2026",
                     vehicle="MH12 KT 4471", farmer="रमेश पाटील", commodity="कांदा / Onion", bags=40,
                     gross=5860, tare=3810)
    handwritten_note(OUT / "sale_note_lot412.png", [
        "3/12   Gupta Traders",
        "Lot 412  -  Ramesh Patil",
        "Kanda  40 bori",
        "Rate  1400 /qtl",
        "Gaadi bharke Nashik bhejna",
    ])
    bank_export(OUT / "bank_export_sai_agro.csv")
    print("written to", OUT)
