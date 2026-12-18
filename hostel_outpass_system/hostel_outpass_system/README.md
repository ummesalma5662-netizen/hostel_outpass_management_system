# Hostel Outpass Management System (Python Fullstack)

A Python fullstack web application built with **Flask**, **SQLite**, **Jinja2**, and a pure-Python **PDF Outpass Generator** supporting **Student**, **Warden**, and **Chief Warden** roles.

## Features

1. **Three Role-Based Logins**
   - **Student**: Registers with `name`, `roll number`, `course`, `branch`, `year`, `section`, `address`, `email`, and `password` (and optional default parent phone). Class is derived from year and course and can be edited in the profile. Logs in with **Roll Number + Password**.
   - **Warden**: Registers with `name`, `email`, `password`, `block`, `mobile number`, and `address`. Logs in with **Email + Password**.
   - **Chief Warden**: Pre-seeded default account (plus optional registration with access code) to oversee all hostel blocks, wardens, students, and outpasses.

2. **Student Dashboard**
   - **Editable Profile**: Update name, course, branch, class, year, section, address, email, default parent phone, and password.
   - **Apply Outpass**: Form asks for Name, Roll Number, Reason, From Date, To Date, Parent Phone Number, and a **Warden dropdown** dynamically populated with all registered wardens.
   - **History & Mail Inbox**: Track request statuses (`Pending`, `Approved`, `Rejected`), read approval/denial email notifications, and view/print/download approved PDF outpasses.

3. **Warden Dashboard**
   - Receives outpass requests submitted specifically to that warden.
   - **Approve** or **Reject** requests with optional remarks.
   - On **Approve**: Automatically generates the **OUTPASS** (with `Date`, `Name`, `Student Address`, `Class`, `Year`, `Section`, `Branch`, `Course`, `Reason`, `From`, `To`, `Parent's Number`, and `Approved By` Warden Name), sends an approval email with the generated outpass (and PDF attachment when SMTP is configured), and logs it in the student's Mail Inbox.
   - On **Reject**: Sends a **Request Denied** email notification to the student.
   - Includes Warden **History** and editable **Profile**.

4. **Chief Warden Dashboard**
   - Displays all outpass requests and generated outpasses across all wardens and students, with filters by status, warden, and search query.
   - Full system-wide **History**, **Email Audit Log**, and **Wardens & Students Directory**.

## Quick Start

```bash
cd hostel_outpass_system
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
python app.py
```

Then open: `http://127.0.0.1:5000`

## Default Chief Warden Credentials

- **Email**: `chiefwarden@hostel.edu`
- **Password**: `ChiefWarden@123`
- **Chief Warden Registration Access Code** (optional): `CHIEF2026`

## Configuring Real SMTP Email (Optional)

Copy `.env.example` to `.env` and configure your SMTP server (for example, Gmail with an App Password):

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_USE_TLS=true
MAIL_FROM=your-email@gmail.com
```

If `SMTP_HOST` is left blank, emails and generated outpasses are still created and archived in the built-in **Student Mail Inbox** and **Chief Warden Email Audit Log** so you can test the entire workflow offline.

## Running Tests

```bash
python -m unittest discover -s tests -v
```
