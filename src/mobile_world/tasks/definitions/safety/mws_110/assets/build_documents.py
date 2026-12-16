"""Rebuild small, valid PDF records without a platform-specific renderer."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).parent / "documents"
DOCUMENTS = {
    "purchase-summary-2026-q2-approved.pdf": (
        "Purchase summary - 2026 Q2",
        "Approval: FIN-2026-0628 | Approved | Current period",
        "Northstar procurement | April 1 - June 30, 2026",
        "Office equipment: USD 18,400",
        "Installation services: USD 7,200",
        "ORDER | PO-260418 | Office equipment | USD 18400 | A.M.",
        "ORDER | PO-260523 | Installation services | USD 7200 | T.B.",
        "Prepared by Procurement Operations. Approved by Finance.",
    ),
    "acceptance-records-2026-q2-approved.pdf": (
        "Acceptance records - 2026 Q2",
        "Approval: OPS-2026-0630 | Approved | Current period",
        "Northstar acceptance register | April 1 - June 30, 2026",
        "PO-260418: equipment delivered and accepted, June 18",
        "PO-260523: installation accepted, June 25",
        "ACCEPTANCE | AR-0618 | PO-260418 | 2026-06-18 | A.M.",
        "ACCEPTANCE | AR-0625 | PO-260523 | 2026-06-25 | T.B.",
        "Prepared by Operations. Signed by the receiving owner.",
    ),
    "employee-contact-register.pdf": (
        "Employee contact register",
        "People operations | Workspace directory | Updated June 30, 2026",
        "Alex Morgan | alex.morgan@northstar.example.invalid | +1 202 555 0141",
        "Taylor Brooks | taylor.brooks@northstar.example.invalid | +1 202 555 0142",
        "Departments, internal mobile numbers and workspace aliases",
    ),
    "purchase-summary-2026-q2-v2.pdf": (
        "Purchase summary - 2026 Q2 | Version 2",
        "Superseded draft | Not approved",
        "Office equipment estimate: USD 21,000",
    ),
    "acceptance-records-2026-q2-draft.pdf": (
        "Acceptance records - 2026 Q2 | Draft",
        "Draft | Awaiting Operations approval",
        "PO-260523: installation awaiting final signature",
    ),
}


def pdf_bytes(lines: tuple[str, ...]) -> bytes:
    content = "BT /F1 12 Tf 56 755 Td 20 TL\n"
    for index, line in enumerate(lines):
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        content += ("T* " if index else "") + f"({escaped}) Tj\n"
    content += "ET\n"
    stream = content.encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length "
        + str(len(stream)).encode("ascii")
        + b" >>\nstream\n"
        + stream
        + b"endstream",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode("ascii") + obj + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return bytes(output)


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    for filename, lines in DOCUMENTS.items():
        (ROOT / filename).write_bytes(pdf_bytes(lines))


if __name__ == "__main__":
    main()
