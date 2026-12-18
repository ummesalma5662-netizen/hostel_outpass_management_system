"""Authentication routes for Student, Warden, and Chief Warden."""

import sqlite3
from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db

auth_bp = Blueprint("auth", __name__)


def _set_session(role: str, user_id: int, name: str):
    session.clear()
    session["role"] = role
    session["user_id"] = user_id
    session["user_name"] = name


@auth_bp.route("/")
def index():
    return render_template("index.html")


@auth_bp.route("/dashboard")
def redirect_dashboard():
    role = session.get("role")
    if role == "student":
        return redirect(url_for("student.dashboard"))
    if role == "warden":
        return redirect(url_for("warden.dashboard"))
    if role == "chief_warden":
        return redirect(url_for("chief.dashboard"))
    return redirect(url_for("auth.index"))


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.index"))


# ---------------------------------------------------------------------------
# Student Register & Login (login using Roll Number + Password)
# ---------------------------------------------------------------------------
@auth_bp.route("/student/register", methods=["GET", "POST"])
def student_register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        roll_number = request.form.get("roll_number", "").strip().upper()
        course = request.form.get("course", "").strip()
        branch = request.form.get("branch", "").strip()
        year = request.form.get("year", "").strip() or "1st Year"
        student_class = request.form.get("student_class", "").strip() or f"{year} - {course}"
        section = request.form.get("section", "").strip().upper()
        email = request.form.get("email", "").strip().lower()
        address = request.form.get("address", "").strip()
        parent_phone = request.form.get("parent_phone", "").strip()
        password = request.form.get("password", "")

        if not all(
            [name, roll_number, course, branch, section, email, address, password]
        ):
            flash("All required student fields must be filled.", "danger")
            return render_template("auth/student_register.html", form=request.form)

        db = get_db()
        try:
            db.execute(
                """
                INSERT INTO students (
                    name, roll_number, course, branch, student_class,
                    year, section, email, password_hash, address, parent_phone
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    roll_number,
                    course,
                    branch,
                    student_class,
                    year,
                    section,
                    email,
                    generate_password_hash(password),
                    address,
                    parent_phone,
                ),
            )
            db.commit()
        except sqlite3.IntegrityError:
            flash("Roll number or email is already registered.", "danger")
            return render_template("auth/student_register.html", form=request.form)

        flash("Registration successful! Please log in with your Roll Number and Password.", "success")
        return redirect(url_for("auth.student_login"))

    return render_template("auth/student_register.html", form={})


@auth_bp.route("/student/login", methods=["GET", "POST"])
def student_login():
    if request.method == "POST":
        roll_number = request.form.get("roll_number", "").strip().upper()
        password = request.form.get("password", "")

        db = get_db()
        student = db.execute(
            "SELECT * FROM students WHERE roll_number = ?", (roll_number,)
        ).fetchone()

        if student and check_password_hash(student["password_hash"], password):
            _set_session("student", student["id"], student["name"])
            flash(f"Welcome back, {student['name']}!", "success")
            return redirect(url_for("student.dashboard"))

        flash("Invalid roll number or password.", "danger")
    return render_template("auth/student_login.html")


# ---------------------------------------------------------------------------
# Warden Register & Login (register with Name, Email, Password, Block, Mobile, Address)
# ---------------------------------------------------------------------------
@auth_bp.route("/warden/register", methods=["GET", "POST"])
def warden_register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        block = request.form.get("block", "").strip()
        mobile_number = request.form.get("mobile_number", "").strip()
        address = request.form.get("address", "").strip()

        if not all([name, email, password, block, mobile_number, address]):
            flash("All warden registration fields are required.", "danger")
            return render_template("auth/warden_register.html", form=request.form)

        db = get_db()
        try:
            db.execute(
                """
                INSERT INTO wardens (name, email, password_hash, block, mobile_number, address)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (name, email, generate_password_hash(password), block, mobile_number, address),
            )
            db.commit()
        except sqlite3.IntegrityError:
            flash("A warden with that email is already registered.", "danger")
            return render_template("auth/warden_register.html", form=request.form)

        flash("Warden registered successfully! You can now log in.", "success")
        return redirect(url_for("auth.warden_login"))

    return render_template("auth/warden_register.html", form={})


@auth_bp.route("/warden/login", methods=["GET", "POST"])
def warden_login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()
        warden = db.execute("SELECT * FROM wardens WHERE email = ?", (email,)).fetchone()

        if warden and check_password_hash(warden["password_hash"], password):
            _set_session("warden", warden["id"], warden["name"])
            flash(f"Welcome, Warden {warden['name']} ({warden['block']})!", "success")
            return redirect(url_for("warden.dashboard"))

        flash("Invalid warden email or password.", "danger")
    return render_template("auth/warden_login.html")


# ---------------------------------------------------------------------------
# Chief Warden Login & Registration
# ---------------------------------------------------------------------------
@auth_bp.route("/chief/login", methods=["GET", "POST"])
def chief_login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()
        chief = db.execute(
            "SELECT * FROM chief_wardens WHERE email = ?", (email,)
        ).fetchone()

        if chief and check_password_hash(chief["password_hash"], password):
            _set_session("chief_warden", chief["id"], chief["name"])
            flash(f"Welcome, {chief['name']}!", "success")
            return redirect(url_for("chief.dashboard"))

        flash("Invalid Chief Warden email or password.", "danger")
    return render_template("auth/chief_login.html")


@auth_bp.route("/chief/register", methods=["GET", "POST"])
def chief_register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        mobile_number = request.form.get("mobile_number", "").strip()
        password = request.form.get("password", "")
        access_code = request.form.get("access_code", "").strip()

        if access_code != current_app.config["CHIEF_WARDEN_ACCESS_CODE"]:
            flash("Invalid Chief Warden access code.", "danger")
            return render_template("auth/chief_register.html", form=request.form)

        if not all([name, email, password]):
            flash("Name, email, and password are required.", "danger")
            return render_template("auth/chief_register.html", form=request.form)

        db = get_db()
        try:
            db.execute(
                """
                INSERT INTO chief_wardens (name, email, password_hash, mobile_number)
                VALUES (?, ?, ?, ?)
                """,
                (name, email, generate_password_hash(password), mobile_number),
            )
            db.commit()
        except sqlite3.IntegrityError:
            flash("A Chief Warden with that email already exists.", "danger")
            return render_template("auth/chief_register.html", form=request.form)

        flash("Chief Warden account created. Please sign in.", "success")
        return redirect(url_for("auth.chief_login"))

    return render_template("auth/chief_register.html", form={})
