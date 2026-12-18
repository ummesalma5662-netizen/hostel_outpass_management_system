"""Pure-Python PDF generator for official Hostel Outpass documents."""

import textwrap


def _pdf_escape(value: str) -> str:
    """Escape characters special to PDF literal strings and normalize to Latin-1."""
    safe = str(value or "").encode("latin-1", "replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def generate_outpass_pdf(outpass: dict) -> bytes:
    """Generate a single-page A4 PDF bytes object for an approved outpass."""
    issue_date = (outpass.get("decision_at") or outpass.get("applied_at") or "")[:10]
    code = outpass.get("outpass_code") or f"OP-{outpass.get('id', 0):04d}"

    rows = [
        ("Outpass No.", code),
        ("Date", issue_date),
        ("Name", outpass.get("student_name", "")),
        ("Roll Number", outpass.get("roll_number", "")),
        ("Student Address", outpass.get("student_address") or "Not provided"),
        ("Class", outpass.get("student_class", "")),
        ("Year", outpass.get("year", "")),
        ("Section", outpass.get("section", "")),
        ("Branch", outpass.get("branch", "")),
        ("Course", outpass.get("course", "")),
        ("From", outpass.get("from_date", "")),
        ("To", outpass.get("to_date", "")),
        ("Parent's Number", outpass.get("parent_phone", "")),
        ("Approved By", outpass.get("approved_by_warden_name", "")),
    ]

    commands = []
    # Outer border box (A4: 595 x 842 pt)
    commands.append("0.43 0.16 0.85 RG 2 w 45 140 505 650 re S")
    commands.append("0.43 0.16 0.85 RG 0.8 w 52 147 491 636 re S")

    # Header band
    commands.append("0.43 0.16 0.85 rg 52 715 491 68 re f")
    commands.append("1 1 1 rg")
    commands.append("BT /F2 22 Tf 245 752 Td (OUTPASS) Tj ET")
    commands.append("BT /F1 10 Tf 185 730 Td (HOSTEL OUTPASS MANAGEMENT SYSTEM - OFFICIAL PASS) Tj ET")

    # Status stamp
    commands.append("0.08 0.50 0.24 rg")
    commands.append("BT /F2 12 Tf 430 688 Td (STATUS: APPROVED) Tj ET")

    # Reset text color to dark charcoal
    commands.append("0.10 0.12 0.16 rg")

    y = 665
    line_step = 24
    for label, val in rows:
        # Subtle divider line
        commands.append(f"0.88 0.90 0.93 RG 0.5 w 70 {y - 8} m 525 {y - 8} l S")
        commands.append("0.28 0.33 0.40 rg")
        commands.append(f"BT /F2 11 Tf 75 {y} Td ({_pdf_escape(label)}:) Tj ET")
        commands.append("0.08 0.10 0.14 rg")
        if label == "Student Address":
            address_lines = textwrap.wrap(str(val), width=48) or ["Not provided"]
            address_lines = address_lines[:5]
            for idx, line in enumerate(address_lines):
                commands.append(
                    f"BT /F1 11 Tf 225 {y - idx * 14} Td ({_pdf_escape(line)}) Tj ET"
                )
            y -= max(line_step, len(address_lines) * 14 + 8)
        else:
            commands.append(f"BT /F1 11 Tf 225 {y} Td ({_pdf_escape(val)}) Tj ET")
            y -= line_step

    # Reason section (multi-line wrapped)
    commands.append("0.28 0.33 0.40 rg")
    commands.append(f"BT /F2 11 Tf 75 {y} Td (Reason:) Tj ET")
    commands.append("0.08 0.10 0.14 rg")
    wrapped_reason = textwrap.wrap(str(outpass.get("reason", "")), width=52) or ["-"]
    for idx, line in enumerate(wrapped_reason[:4]):
        commands.append(f"BT /F1 11 Tf 225 {y - idx * 16} Td ({_pdf_escape(line)}) Tj ET")

    # Footer signature line
    commands.append("0.45 0.50 0.58 RG 0.7 w 360 195 m 515 195 l S")
    commands.append("0.25 0.30 0.38 rg")
    commands.append(
        f"BT /F2 10 Tf 360 180 Td ({_pdf_escape(outpass.get('approved_by_warden_name', 'Warden'))}) Tj ET"
    )
    commands.append("BT /F1 9 Tf 360 166 Td (Authorized Warden Signature) Tj ET")
    commands.append("BT /F1 9 Tf 75 166 Td (System-generated valid outpass. Present at hostel gate.) Tj ET")

    stream_data = "\n".join(commands).encode("latin-1", "replace")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n",
        (
            f"6 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
            + stream_data
            + b"\nendstream\nendobj\n"
        ),
    ]

    pdf_parts = [b"%PDF-1.4\n"]
    offsets = []
    current_offset = len(pdf_parts[0])
    for obj in objects:
        offsets.append(current_offset)
        pdf_parts.append(obj)
        current_offset += len(obj)

    xref_offset = current_offset
    xref_lines = [f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii")]
    for off in offsets:
        xref_lines.append(f"{off:010d} 00000 n \n".encode("ascii"))

    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode("ascii")

    return b"".join(pdf_parts + xref_lines + [trailer])
