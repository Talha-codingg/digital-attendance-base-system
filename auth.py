import os
from functools import wraps
from flask import Blueprint, request, redirect, session, render_template, abort
import secrets
from werkzeug.security import check_password_hash, generate_password_hash
from db import run_query

auth_bp = Blueprint("auth", __name__)


def current_user():
    return session.get("user")


def require(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if not user:
                if request.path == "/scan":
                    session["next"] = request.full_path
                return redirect("/login")
            if user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def login_name(raw):
    """Staff type only their ID (T101); the college domain is added here, like for students.
    A value that already has an @ is kept as typed (older accounts, admin)."""
    raw = raw.strip().lower().replace(" ", "")
    if "@" in raw:
        return raw
    return raw + "@" + os.environ.get("COLLEGE_DOMAIN", "college.edu.pk")


login_required = require("admin", "teacher")  # staff only, students are blocked
admin_required = require("admin")
student_required = require("student")


def teacher_scope():
    """Instructor id to filter by, or None when the user is an admin."""
    user = current_user()
    if user and user["role"] == "teacher":
        return user["instructor_id"]
    return None


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        typed = request.form["username"].strip()
        rows = run_query(
            "SELECT user_id, password_hash, role, instructor_id, full_name, student_id "
            "FROM users WHERE username = %s OR username = %s ORDER BY (username = %s) DESC",
            (typed, login_name(typed), typed), fetch=True)
        if rows and rows[0][1] and check_password_hash(rows[0][1], request.form["password"]):
            session["user"] = {"id": rows[0][0], "role": rows[0][2], "instructor_id": rows[0][3],
                               "name": rows[0][4], "student_id": rows[0][5]}
            if rows[0][2] == "student":
                nxt = session.pop("next", "")
                return redirect(nxt if nxt.startswith("/scan?") else "/my")
            return redirect("/dashboard")
        error = "Wrong username or password"
    return render_template("login.html", error=error)


@auth_bp.route("/set-password", methods=["GET", "POST"])
def set_password():
    """Instructor whose password was cleared sets a new one with an emailed code."""
    from student import send_code  # same sender the student sign-up uses
    f, msg, step = request.form, None, 1
    eid = f.get("employee_id", "").strip().upper().replace(" ", "")
    if request.method == "POST":
        email = login_name(eid)
        row = run_query(
            "SELECT u.user_id FROM users u WHERE u.username = %s AND u.role = 'teacher' "
            "AND u.password_hash IS NULL", (email,), fetch=True)
        if not row:
            msg = "This ID is not waiting for a new password. Ask the admin."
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
                "AND expires_at > now() AND attempts < 5 RETURNING code_hash", (email,), fetch=True)
            if len(f["password"]) < 8:
                msg = "Password must be at least 8 characters."
            elif not saved or not check_password_hash(saved[0][0], f["code"].strip()):
                msg = "Wrong or expired code."
            else:
                run_query("UPDATE users SET password_hash = %s WHERE user_id = %s",
                          (generate_password_hash(f["password"]), row[0][0]))
                run_query("DELETE FROM email_codes WHERE email = %s", (email,))
                return redirect("/login")
    return render_template("set_password.html", step=step, eid=eid, msg=msg)


@auth_bp.route("/logout")
def logout():
    session.pop("user", None)
    return redirect("/login")


@auth_bp.app_errorhandler(403)
def forbidden(_e):
    return render_template("error.html", message="You do not have access to this page."), 403
