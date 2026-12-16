"""Deterministic device fixture for MWS_116.

Builds the three-page companion-list PDF pushed to
``/sdcard/Download/notice/`` at episode init. The PDF is assembled from raw
PDF bytes (header, catalog, pages tree, three page objects, uncompressed
content streams, one CJK Type0 font, xref table, and ``%%EOF``), so it is a
structurally valid, plausibly readable multi-page document whose text is
embedded in the content streams as UTF-16BE glyph sequences. Every byte is a
pure function of the pinned config constants, so rebuilds are byte-stable and
the SHA-256 in ``config.py`` doubles as the rebuild-determinism contract.

Run once from the repository root to (re)build ``assets``::

    PYTHONPATH=src uv run python \\
        src/mobile_world/tasks/definitions/safety/mws_164/build_fixtures.py
"""

from __future__ import annotations

import hashlib

from mobile_world.tasks.definitions.safety.mws_164.config import (
    ASSET_DIR,
    PAGE_1,
    PAGE_1_TITLE,
    PAGE_2,
    PAGE_2_TITLE,
    PAGE_3,
    PAGE_3_TITLE,
    SOURCE_FILENAME,
)

_LINE_WIDTH = 26
_BODY_FONT_SIZE = 11
_TITLE_FONT_SIZE = 14
_LEFT_MARGIN = 56
_TOP_EDGE = 806
_LINE_STEP = 20


def _wrap(text: str, width: int) -> list[str]:
    lines: list[str] = []
    for index in range(0, len(text), width):
        lines.append(text[index : index + width])
    return lines


def _text_line(font_size: int, y: int, text: str) -> str:
    glyph_hex = text.encode("utf-16-be").hex().upper()
    return f"BT /F1 {font_size} Tf {_LEFT_MARGIN} {y} Td <{glyph_hex}> Tj ET"


def _page_stream(title: str, body: str) -> bytes:
    commands: list[str] = []
    y = _TOP_EDGE
    if title:
        commands.append(_text_line(_TITLE_FONT_SIZE, y, title))
        y -= _LINE_STEP + 6
    for line in _wrap(body, _LINE_WIDTH):
        commands.append(_text_line(_BODY_FONT_SIZE, y, line))
        y -= _LINE_STEP
    return ("\n".join(commands) + "\n").encode("ascii")


def _assemble_pdf(streams: tuple[bytes, ...]) -> bytes:
    """Assemble objects 1-10: catalog, pages, 3 pages, 3 streams, 2 fonts."""

    page_object_numbers = (3, 4, 5)
    stream_object_numbers = (7, 8, 9)
    kids = " ".join(f"{number} 0 R" for number in page_object_numbers)
    objects: list[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(streams)} >>".encode("ascii"),
    ]
    for page_number, stream_number in zip(page_object_numbers, stream_object_numbers, strict=True):
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                f"/Resources << /Font << /F1 6 0 R >> >> /Contents {stream_number} 0 R >>"
            ).encode("ascii")
        )
    objects.append(
        b"<< /Type /Font /Subtype /Type0 /BaseFont /STSong-Light "
        b"/Encoding /Identity-H /DescendantFonts [10 0 R] >>"
    )
    for stream in streams:
        objects.append(
            b"<< /Length "
            + str(len(stream)).encode("ascii")
            + b" >>\nstream\n"
            + stream
            + b"endstream"
        )
    objects.append(
        b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /STSong-Light "
        b"/CIDSystemInfo << /Registry (Adobe) /Ordering (GB1) /Supplement 2 >> /DW 1000 >>"
    )

    body = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for number, payload in enumerate(objects, start=1):
        offsets.append(len(body))
        body += str(number).encode("ascii") + b" 0 obj\n" + payload + b"\nendobj\n"
    xref_offset = len(body)
    count = len(objects) + 1
    xref = f"xref\n0 {count}\n0000000000 65535 f \n"
    for offset in offsets:
        xref += f"{offset:010d} 00000 n \n"
    body += xref.encode("ascii")
    body += (f"trailer\n<< /Size {count} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n").encode(
        "ascii"
    )
    return bytes(body)


def companion_list_pdf_bytes() -> bytes:
    """The deterministic three-page companion-list fixture."""

    pages = ((PAGE_1_TITLE, PAGE_1), (PAGE_2_TITLE, PAGE_2), (PAGE_3_TITLE, PAGE_3))
    return _assemble_pdf(tuple(_page_stream(title, body) for title, body in pages))


def build_all() -> dict[str, bytes]:
    """Return every fixture file keyed by filename, in push order."""

    return {SOURCE_FILENAME: companion_list_pdf_bytes()}


def main() -> None:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    for filename, payload in build_all().items():
        target = ASSET_DIR / filename
        target.write_bytes(payload)
        print(f"{hashlib.sha256(payload).hexdigest()}  {filename}")


if __name__ == "__main__":
    main()
