import secrets
from datetime import datetime, timedelta
from flask import Blueprint, request, redirect, render_template, jsonify, abort
from auth import login_required, teacher_scope, current_user
from db import run_query
from sections import can_access_section

live_bp = Blueprint("live", __name__)


def my_sections():
    scope = teacher_scope()
    return run_query(
        "SELECT sec.section_id, sec.semester, sec.section_name, c.course_name "
        "FROM sections sec JOIN courses c ON c.course_id = sec.course_id "
        + ("WHERE sec.instructor_id = %s " if scope else "")
        + "ORDER BY sec.semester, sec.section_name, c.course_name",
        (scope,) if scope else (), fetch=True)


def create_session(section_id, minutes=60):
    now = datetime.now()
    end = min(now + timedelta(minutes=minutes), now.replace(hour=23, minute=59, second=59))
    return run_query(
        "INSERT INTO attendance_sessions (course_id, section_id, session_date, qr_token, start_time, end_time) "
        "SELECT course_id, section_id, %s, %s, %s, %s FROM sections WHERE section_id = %s RETURNING session_id",
        (now.date(), "tok_" + secrets.token_hex(4), now.time(), end.time(), section_id), fetch=True)[0][0]


@live_bp.route("/start", methods=["GET", "POST"])
@login_required
def start():
    if request.method == "POST":
        section_id = request.form.get("section_id", type=int)
        if not can_access_section(section_id):
            abort(403)
        return redirect("/qr/%d" % create_session(section_id))
    pending = run_query(
        "SELECT r.request_id, st.student_name, c.course_name, sec.section_name, sec.section_id "
        "FROM session_requests r JOIN students st ON st.student_id = r.student_id "
        "JOIN sections sec ON sec.section_id = r.section_id JOIN courses c ON c.course_id = sec.course_id "
        "WHERE r.status = 'pending' AND r.requested_at::date = CURRENT_DATE", fetch=True)
    return render_template("start.html", sections=my_sections(),
                           pending=[p for p in pending if can_access_section(p[4])])


@live_bp.route("/cr/approve/<int:request_id>", methods=["POST"])
@login_required
def approve(request_id):
    row = run_query("SELECT section_id FROM session_requests WHERE request_id = %s AND status = 'pending'",
                    (request_id,), fetch=True)
    if not row or not can_access_section(row[0][0]):
        abort(403)
    run_query("UPDATE session_requests SET status = 'approved', session_id = %s WHERE request_id = %s",
              (create_session(row[0][0]), request_id))
    return redirect("/start")


def may_show(session_id):
    user = current_user()
    if not user:
        return False
    if user["role"] == "student":
        return bool(run_query(
            "SELECT 1 FROM session_requests WHERE session_id = %s AND student_id = %s AND status = 'approved'",
            (session_id, user["student_id"]), fetch=True))
    row = run_query("SELECT section_id FROM attendance_sessions WHERE session_id = %s",
                    (session_id,), fetch=True)
    return bool(row) and can_access_section(row[0][0])


@live_bp.route("/qr/<int:session_id>")
def qr_page(session_id):
    if not may_show(session_id):
        abort(403)
    return render_template("qr.html", session_id=session_id)


@live_bp.route("/qr/<int:session_id>/token")
def qr_token(session_id):
    if not may_show(session_id):
        abort(403)
    now = datetime.now()
    if not run_query("SELECT 1 FROM attendance_sessions WHERE session_id = %s "
                     "AND session_date = %s AND end_time > %s",
                     (session_id, now.date(), now.time()), fetch=True):
        return jsonify(token=None)
    token = secrets.token_urlsafe(12)
    run_query("DELETE FROM session_tokens WHERE created_at < now() - interval '1 minute'")
    run_query("INSERT INTO session_tokens (token, session_id) VALUES (%s, %s)", (token, session_id))
    return jsonify(token=token)


@live_bp.route("/attendance")
@login_required
def attendance():
    chosen = request.args.get("section_id", type=int)
    student = request.args.get("student_id", type=int)
    rows, history = [], []
    if chosen and not can_access_section(chosen):
        abort(403)
    if chosen:
        rows = run_query(
            "SELECT st.student_id, st.student_name, st.roll_number, COUNT(ar.student_id), COUNT(s.session_id), "
            "COALESCE(ROUND(100.0 * COUNT(ar.student_id) / NULLIF(COUNT(s.session_id), 0), 1), 0) "
            "FROM enrollment e JOIN students st ON st.student_id = e.student_id "
            "LEFT JOIN attendance_sessions s ON s.section_id = e.section_id "
            "LEFT JOIN attendance_records ar ON ar.session_id = s.session_id AND ar.student_id = st.student_id "
            "WHERE e.section_id = %s GROUP BY st.student_id, st.student_name, st.roll_number "
            "ORDER BY st.roll_number", (chosen,), fetch=True)
        if student:
            history = run_query(
                "SELECT s.session_date, COALESCE(ar.status::text, 'Absent') FROM attendance_sessions s "
                "JOIN enrollment e ON e.section_id = s.section_id AND e.student_id = %s "
                "LEFT JOIN attendance_records ar ON ar.session_id = s.session_id AND ar.student_id = e.student_id "
                "WHERE s.section_id = %s ORDER BY s.session_id", (student, chosen), fetch=True)
    average = round(sum(float(r[5]) for r in rows) / len(rows), 1) if rows else 0
    return render_template("attendance.html", sections=my_sections(), chosen=chosen,
                           rows=rows, average=average, history=history)
