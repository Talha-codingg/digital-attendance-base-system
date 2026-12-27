import os, secrets, smtplib
from email.message import EmailMessage
from flask import Blueprint, request, redirect, render_template
from werkzeug.security import generate_password_hash, check_password_hash
from auth import student_required, current_user
from db import run_query

student_bp = Blueprint("student", __name__)


def send_code(email, code):
    if not os.environ.get("SMTP_HOST"):
        print("TEST ONLY, code for", email, "is", code)  # shows in the terminal
        return
    msg = EmailMessage()
    msg["From"], msg["To"] = os.environ["SMTP_USER"], email
    msg["Subject"] = "Attendance sign-up code"
    msg.set_content("Your code is %s. It expires in 10 minutes." % code)
    with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", "587"))) as s:
        s.starttls()
        s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        s.send_message(msg)


@student_bp.route("/signup", methods=["GET", "POST"])
def signup():
    f, msg, step = request.form, None, 1
    roll = f.get("roll_number", "").strip()
    if request.method == "POST":
        row = run_query(
            "SELECT st.student_id, st.student_name, u.user_id,st dot email FROM students st "
            "LEFT JOIN users u ON u.student_id = st.student_id WHERE st.roll_number = %s",
            (roll,), fetch=True)
        email = (row[0][3] if row and row[0][3] else roll.replace(" ", "") + "@" +
             os.environ.get("COLLEGE_DOMAIN", "college.edu.pk")).lower()
        if not row or row[0][2]:
            msg = "This roll number is not in the list or already has an account."
        elif "code" not in f:
            recent = run_query(
                "SELECT 1 FROM email_codes WHERE email = %s AND expires_at > now() + interval '9 minutes'",
                (email,), fetch=True)
            if not recent:
                code = "%06d" % secrets.randbelow(10**6)
                run_query(
                    "INSERT INTO email_codes VALUES (%s, %s, now() + interval '10 minutes', 0) "
                    "ON CONFLICT (email) DO UPDATE SET code_hash = EXCLUDED.code_hash, "
                    "expires_at = EXCLUDED.expires_at, attempts = 0",
                    (email, generate_password_hash(code)))
                send_code(email, code)
            step, msg = 2, "Code sent to " + email
        else:
            step = 2
            saved = run_query(
                "UPDATE email_codes SET attempts = attempts + 1 WHERE email = %s "
                "AND expires_at > now() AND attempts < 5 RETURNING code_hash",
                (email,), fetch=True)
            if len(f["password"]) < 8:
                msg = "Password must be at least 8 characters."
            elif not saved or not check_password_hash(saved[0][0], f["code"].strip()):
                msg = "Wrong or expired code."
            else:
                run_query(
                    "INSERT INTO users (username, password_hash, full_name, role, student_id) "
                    "VALUES (%s, %s, %s, 'student', %s)",
                    (email, generate_password_hash(f["password"]), row[0][1], row[0][0]))
                run_query("UPDATE students SET email = %s WHERE student_id = %s", (email, row[0][0]))
                run_query("DELETE FROM email_codes WHERE email = %s", (email,))
                return redirect("/login")
    return render_template("signup.html", step=step, roll=roll, msg=msg)


@student_bp.route("/scan")
@student_required
def scan():
    row = run_query(
        "SELECT s.qr_token, st.qr_code_hash FROM session_tokens t "
        "JOIN attendance_sessions s ON s.session_id = t.session_id "
        "JOIN enrollment e ON e.section_id = s.section_id AND e.student_id = %s "
        "JOIN students st ON st.student_id = e.student_id "
        "WHERE t.token = %s AND t.created_at > now() - interval '15 seconds'",
        (current_user()["student_id"], request.args.get("t", "")), fetch=True)
    if not row:
        result = "Rejected: code expired or you are not in this class. Scan again."
    else:
        result = run_query("SELECT mark_attendance(%s, %s)", (row[0][1], row[0][0]), fetch=True)[0][0]
    return render_template("message.html", message=result)


@student_bp.route("/my")
@student_required
def my_page():
    rows = run_query(
        "SELECT c.course_name, sec.section_name, COUNT(s.session_id), COUNT(ar.student_id), "
        "sec.section_id, e.is_cr, "
        "(SELECT r.session_id FROM session_requests r JOIN attendance_sessions x ON x.session_id = r.session_id "
        " WHERE r.student_id = e.student_id AND r.section_id = e.section_id "
        " AND x.session_date = CURRENT_DATE AND x.end_time > LOCALTIME ORDER BY r.session_id DESC LIMIT 1) "
        "FROM enrollment e JOIN sections sec ON sec.section_id = e.section_id "
        "JOIN courses c ON c.course_id = sec.course_id "
        "LEFT JOIN attendance_sessions s ON s.section_id = sec.section_id "
        "LEFT JOIN attendance_records ar ON ar.session_id = s.session_id AND ar.student_id = e.student_id "
        "WHERE e.student_id = %s GROUP BY c.course_name, sec.section_name, sec.section_id, "
        "e.is_cr, e.student_id, e.section_id",
        (current_user()["student_id"],), fetch=True)
    return render_template("my.html", rows=rows)


@student_bp.route("/cr/request/<int:section_id>", methods=["POST"])
@student_required
def cr_request(section_id):
    run_query(
        "INSERT INTO session_requests (section_id, student_id) SELECT section_id, student_id "
        "FROM enrollment e WHERE section_id = %s AND student_id = %s AND is_cr AND NOT EXISTS "
        "(SELECT 1 FROM session_requests r WHERE r.section_id = e.section_id AND r.status = 'pending' "
        "AND r.requested_at::date = CURRENT_DATE)",
        (section_id, current_user()["student_id"]))
    return render_template("message.html", message="Request sent to your teacher.")
