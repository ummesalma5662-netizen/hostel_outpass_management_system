"""Email notification service with SMTP delivery and in-app email_logs persistence."""

from __future__ import annotations

from email.message import EmailMessage
from html import escape
import smtplib
from flask import current_app, url_for
from itsdangerous import URLSafeTimedSerializer

from db import get_db
from services.pdf_service import generate_outpass_pdf


def _build_approved_email(outpass: dict) -> tuple[str, str, str]:
    """Return (subject, body_text, body_html) for an approved outpass."""
    code = outpass.get("outpass_code") or f"OP-{outpass.get('id', 0):04d}"
    issue_date = (outpass.get("decision_at") or outpass.get("applied_at") or "")[:10]
    warden_name = outpass.get("approved_by_warden_name", "")

    subject = f"OUTPASS Approved ({code}) - Hostel Outpass Management System"

    body_text = (
        f"Hello {outpass['student_name']},\n\n"
        f"Your hostel outpass request has been APPROVED by {warden_name}.\n"
        f"Below is your automatically generated OUTPASS:\n\n"
        f"==============================\n"
        f"           OUTPASS            \n"
        f"==============================\n"
        f"Outpass No.     : {code}\n"
        f"Date            : {issue_date}\n"
        f"Name            : {outpass['student_name']}\n"
        f"Roll Number     : {outpass['roll_number']}\n"
        f"Student Address : {outpass.get('student_address') or 'Not provided'}\n"
        f"Class           : {outpass['student_class']}\n"
        f"Year            : {outpass['year']}\n"
        f"Section         : {outpass['section']}\n"
        f"Branch          : {outpass['branch']}\n"
        f"Course          : {outpass['course']}\n"
        f"Reason          : {outpass['reason']}\n"
        f"From            : {outpass['from_date']}\n"
        f"To              : {outpass['to_date']}\n"
        f"Parent's Number : {outpass['parent_phone']}\n"
        f"Approved By     : {warden_name}\n"
        f"==============================\n"
    )

    body_html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 640px; margin: 0 auto; color: #1f2937;">
      <p>Hello <strong>{escape(outpass['student_name'])}</strong>,</p>
      <p>Your hostel outpass request has been <strong style="color:#15803d;">APPROVED</strong>.
      Your automatically generated outpass is below (and attached as PDF):</p>
      <div style="border: 2px solid #6d28d9; border-radius: 8px; overflow: hidden; margin-top: 16px;">
        <div style="background: #6d28d9; color: #ffffff; padding: 14px 20px; text-align: center;">
          <h2 style="margin: 0; letter-spacing: 2px;">OUTPASS</h2>
          <div style="font-size: 12px; opacity: 0.9;">Hostel Outpass Management System</div>
        </div>
        <table style="width: 100%; border-collapse: collapse; font-size: 14px;">
          <tr><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;font-weight:bold;width:38%;">Outpass No.</td><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;">{escape(code)}</td></tr>
          <tr><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;font-weight:bold;">Date</td><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;">{escape(issue_date)}</td></tr>
          <tr><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;font-weight:bold;">Name</td><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;">{escape(outpass['student_name'])}</td></tr>
          <tr><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;font-weight:bold;">Roll Number</td><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;">{escape(outpass['roll_number'])}</td></tr>
          <tr><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;font-weight:bold;">Student Address</td><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;white-space:pre-wrap;">{escape(outpass.get('student_address') or 'Not provided')}</td></tr>
          <tr><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;font-weight:bold;">Class</td><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;">{escape(outpass['student_class'])}</td></tr>
          <tr><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;font-weight:bold;">Year</td><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;">{escape(outpass['year'])}</td></tr>
          <tr><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;font-weight:bold;">Section</td><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;">{escape(outpass['section'])}</td></tr>
          <tr><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;font-weight:bold;">Branch</td><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;">{escape(outpass['branch'])}</td></tr>
          <tr><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;font-weight:bold;">Course</td><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;">{escape(outpass['course'])}</td></tr>
          <tr><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;font-weight:bold;">Reason</td><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;">{escape(outpass['reason'])}</td></tr>
          <tr><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;font-weight:bold;">From</td><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;">{escape(outpass['from_date'])}</td></tr>
          <tr><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;font-weight:bold;">To</td><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;">{escape(outpass['to_date'])}</td></tr>
          <tr><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;font-weight:bold;">Parent's Number</td><td style="padding:8px 14px;border-bottom:1px solid #e5e7eb;">{escape(outpass['parent_phone'])}</td></tr>
          <tr><td style="padding:8px 14px;font-weight:bold;">Approved By</td><td style="padding:8px 14px;">{escape(warden_name)}</td></tr>
        </table>
      </div>
    </div>
    """
    return subject, body_text, body_html


def _build_rejected_email(outpass: dict, warden_name: str) -> tuple[str, str, str]:
    """Return (subject, body_text, body_html) for a denied outpass request."""
    remarks = outpass.get("warden_remarks") or "No additional remarks provided."
    subject = "Outpass Request Denied - Hostel Outpass Management System"

    body_text = (
        f"Hello {outpass['student_name']},\n\n"
        f"Your hostel outpass request ({outpass['from_date']} to {outpass['to_date']}) "
        f"has been REQUEST DENIED by Warden {warden_name}.\n\n"
        f"Reason applied: {outpass['reason']}\n"
        f"Warden remarks: {remarks}\n"
    )

    body_html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; color: #1f2937;">
      <p>Hello <strong>{escape(outpass['student_name'])}</strong>,</p>
      <div style="border: 1px solid #fecaca; background: #fef2f2; padding: 16px; border-radius: 8px;">
        <h3 style="margin-top: 0; color: #b91c1c;">Request Denied</h3>
        <p>Your hostel outpass request from <strong>{escape(outpass['from_date'])}</strong> to
        <strong>{escape(outpass['to_date'])}</strong> was denied by Warden
        <strong>{escape(warden_name)}</strong>.</p>
        <p><strong>Applied Reason:</strong> {escape(outpass['reason'])}</p>
        <p><strong>Warden Remarks:</strong> {escape(remarks)}</p>
      </div>
    </div>
    """
    return subject, body_text, body_html


