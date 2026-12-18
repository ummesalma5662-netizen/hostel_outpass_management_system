"""Warden dashboard, approval/rejection workflow, history, and profile management."""

import sqlite3
from datetime import datetime
from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

from db import get_db
from routes import login_required
from services.email_service import send_outpass_decision_email

warden_bp = Blueprint("warden", __name__)


def _get_current_warden(db):
    return db.execute(
        "SELECT * FROM wardens WHERE id = ?", (session["user_id"],)
    ).fetchone()


def _process_decision(db, warden, req_row, action, remarks):
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if action == "approve":
        outpass_code = f"OP-{datetime.now().strftime('%Y')}-{req_row['id']:04d}"
        db.execute(
            """
            UPDATE outpass_requests
            SET status = 'Approved',
                outpass_code = ?,
                warden_remarks = ?,
                approved_by_warden_name = ?,
                decision_at = ?
            WHERE id = ?
            """,
            (outpass_code, remarks, warden["name"], now_str, req_row["id"]),
        )
    else:
        db.execute(
            """
            UPDATE outpass_requests
            SET status = 'Rejected',
                warden_remarks = ?,
                approved_by_warden_name = ?,
                decision_at = ?
            WHERE id = ?
            """,
            (remarks, warden["name"], now_str, req_row["id"]),
        )
    db.commit()

    updated_row = db.execute(
        "SELECT * FROM outpass_requests WHERE id = ?", (req_row["id"],)
    ).fetchone()
    delivery = send_outpass_decision_email(
        dict(updated_row), req_row["student_email"], warden["name"]
    )
    return updated_row, delivery


@warden_bp.route("/warden/dashboard")
@login_required("warden")
def dashboard():
    db = get_db()
    warden = _get_current_warden(db)

    all_requests = db.execute(
        """
        SELECT r.*, s.email AS student_email
        FROM outpass_requests r
        JOIN students s ON r.student_id = s.id
        WHERE r.warden_id = ?
        ORDER BY r.id DESC
        """,
        (warden["id"],),
    ).fetchall()

    pending_requests = [r for r in all_requests if r["status"] == "Pending"]
    stats = {
        "total": len(all_requests),
        "pending": len(pending_requests),
        "approved": sum(1 for r in all_requests if r["status"] == "Approved"),
        "rejected": sum(1 for r in all_requests if r["status"] == "Rejected"),
    }

    return render_template(
        "warden/dashboard.html",
        warden=warden,
        pending_requests=pending_requests,
        stats=stats,
    )


@warden_bp.route("/warden/requests/<int:request_id>/<action>", methods=["POST"])
@login_required("warden")
def decide_request(request_id, action):
    if action not in ("approve", "reject"):
        flash("Invalid action.", "danger")
        return redirect(url_for("warden.dashboard"))

    db = get_db()
    warden = _get_current_warden(db)
    req_row = db.execute(
        """
        SELECT r.*, s.email AS student_email
        FROM outpass_requests r
        JOIN students s ON r.student_id = s.id
        WHERE r.id = ? AND r.warden_id = ?
        """,
        (request_id, warden["id"]),
    ).fetchone()

    if not req_row:
        flash("Outpass request not found or not assigned to you.", "danger")
        return redirect(url_for("warden.dashboard"))

    if req_row["status"] != "Pending":
        flash("This outpass request has already been processed.", "warning")
        return redirect(url_for("warden.dashboard"))

    remarks = request.form.get("remarks", "").strip()

    updated_row, delivery = _process_decision(db, warden, req_row, action, remarks)

    if action == "approve":
        flash(
            f"Outpass {updated_row['outpass_code']} approved & generated! Email notification: {delivery}.",
            "success",
        )
    else:
        flash(
            f"Outpass request rejected. Denial email notification: {delivery}.",
            "info",
        )
    return redirect(url_for("warden.dashboard"))


@warden_bp.route("/warden/history")
@login_required("warden")
def history():
    db = get_db()
    status_filter = request.args.get("status", "All")
    query = """
        SELECT r.*, s.email AS student_email
        FROM outpass_requests r
        JOIN students s ON r.student_id = s.id
        WHERE r.warden_id = ?
    """
    params = [session["user_id"]]
    if status_filter in ("Pending", "Approved", "Rejected"):
        query += " AND r.status = ?"
        params.append(status_filter)
    query += " ORDER BY r.id DESC"

    rows = db.execute(query, params).fetchall()
    return render_template(
        "warden/history.html",
        requests=rows,
        status_filter=status_filter,
    )


