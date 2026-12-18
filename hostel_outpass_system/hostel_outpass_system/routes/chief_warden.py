"""Chief Warden dashboard, full system outpass monitoring, history, and directory."""

from flask import Blueprint, render_template, request, session

from db import get_db
from routes import login_required

chief_bp = Blueprint("chief", __name__)


@chief_bp.route("/chief/dashboard")
@login_required("chief_warden")
def dashboard():
    db = get_db()
    chief = db.execute(
        "SELECT * FROM chief_wardens WHERE id = ?", (session["user_id"],)
    ).fetchone()

    status_filter = request.args.get("status", "All")
    warden_filter = request.args.get("warden_id", "All")
    search_q = request.args.get("q", "").strip()

    query = """
        SELECT r.*, w.name AS warden_name, w.block AS warden_block, s.email AS student_email
        FROM outpass_requests r
        JOIN wardens w ON r.warden_id = w.id
        JOIN students s ON r.student_id = s.id
        WHERE 1=1
    """
    params = []

    if status_filter in ("Pending", "Approved", "Rejected"):
        query += " AND r.status = ?"
        params.append(status_filter)

    if warden_filter != "All" and warden_filter.isdigit():
        query += " AND r.warden_id = ?"
        params.append(int(warden_filter))

    if search_q:
        like_val = f"%{search_q}%"
        query += " AND (r.student_name LIKE ? OR r.roll_number LIKE ? OR r.reason LIKE ? OR w.name LIKE ?)"
        params.extend([like_val, like_val, like_val, like_val])

    query += " ORDER BY r.id DESC"
    filtered_requests = db.execute(query, params).fetchall()

    all_counts = db.execute(
        """
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END), 0) AS pending,
            COALESCE(SUM(CASE WHEN status = 'Approved' THEN 1 ELSE 0 END), 0) AS approved,
            COALESCE(SUM(CASE WHEN status = 'Rejected' THEN 1 ELSE 0 END), 0) AS rejected
        FROM outpass_requests
        """
    ).fetchone()

    warden_count = db.execute("SELECT COUNT(*) FROM wardens").fetchone()[0]
    student_count = db.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    wardens = db.execute("SELECT id, name, block FROM wardens ORDER BY name ASC").fetchall()

    return render_template(
        "chief/dashboard.html",
        chief=chief,
        requests=filtered_requests,
        stats=all_counts,
        warden_count=warden_count,
        student_count=student_count,
        wardens=wardens,
        status_filter=status_filter,
        warden_filter=warden_filter,
        search_q=search_q,
    )


@chief_bp.route("/chief/history")
@login_required("chief_warden")
def history():
    db = get_db()
    all_requests = db.execute(
        """
        SELECT r.*, w.name AS warden_name, w.block AS warden_block, s.email AS student_email
        FROM outpass_requests r
        JOIN wardens w ON r.warden_id = w.id
        JOIN students s ON r.student_id = s.id
        ORDER BY r.id DESC
        """
    ).fetchall()

    email_logs = db.execute(
        """
        SELECT e.*, r.roll_number, r.student_name
        FROM email_logs e
        JOIN outpass_requests r ON e.outpass_request_id = r.id
        ORDER BY e.id DESC
        LIMIT 50
        """
    ).fetchall()

    return render_template(
        "chief/history.html",
        requests=all_requests,
        email_logs=email_logs,
    )


@chief_bp.route("/chief/directory")
@login_required("chief_warden")
def directory():
    db = get_db()
    wardens = db.execute(
        """
        SELECT w.*,
               (SELECT COUNT(*) FROM outpass_requests r WHERE r.warden_id = w.id) AS total_requests,
               (SELECT COUNT(*) FROM outpass_requests r WHERE r.warden_id = w.id AND r.status = 'Approved') AS approved_requests
        FROM wardens w
        ORDER BY w.block ASC, w.name ASC
        """
    ).fetchall()
    students = db.execute(
        """
        SELECT s.*,
               (SELECT COUNT(*) FROM outpass_requests r WHERE r.student_id = s.id) AS total_requests
        FROM students s
        ORDER BY s.roll_number ASC
        """
    ).fetchall()

    return render_template("chief/directory.html", wardens=wardens, students=students)