def send_outpass_decision_email(outpass: dict, recipient_email: str, warden_name: str) -> str:
    """
    Send approval (with generated outpass) or denial email to the student.
    Always stores a copy in `email_logs` and returns the delivery status label.
    """
    is_approved = outpass["status"] == "Approved"
    if is_approved:
        subject, body_text, body_html = _build_approved_email(outpass)
    else:
        subject, body_text, body_html = _build_rejected_email(outpass, warden_name)

    smtp_host = current_app.config.get("SMTP_HOST", "").strip()
    delivery_status = "Logged (SMTP not configured)"
    error_message = ""

    if smtp_host:
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = current_app.config["MAIL_FROM"]
            msg["To"] = recipient_email
            msg.set_content(body_text)
            msg.add_alternative(body_html, subtype="html")

            if is_approved:
                pdf_bytes = generate_outpass_pdf(outpass)
                code = outpass.get("outpass_code") or f"OP-{outpass.get('id', 0):04d}"
                msg.add_attachment(
                    pdf_bytes,
                    maintype="application",
                    subtype="pdf",
                    filename=f"outpass_{code}.pdf",
                )

            with smtplib.SMTP(smtp_host, current_app.config["SMTP_PORT"], timeout=10) as server:
                if current_app.config.get("SMTP_USE_TLS", True):
                    server.starttls()
                smtp_user = current_app.config.get("SMTP_USER", "")
                smtp_pass = current_app.config.get("SMTP_PASSWORD", "")
                if smtp_user and smtp_pass:
                    server.login(smtp_user, smtp_pass)
                server.send_message(msg)
            delivery_status = "Sent via SMTP"
        except Exception as exc:  # pragma: no cover - network dependent
            delivery_status = "SMTP Failed (Logged locally)"
            error_message = str(exc)

    db = get_db()
    db.execute(
        """
        INSERT INTO email_logs (
            outpass_request_id, student_id, recipient_email,
            subject, body_text, body_html, delivery_status, error_message
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            outpass["id"],
            outpass["student_id"],
            recipient_email,
            subject,
            body_text,
            body_html,
            delivery_status,
            error_message,
        ),
    )
    db.commit()
    return delivery_status


def send_warden_request_email(outpass: dict, warden: dict) -> str:
    """Email a warden about a student's pending outpass and archive a copy."""
    code = f"Request #{outpass['id']}"
    subject = f"New Outpass Request - {outpass['student_name']} ({outpass['roll_number']})"

    serializer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="warden-outpass-request")
    token = serializer.dumps({"request_id": outpass["id"], "warden_id": warden["id"]})
    approve_url = url_for("warden.email_decision", token=token, action="approve", _external=True)
    reject_url = url_for("warden.email_decision", token=token, action="reject", _external=True)

    body_text = (
        f"Hello {warden['name']},\n\n"
        f"A new hostel outpass request has been submitted and assigned to you.\n\n"
        f"Request: {code}\n"
        f"Student: {outpass['student_name']}\n"
        f"Roll Number: {outpass['roll_number']}\n"
        f"Course / Branch: {outpass['course']} / {outpass['branch']}\n"
        f"Class / Year / Section: {outpass['student_class']} / {outpass['year']} / {outpass['section']}\n"
        f"Reason: {outpass['reason']}\n"
        f"From: {outpass['from_date']}\n"
        f"To: {outpass['to_date']}\n"
        f"Parent's Number: {outpass['parent_phone']}\n"
        f"Status: Pending\n\n"
        f"Please sign in to your Warden Dashboard to approve or reject the request.\n"
        f"Approve: {approve_url}\n"
        f"Reject: {reject_url}\n"
    )

    body_html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 640px; margin: 0 auto; color: #1f2937;">
      <p>Hello <strong>{escape(warden['name'])}</strong>,</p>
      <div style="border: 1px solid #fde68a; background: #fffbeb; padding: 16px; border-radius: 8px;">
        <h3 style="margin-top: 0; color: #92400e;">New Pending Outpass Request</h3>
        <p><strong>Student:</strong> {escape(outpass['student_name'])}</p>
        <p><strong>Roll Number:</strong> {escape(outpass['roll_number'])}</p>
        <p><strong>Course / Branch:</strong> {escape(outpass['course'])} / {escape(outpass['branch'])}</p>
        <p><strong>Class / Year / Section:</strong> {escape(outpass['student_class'])} / {escape(outpass['year'])} / {escape(outpass['section'])}</p>
        <p><strong>Reason:</strong> {escape(outpass['reason'])}</p>
        <p><strong>From:</strong> {escape(outpass['from_date'])}</p>
        <p><strong>To:</strong> {escape(outpass['to_date'])}</p>
        <p><strong>Parent's Number:</strong> {escape(outpass['parent_phone'])}</p>
        <p><strong>Status:</strong> Pending</p>
      </div>
      <p>Please sign in to the Warden Dashboard to approve or reject this request.</p>
      <p>
        Or click here to <a href="{escape(approve_url)}">approve</a> /
        <a href="{escape(reject_url)}">reject</a> the request.
      </p>
    </div>
    """

    smtp_host = current_app.config.get("SMTP_HOST", "").strip()
    delivery_status = "Logged (SMTP not configured)"
    error_message = ""

    if smtp_host:
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = current_app.config["MAIL_FROM"]
            msg["To"] = warden["email"]
            msg.set_content(body_text)
            msg.add_alternative(body_html, subtype="html")

            with smtplib.SMTP(smtp_host, current_app.config["SMTP_PORT"], timeout=10) as server:
                if current_app.config.get("SMTP_USE_TLS", True):
                    server.starttls()
                smtp_user = current_app.config.get("SMTP_USER", "")
                smtp_pass = current_app.config.get("SMTP_PASSWORD", "")
                if smtp_user and smtp_pass:
                    server.login(smtp_user, smtp_pass)
                server.send_message(msg)
            delivery_status = "Sent via SMTP"
        except Exception as exc:
            delivery_status = "SMTP Failed (Logged locally)"
            error_message = str(exc)

    db = get_db()
    db.execute(
        """
        INSERT INTO warden_email_logs (
            outpass_request_id, warden_id, recipient_email,
            subject, body_text, body_html, delivery_status, error_message
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            outpass["id"],
            warden["id"],
            warden["email"],
            subject,
            body_text,
            body_html,
            delivery_status,
            error_message,
        ),
    )
    db.commit()
    return delivery_status
