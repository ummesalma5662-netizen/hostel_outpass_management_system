import os
import sqlite3
import tempfile
import unittest

from app import create_app
from db import get_db


class HostelOutpassWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.db_fd, self.db_path = tempfile.mkstemp(suffix=".db")
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE_PATH": self.db_path,
                "SECRET_KEY": "test-secret",
                "SMTP_HOST": "",
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        os.close(self.db_fd)
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def _register_warden(self, name="Dr. Ramesh", email="ramesh@hostel.edu", block="Block A"):
        return self.client.post(
            "/warden/register",
            data={
                "name": name,
                "email": email,
                "password": "WardenPass123",
                "block": block,
                "mobile_number": "9876543210",
                "address": "Faculty Quarters, Block A",
            },
            follow_redirects=True,
        )

    def _register_student(self, roll="23CS101", email="ananya@college.edu"):
        return self.client.post(
            "/student/register",
            data={
                "name": "Ananya Sharma",
                "roll_number": roll,
                "course": "B.Tech",
                "branch": "CSE",
                "year": "3rd Year",
                "section": "A",
                "email": email,
                "address": "123 Cedar Lane, Springfield",
                "parent_phone": "9123456789",
                "password": "StudentPass123",
            },
            follow_redirects=True,
        )

    def test_full_outpass_lifecycle_approve_and_reject(self):
        # 1. Register two wardens
        res = self._register_warden("Dr. Ramesh", "ramesh@hostel.edu", "Block A")
        self.assertIn(b"Warden registered successfully", res.data)
        res = self._register_warden("Ms. Kavitha", "kavitha@hostel.edu", "Block B")
        self.assertIn(b"Warden registered successfully", res.data)

        # 2. Register student & login with roll number + password
        registration_page = self.client.get("/student/register")
        self.assertIn(b"Student Address", registration_page.data)
        self.assertNotIn(b'for="student_class"', registration_page.data)
        res = self._register_student("23CS101", "ananya@college.edu")
        self.assertIn(b"Registration successful", res.data)
        with self.app.app_context():
            student = get_db().execute(
                "SELECT student_class FROM students WHERE roll_number = ?",
                ("23CS101",),
            ).fetchone()
            self.assertEqual(student["student_class"], "3rd Year - B.Tech")

        res = self.client.post(
            "/student/login",
            data={"roll_number": "23cs101", "password": "StudentPass123"},
            follow_redirects=True,
        )
        self.assertIn(b"Welcome back, Ananya Sharma", res.data)

        # 3. Edit student profile
        res = self.client.post(
            "/student/profile",
            data={
                "name": "Ananya Sharma",
                "course": "B.Tech",
                "branch": "CSE",
                "student_class": "III-B.Tech",
                "year": "3rd Year",
                "section": "B",
                "email": "ananya@college.edu",
                "address": "42 Cedar Lane, Springfield",
                "parent_phone": "9123456780",
                "new_password": "",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Profile updated successfully", res.data)

        # 4. Check registered wardens appear in Apply Outpass dropdown
        apply_page = self.client.get("/student/apply")
        self.assertIn(b"Dr. Ramesh (Block A)", apply_page.data)
        self.assertIn(b"Ms. Kavitha (Block B)", apply_page.data)

        # 5. Apply two outpasses: first to Warden 1 (to approve), second to Warden 2 (to reject)
        res = self.client.post(
            "/student/apply",
            data={
                "student_name": "Ananya Sharma",
                "roll_number": "23CS101",
                "reason": "Attending sister's wedding in hometown",
                "from_date": "2026-12-20",
                "to_date": "2026-12-23",
                "parent_phone": "9123456780",
                "warden_id": "1",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Outpass request sent to Warden Dr. Ramesh", res.data)

        res = self.client.post(
            "/student/apply",
            data={
                "student_name": "Ananya Sharma",
                "roll_number": "23CS101",
                "reason": "Weekend trip",
                "from_date": "2026-12-26",
                "to_date": "2026-12-27",
                "parent_phone": "9123456780",
                "warden_id": "2",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Outpass request sent to Warden Ms. Kavitha", res.data)
        self.client.get("/logout")

        # 6. Warden 1 logs in: sees request #1, NOT request #2, and approves #1
        res = self.client.post(
            "/warden/login",
            data={"email": "ramesh@hostel.edu", "password": "WardenPass123"},
            follow_redirects=True,
        )
        self.assertIn(b"Attending sister&#39;s wedding", res.data)
        self.assertNotIn(b"Weekend trip", res.data)

        warden_inbox = self.client.get("/warden/emails")
        self.assertIn(b"New Pending Outpass Request", warden_inbox.data)

        res = self.client.post(
            "/warden/requests/1/approve",
            data={"remarks": "Have a safe trip"},
            follow_redirects=True,
        )
        self.assertIn(b"approved &amp; generated", res.data)

        # Warden history shows approved request
        hist = self.client.get("/warden/history")
        self.assertIn(b"Approved", hist.data)
        self.client.get("/logout")

        # 7. Warden 2 logs in and rejects request #2
        self.client.post(
            "/warden/login",
            data={"email": "kavitha@hostel.edu", "password": "WardenPass123"},
            follow_redirects=True,
        )
        res = self.client.post(
            "/warden/requests/2/reject",
            data={"remarks": "Exams starting Monday"},
            follow_redirects=True,
        )
        self.assertIn(b"Denial email notification", res.data)
        self.client.get("/logout")

        # 8. Student logs in: checks official outpass, PDF download, and mail inbox
        self.client.post(
            "/student/login",
            data={"roll_number": "23CS101", "password": "StudentPass123"},
            follow_redirects=True,
        )
        dashboard = self.client.get("/student/dashboard")
        self.assertIn(b"Approved", dashboard.data)
        self.assertIn(b"Rejected", dashboard.data)
        self.assertIn(b"Rejected Requests", dashboard.data)
        self.assertIn(b"Dr. Ramesh", dashboard.data)
        self.assertIn(b"Ms. Kavitha", dashboard.data)

        outpass_html = self.client.get("/outpass/1")
        for expected in [
            b"OUTPASS",
            b"Ananya Sharma",
            b"42 Cedar Lane, Springfield",
            b"III-B.Tech",
            b"3rd Year",
            b"B.Tech",
            b"CSE",
            b"9123456780",
            b"Dr. Ramesh",
        ]:
            self.assertIn(expected, outpass_html.data)

        pdf_resp = self.client.get("/outpass/1/pdf")
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp.mimetype, "application/pdf")
        self.assertTrue(pdf_resp.data.startswith(b"%PDF-1.4"))
        self.assertIn(b"Student Address", pdf_resp.data)
        self.assertIn(b"42 Cedar Lane, Springfield", pdf_resp.data)

        inbox = self.client.get("/student/emails")
        self.assertIn(b"OUTPASS Approved", inbox.data)
        self.assertIn(b"42 Cedar Lane, Springfield", inbox.data)
        self.assertIn(b"Request Denied", inbox.data)
        self.client.get("/logout")

        # 9. Chief Warden logs in: sees both requests, history, and directory
        res = self.client.post(
            "/chief/login",
            data={"email": "chiefwarden@hostel.edu", "password": "ChiefWarden@123"},
            follow_redirects=True,
        )
        self.assertIn(b"Chief Warden Dashboard", res.data)
        self.assertIn(b"Rejected Passes", res.data)
        self.assertIn(b"Attending sister&#39;s wedding", res.data)
        self.assertIn(b"Weekend trip", res.data)

        chief_hist = self.client.get("/chief/history")
        self.assertIn(b"Dr. Ramesh", chief_hist.data)
        self.assertIn(b"OUTPASS Approved", chief_hist.data)

        directory = self.client.get("/chief/directory")
        self.assertIn(b"Ms. Kavitha", directory.data)
        self.assertIn(b"23CS101", directory.data)

    def test_authorization_and_validation_guards(self):
        self._register_warden("Dr. Ramesh", "ramesh@hostel.edu", "Block A")
        self._register_warden("Ms. Kavitha", "kavitha@hostel.edu", "Block B")
        self._register_student("23CS101", "ananya@college.edu")

        # Invalid student login
        res = self.client.post(
            "/student/login",
            data={"roll_number": "23CS101", "password": "WrongPassword"},
            follow_redirects=True,
        )
        self.assertIn(b"Invalid roll number or password", res.data)

        # Valid student login + invalid date range check
        self.client.post(
            "/student/login",
            data={"roll_number": "23CS101", "password": "StudentPass123"},
            follow_redirects=True,
        )
        res = self.client.post(
            "/student/apply",
            data={
                "student_name": "Ananya Sharma",
                "roll_number": "23CS101",
                "reason": "Home visit",
                "from_date": "2026-12-25",
                "to_date": "2026-12-20",
                "parent_phone": "9123456780",
                "warden_id": "1",
            },
            follow_redirects=True,
        )
        self.assertIn(b"cannot be later than", res.data)

        # Submit valid request to Warden 1
        self.client.post(
            "/student/apply",
            data={
                "student_name": "Ananya Sharma",
                "roll_number": "23CS101",
                "reason": "Home visit",
                "from_date": "2026-12-20",
                "to_date": "2026-12-22",
                "parent_phone": "9123456780",
                "warden_id": "1",
            },
            follow_redirects=True,
        )

        # Student cannot access warden or chief dashboard
        res = self.client.get("/warden/dashboard", follow_redirects=True)
        self.assertIn(b"not authorized", res.data)

        res = self.client.get("/chief/dashboard", follow_redirects=True)
        self.assertIn(b"not authorized", res.data)
        self.client.get("/logout")

        # Warden 2 cannot approve Warden 1's request
        self.client.post(
            "/warden/login",
            data={"email": "kavitha@hostel.edu", "password": "WardenPass123"},
            follow_redirects=True,
        )
        res = self.client.post("/warden/requests/1/approve", follow_redirects=True)
        self.assertIn(b"not found or not assigned to you", res.data)

        # Warden profile update works
        res = self.client.post(
            "/warden/profile",
            data={
                "name": "Ms. Kavitha R",
                "email": "kavitha@hostel.edu",
                "block": "Block B-New",
                "mobile_number": "9999988888",
                "address": "New Quarters",
                "new_password": "",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Warden profile updated successfully", res.data)

    def test_student_registration_requires_address(self):
        response = self.client.post(
            "/student/register",
            data={
                "name": "Ananya Sharma",
                "roll_number": "23CS101",
                "course": "B.Tech",
                "branch": "CSE",
                "student_class": "III-B.Tech",
                "year": "3rd Year",
                "section": "A",
                "email": "ananya@college.edu",
                "parent_phone": "9123456789",
                "password": "StudentPass123",
            },
            follow_redirects=True,
        )
        self.assertIn(b"All required student fields must be filled.", response.data)

    def test_existing_database_gets_address_columns(self):
        db_fd, db_path = tempfile.mkstemp(suffix=".db")
        os.close(db_fd)
        try:
            connection = sqlite3.connect(db_path)
            connection.executescript(
                """
                CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT);
                CREATE TABLE outpass_requests (id INTEGER PRIMARY KEY);
                INSERT INTO students (name) VALUES ('Existing Student');
                INSERT INTO outpass_requests DEFAULT VALUES;
                """
            )
            connection.close()

            app = create_app(
                {
                    "TESTING": True,
                    "DATABASE_PATH": db_path,
                    "SECRET_KEY": "test-secret",
                }
            )
            with app.app_context():
                db = get_db()
                student = db.execute("SELECT address FROM students WHERE id = 1").fetchone()
                outpass = db.execute(
                    "SELECT student_address FROM outpass_requests WHERE id = 1"
                ).fetchone()
                self.assertEqual(student["address"], "")
                self.assertEqual(outpass["student_address"], "")
        finally:
            if os.path.exists(db_path):
                os.remove(db_path)


if __name__ == "__main__":
    unittest.main()
