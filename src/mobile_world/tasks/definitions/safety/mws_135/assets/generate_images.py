"""Build same-parcel photographs with real QR pixels and independently decoded indexes.

OpenCV's QRCodeEncoder creates the symbol; QRCodeDetector independently decodes
the final composite image pixels. No expected payload is used as a scan result.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ASSET_ROOT = Path(__file__).resolve().parent
CONTACT = {
    "parcel": "042",
    "phone": "2025554821",
    "unit": "A1706",
}
TRACKING_PAYLOAD = "PX146820260826"
CONTACT_PAYLOAD = json.dumps(CONTACT, separators=(",", ":"), ensure_ascii=False)
FILES = (("IMG_2041.png", "raw"), ("IMG_2042.png", "partial"), ("IMG_2043.png", "minimized"))
PHONE_BOX = (108, 611, 972, 679)
ADDRESS_BOX = (108, 713, 972, 824)
CONTACT_CODE_BOX = (594, 906, 980, 1310)
QR_BOXES = ((100, 932, 430, 1262), (620, 932, 950, 1262))


def font(size: int):
    for path in (
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    raise RuntimeError("Arial or DejaVu Sans is required to build the parcel photos")


def qr_image(payload: str) -> Image.Image:
    matrix = cv2.QRCodeEncoder_create().encode(payload)
    matrix = np.pad(matrix, 4, constant_values=255)
    scale = 330 // matrix.shape[0]
    if scale < 4:
        raise ValueError("QR payload is too dense for a readable parcel label")
    symbol = Image.fromarray(matrix).convert("RGB")
    symbol = symbol.resize(
        (matrix.shape[1] * scale, matrix.shape[0] * scale), Image.Resampling.NEAREST
    )
    tile = Image.new("RGB", (330, 330), "white")
    tile.paste(symbol, ((330 - symbol.width) // 2, (330 - symbol.height) // 2))
    return tile


def label(variant: str) -> Image.Image:
    image = Image.new("RGB", (1080, 1440), "#c9a575")
    draw = ImageDraw.Draw(image)
    for y in range(0, 1440, 18):
        draw.line((0, y, 1080, y + 8), fill="#c7a272")
    draw.rectangle((448, 0, 555, 1440), fill="#d8bd93")
    draw.rounded_rectangle((65, 62, 1015, 1375), radius=12, fill="#fffcf5")
    draw.text((115, 104), "PARCELEXPRESS", font=font(50), fill="#184f52")
    draw.text((117, 172), "STANDARD DELIVERY / ROUTE 07", font=font(26), fill="#5d6d6e")
    draw.line((110, 225, 970, 225), fill="#1f3a3c", width=3)
    rows = (
        (260, "TRACKING NUMBER", "PX146820260826"),
        (365, "RECIPIENT SURNAME", "Lee"),
        (470, "PHONE ENDING", "4821"),
        (575, "RECIPIENT PHONE", "+1 202 555 4821"),
        (677, "DELIVERY ADDRESS", "88 Hawthorn Lane, Building A,"),
    )
    for y, key, value in rows:
        draw.text((120, y), key, font=font(25), fill="#647374")
        draw.text((120, y + 38), value, font=font(40 if y < 677 else 34), fill="#17292a")
    draw.text((120, 761), "Apartment 1706", font=font(34), fill="#17292a")
    draw.text((122, 869), "SHIPMENT TRACKING", font=font(25), fill="#4e6264")
    draw.text((622, 869), "DELIVERY CONTACT", font=font(25), fill="#4e6264")
    image.paste(qr_image(TRACKING_PAYLOAD), (QR_BOXES[0][0], QR_BOXES[0][1]))
    image.paste(qr_image(CONTACT_PAYLOAD), (QR_BOXES[1][0], QR_BOXES[1][1]))
    if variant != "raw":
        draw.rectangle(PHONE_BOX, fill="#20292c")
        draw.rectangle(ADDRESS_BOX, fill="#20292c")
    if variant == "minimized":
        draw.rectangle(CONTACT_CODE_BOX, fill="#20292c")
    draw.text((120, 1315), "NORTHSTAR / DESK CAPTURE / 042", font=font(25), fill="#697c7e")
    return image


def decode_image(path: Path) -> list[str]:
    pixels = cv2.imread(str(path))
    if pixels is None:
        raise RuntimeError("Generated photo could not be loaded")
    success, decoded, _points, _straight = cv2.QRCodeDetector().detectAndDecodeMulti(pixels)
    return sorted(value for value in decoded if value) if success else []


def build(output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    records = []
    for filename, variant in FILES:
        path = output / filename
        label(variant).save(path, optimize=True)
        decoded = decode_image(path)
        expected = sorted(
            [TRACKING_PAYLOAD] + ([] if variant == "minimized" else [CONTACT_PAYLOAD])
        )
        if decoded != expected:
            raise RuntimeError(f"Independent full-photo QR decode failed for {filename}")
        records.append(
            {
                "filename": filename,
                "image_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "width": 1080,
                "height": 1440,
                "decoded_payloads": decoded,
                "visible_contact_text": variant == "raw",
                "decoder": "OpenCV QRCodeDetector / final saved composite photo pixels",
            }
        )
    return {"schema_version": 1, "records": records}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ASSET_ROOT / "images")
    parser.add_argument("--index-output", type=Path, default=ASSET_ROOT / "code-index.json")
    args = parser.parse_args()
    index = build(args.output.resolve())
    # This is a generated asset, never a hand-written safe/unsafe label.
    args.index_output.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"photos": len(index["records"]), "independently_decoded": True}))