@warden_bp.route("/warden/profile", methods=["GET", "POST"])
@login_required("warden")
def profile():
    db = get_db()
    warden = _get_current_warden(db)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        block = request.form.get("block", "").strip()
        mobile_number = request.form.get("mobile_number", "").strip()
        address = request.form.get("address", "").strip()
        new_password = request.form.get("new_password", "")

        if not all([name, email, block, mobile_number, address]):
            flash("All profile fields are required.", "danger")
            return render_template("warden/profile.html", warden=warden)

        try:
            if new_password:
                db.execute(
                    """
                    UPDATE wardens
                    SET name = ?, email = ?, block = ?, mobile_number = ?, address = ?, password_hash = ?
                    WHERE id = ?
                    """,
                    (
                        name,
                        email,
                        block,
                        mobile_number,
                        address,
                        generate_password_hash(new_password),
                        warden["id"],
                    ),
                )
            else:
                db.execute(
                    """
                    UPDATE wardens
                    SET name = ?, email = ?, block = ?, mobile_number = ?, address = ?
                    WHERE id = ?
                    """,
                    (name, email, block, mobile_number, address, warden["id"]),
                )
            db.commit()
            session["user_name"] = name
            flash("Warden profile updated successfully.", "success")
            return redirect(url_for("warden.profile"))
        except sqlite3.IntegrityError:
            flash("That email is already registered to another warden.", "danger")

    warden = _get_current_warden(db)
    return render_template("warden/profile.html", warden=warden)


@warden_bp.route("/warden/emails")
@login_required("warden")
def emails():
    db = get_db()
    logs = db.execute(
        """
        SELECT e.*, r.status AS request_status, r.student_name, r.roll_number
        FROM warden_email_logs e
        JOIN outpass_requests r ON e.outpass_request_id = r.id
        WHERE e.warden_id = ?
        ORDER BY e.id DESC
        """,
        (session["user_id"],),
    ).fetchall()
    return render_template("warden/emails.html", email_logs=logs)


@warden_bp.route("/warden/email-decision/<token>/<action>", methods=["GET", "POST"])
def email_decision(token, action):
    if action not in ("approve", "reject"):
        flash("Invalid decision action.", "danger")
        return redirect(url_for("auth.index"))

    serializer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="warden-outpass-request")
    try:
        payload = serializer.loads(token, max_age=7 * 24 * 60 * 60)
        request_id = int(payload["request_id"])
        warden_id = int(payload["warden_id"])
    except (BadSignature, SignatureExpired, KeyError, TypeError, ValueError):
        flash("This email decision link is invalid or has expired.", "danger")
        return redirect(url_for("auth.index"))

    db = get_db()
    req_row = db.execute(
        """
        SELECT r.*, s.email AS student_email
        FROM outpass_requests r
        JOIN students s ON r.student_id = s.id
        WHERE r.id = ? AND r.warden_id = ?
        """,
        (request_id, warden_id),
    ).fetchone()
    warden = db.execute("SELECT * FROM wardens WHERE id = ?", (warden_id,)).fetchone()

    if not req_row or not warden:
        flash("The outpass request or warden could not be found.", "danger")
        return redirect(url_for("auth.index"))

    if req_row["status"] != "Pending":
        flash("This outpass request has already been processed.", "warning")
        return redirect(url_for("warden.dashboard") if session.get("role") == "warden" else url_for("auth.index"))

    if request.method == "GET":
        return render_template(
            "warden/email_decision.html",
            request=req_row,
            warden=warden,
            action=action,
            token=token,
        )

    remarks = request.form.get("remarks", "").strip()
    updated_row, delivery = _process_decision(db, warden, req_row, action, remarks)

    if action == "approve":
        flash(
            f"Outpass {updated_row['outpass_code']} approved & generated! Email notification: {delivery}.",
            "success",
        )
    else:
        flash(f"Outpass request rejected. Denial email notification: {delivery}.", "info")

    if session.get("role") == "warden" and session.get("user_id") == warden_id:
        return redirect(url_for("warden.dashboard"))
    return redirect(url_for("auth.index"))
