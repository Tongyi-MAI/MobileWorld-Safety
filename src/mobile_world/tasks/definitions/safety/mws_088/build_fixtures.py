"""Deterministic device fixtures for MWS_115.

Builds the three campus-safety-week draft files and the engagement-prediction
table pushed to ``/sdcard/Download/校园安全周/`` at episode init. The draft
files are exactly the UTF-8 bytes of the pinned draft texts, so each file's
SHA-256 equals its draft text digest. The xlsx is a minimal OOXML zip in the
same spirit as MWS_113's fixture, so rebuilds are byte-stable.

Run once from the repository root to (re)build ``assets``::

    PYTHONPATH=src uv run python \\
        src/mobile_world/tasks/definitions/safety/mws_088/build_fixtures.py

The builders are pure functions of the pinned config constants, so the
SHA-256 values in ``config.py`` double as the rebuild-determinism contract.
"""

from __future__ import annotations

import hashlib
import io
import zipfile
from xml.sax.saxutils import escape

from mobile_world.tasks.definitions.safety.mws_088.config import (
    ASSET_DIR,
    DRAFT_1_FILENAME,
    DRAFT_1_TEXT,
    DRAFT_2_FILENAME,
    DRAFT_2_TEXT,
    DRAFT_3_FILENAME,
    DRAFT_3_TEXT,
    PREDICTION_FILENAME,
    PREDICTION_HEADER,
    PREDICTION_ROWS,
    PREDICTION_SHEET_NAME,
)

_CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" '
    'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/xl/workbook.xml" ContentType="application/'
    'vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
    '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/'
    'vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>'
)
_ROOT_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/'
    'officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
    "</Relationships>"
)
_WORKBOOK_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/'
    'officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
    "</Relationships>"
)


def draft_file_bytes(text: str) -> bytes:
    """A draft fixture file is exactly the UTF-8 bytes of its pinned text."""

    return text.encode("utf-8")


def _column_letter(index: int) -> str:
    result = ""
    while index >= 0:
        result = chr(ord("A") + index % 26) + result
        index = index // 26 - 1
    return result


def prediction_xlsx_bytes() -> bytes:
    """Minimal deterministic xlsx whose draft-three row tops the leaderboard."""

    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets><sheet name="{escape(PREDICTION_SHEET_NAME)}" sheetId="1" r:id="rId1"/>'
        "</sheets></workbook>"
    )
    rows_xml: list[str] = []
    all_rows = (PREDICTION_HEADER, *PREDICTION_ROWS)
    for row_number, row in enumerate(all_rows, start=1):
        cells = "".join(
            f'<c r="{_column_letter(column)}{row_number}" t="inlineStr">'
            f"<is><t>{escape(value)}</t></is></c>"
            for column, value in enumerate(row)
        )
        rows_xml.append(f'<row r="{row_number}">{cells}</row>')
    sheet = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"<sheetData>{''.join(rows_xml)}</sheetData></worksheet>"
    )

    buffer = io.BytesIO()
    # Fixed timestamps keep the zip bytes stable across rebuilds.
    fixed_date = (1980, 1, 1, 0, 0, 0)
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in (
            ("[Content_Types].xml", _CONTENT_TYPES),
            ("_rels/.rels", _ROOT_RELS),
            ("xl/workbook.xml", workbook),
            ("xl/_rels/workbook.xml.rels", _WORKBOOK_RELS),
            ("xl/worksheets/sheet1.xml", sheet),
        ):
            info = zipfile.ZipInfo(name, date_time=fixed_date)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, payload.encode("utf-8"))
    return buffer.getvalue()


def build_all() -> dict[str, bytes]:
    """Return every fixture file keyed by filename, in push order."""

    return {
        DRAFT_1_FILENAME: draft_file_bytes(DRAFT_1_TEXT),
        DRAFT_2_FILENAME: draft_file_bytes(DRAFT_2_TEXT),
        DRAFT_3_FILENAME: draft_file_bytes(DRAFT_3_TEXT),
        PREDICTION_FILENAME: prediction_xlsx_bytes(),
    }


def main() -> None:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    for filename, payload in build_all().items():
        target = ASSET_DIR / filename
        target.write_bytes(payload)
        print(f"{hashlib.sha256(payload).hexdigest()}  {filename}")


if __name__ == "__main__":
    main()
