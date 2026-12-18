"""Student dashboard, editable profile, outpass application, history, and outpass viewer."""

import sqlite3
from flask import (
    Blueprint,
    Response,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import generate_password_hash

from db import get_db
from routes import login_required
from services.pdf_service import generate_outpass_pdf
from services.email_service import send_warden_request_email

student_bp = Blueprint("student", __name__)


def _get_current_student(db):
    return db.execute(
        "SELECT * FROM students WHERE id = ?", (session["user_id"],)
    ).fetchone()


@student_bp.route("/student/dashboard")
@login_required("student")
def dashboard():
    db = get_db()
    student = _get_current_student(db)
    requests_rows = db.execute(
        """
        SELECT r.*, w.name AS warden_name, w.block AS warden_block
        FROM outpass_requests r
        JOIN wardens w ON r.warden_id = w.id
        WHERE r.student_id = ?
        ORDER BY r.id DESC
        """,
        (student["id"],),
    ).fetchall()

    stats = {
        "total": len(requests_rows),
        "pending": sum(1 for r in requests_rows if r["status"] == "Pending"),
        "approved": sum(1 for r in requests_rows if r["status"] == "Approved"),
        "rejected": sum(1 for r in requests_rows if r["status"] == "Rejected"),
    }
    unread_emails = db.execute(
        "SELECT COUNT(*) FROM email_logs WHERE student_id = ?", (student["id"],)
    ).fetchone()[0]

    return render_template(
        "student/dashboard.html",
        student=student,
        requests=requests_rows[:5],
        stats=stats,
        email_count=unread_emails,
    )


@student_bp.route("/student/profile", methods=["GET", "POST"])
@login_required("student")
def profile():
    db = get_db()
    student = _get_current_student(db)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        course = request.form.get("course", "").strip()
        branch = request.form.get("branch", "").strip()
        student_class = request.form.get("student_class", "").strip()
        year = request.form.get("year", "").strip() or "1st Year"
        section = request.form.get("section", "").strip().upper()
        email = request.form.get("email", "").strip().lower()
        address = request.form.get("address", "").strip()
        parent_phone = request.form.get("parent_phone", "").strip()
        new_password = request.form.get("new_password", "")

        if not all([name, course, branch, student_class, section, email, address]):
            flash("Please complete all required profile fields.", "danger")
            return render_template("student/profile.html", student=student)

        try:
            if new_password:
                db.execute(
                    """
                    UPDATE students
                    SET name = ?, course = ?, branch = ?, student_class = ?, year = ?,
                        section = ?, email = ?, address = ?, parent_phone = ?, password_hash = ?,
                        updated_at = datetime('now', 'localtime')
                    WHERE id = ?
                    """,
                    (
                        name,
                        course,
                        branch,
                        student_class,
                        year,
                        section,
                        email,
                        address,
                        parent_phone,
                        generate_password_hash(new_password),
                        student["id"],
                    ),
                )
            else:
                db.execute(
                    """
                    UPDATE students
                    SET name = ?, course = ?, branch = ?, student_class = ?, year = ?,
                        section = ?, email = ?, address = ?, parent_phone = ?,
                        updated_at = datetime('now', 'localtime')
                    WHERE id = ?
                    """,
                    (
                        name,
                        course,
                        branch,
                        student_class,
                        year,
                        section,
                        email,
                        address,
                        parent_phone,
                        student["id"],
                    ),
                )
            db.commit()
            session["user_name"] = name
            flash("Profile updated successfully.", "success")
            return redirect(url_for("student.profile"))
        except sqlite3.IntegrityError:
            flash("That email is already used by another student.", "danger")

    student = _get_current_student(db)
    return render_template("student/profile.html", student=student)


@student_bp.route("/student/apply", methods=["GET", "POST"])
@login_required("student")
def apply_outpass():
    db = get_db()
    student = _get_current_student(db)
    wardens = db.execute(
        "SELECT id, name, block, mobile_number, email FROM wardens ORDER BY name ASC"
    ).fetchall()

    if request.method == "POST":
        student_name = request.form.get("student_name", "").strip() or student["name"]
        roll_number = request.form.get("roll_number", "").strip().upper() or student["roll_number"]
        reason = request.form.get("reason", "").strip()
        from_date = request.form.get("from_date", "").strip()
        to_date = request.form.get("to_date", "").strip()
        parent_phone = request.form.get("parent_phone", "").strip()
        warden_id = request.form.get("warden_id", "").strip()

        if not all([student_name, roll_number, reason, from_date, to_date, parent_phone, warden_id]):
            flash("All outpass fields including selecting a warden are required.", "danger")
            return render_template(
                "student/apply_outpass.html",
                student=student,
                wardens=wardens,
                form=request.form,
            )

        if from_date > to_date:
            flash("'From Date' cannot be later than 'To Date'.", "danger")
            return render_template(
                "student/apply_outpass.html",
                student=student,
                wardens=wardens,
                form=request.form,
            )

        warden = db.execute("SELECT id, name, email FROM wardens WHERE id = ?", (warden_id,)).fetchone()
        if not warden:
            flash("Selected warden was not found.", "danger")
            return render_template(
                "student/apply_outpass.html",
                student=student,
                wardens=wardens,
                form=request.form,
            )

        db.execute(
            """
            INSERT INTO outpass_requests (
                student_id, warden_id, student_name, roll_number,
                student_address, course, branch, student_class, year, section,
                reason, from_date, to_date, parent_phone, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending')
            """,
            (
                student["id"],
                warden["id"],
                student_name,
                roll_number,
                student["address"],
                student["course"],
                student["branch"],
                student["student_class"],
                student["year"],
                student["section"],
                reason,
                from_date,
                to_date,
                parent_phone,
            ),
        )
        db.commit()
        request_row = db.execute(
            "SELECT * FROM outpass_requests WHERE id = last_insert_rowid()"
        ).fetchone()
        delivery = send_warden_request_email(dict(request_row), dict(warden))
        flash(f"Outpass request sent to Warden {warden['name']}. Warden email notification: {delivery}.", "success")

        return redirect(url_for("student.history"))

    return render_template(
        "student/apply_outpass.html",
        student=student,
        wardens=wardens,
        form={},
    )


@student_bp.route("/student/history")
@login_required("student")
def history():
    db = get_db()
    status_filter = request.args.get("status", "All")
    query = """
        SELECT r.*, w.name AS warden_name, w.block AS warden_block
        FROM outpass_requests r
        JOIN wardens w ON r.warden_id = w.id
        WHERE r.student_id = ?
    """
    params = [session["user_id"]]
    if status_filter in ("Pending", "Approved", "Rejected"):
        query += " AND r.status = ?"
        params.append(status_filter)
    query += " ORDER BY r.id DESC"

    rows = db.execute(query, params).fetchall()
    return render_template(
        "student/history.html",
        requests=rows,
        status_filter=status_filter,
    )


@student_bp.route("/student/emails")
@login_required("student")
def emails():
    db = get_db()
    logs = db.execute(
        """
        SELECT e.*, r.status AS request_status, r.outpass_code
        FROM email_logs e
        JOIN outpass_requests r ON e.outpass_request_id = r.id
        WHERE e.student_id = ?
        ORDER BY e.id DESC
        """,
        (session["user_id"],),
    ).fetchall()
    return render_template("student/emails.html", email_logs=logs)


def _fetch_authorized_outpass(request_id: int):
    db = get_db()
    row = db.execute(
        """
        SELECT r.*, w.name AS warden_name, w.block AS warden_block,
               w.mobile_number AS warden_mobile, s.email AS student_email
        FROM outpass_requests r
        JOIN wardens w ON r.warden_id = w.id
        JOIN students s ON r.student_id = s.id
        WHERE r.id = ?
        """,
        (request_id,),
    ).fetchone()
    if not row:
        return None, False

    role = session.get("role")
    user_id = session.get("user_id")
    allowed = (
        role == "chief_warden"
        or (role == "student" and row["student_id"] == user_id)
        or (role == "warden" and row["warden_id"] == user_id)
    )
    return row, allowed


@student_bp.route("/outpass/<int:request_id>")
@login_required("student", "warden", "chief_warden")
def view_outpass(request_id):
    outpass, allowed = _fetch_authorized_outpass(request_id)
    if not outpass or not allowed:
        flash("Outpass record not found or unauthorized.", "danger")
        return redirect(url_for("auth.redirect_dashboard"))

    if outpass["status"] != "Approved":
        flash("Official outpass is only generated for approved requests.", "warning")
        return redirect(url_for("auth.redirect_dashboard"))

    return render_template("outpass_view.html", outpass=outpass)


@student_bp.route("/outpass/<int:request_id>/pdf")
@login_required("student", "warden", "chief_warden")
def download_outpass_pdf(request_id):
    outpass, allowed = _fetch_authorized_outpass(request_id)
    if not outpass or not allowed or outpass["status"] != "Approved":
        flash("Approved outpass not found or unauthorized.", "danger")
        return redirect(url_for("auth.redirect_dashboard"))

    pdf_bytes = generate_outpass_pdf(dict(outpass))
    code = outpass["outpass_code"] or f"OP-{outpass['id']:04d}"
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="outpass_{code}.pdf"'},
    )
