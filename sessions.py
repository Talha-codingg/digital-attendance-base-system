import secrets
from datetime import datetime, timedelta
import psycopg2
from flask import Blueprint, request, redirect, render_template
from auth import login_required, teacher_scope
from db import run_query
from sections import can_access_section

sessions_bp = Blueprint("sessions", __name__)


def show_sessions(error=None):
    scope = teacher_scope()
    where = "WHERE sec.instructor_id = %s" if scope else ""
    params = (scope,) if scope else ()
    sections = run_query(
        "SELECT sec.section_id, c.course_name, sec.section_name, sec.semester "
        "FROM sections sec JOIN courses c ON c.course_id = sec.course_id "
        + where + " ORDER BY sec.semester DESC, c.course_name, sec.section_name", params, fetch=True)
    rows = run_query(
        "SELECT s.session_id, c.course_name, sec.section_name, s.session_date, "
        "s.qr_token, s.start_time, s.end_time, i.instructor_name, sec.room_number "
        "FROM attendance_sessions s JOIN sections sec ON sec.section_id = s.section_id "
        "JOIN courses c ON c.course_id = sec.course_id "
        "JOIN instructors i ON i.instructor_id = sec.instructor_id "
        + where + " ORDER BY s.session_id DESC", params, fetch=True)
    now = datetime.now()
    sessions = []
    for r in rows:
        running = (r[3] == now.date() and r[5] is not None and r[6] is not None
                   and r[5] <= now.time() <= r[6])
        sessions.append(tuple(r) + (running,))
    return render_template("sessions.html", sections=sections, sessions=sessions, error=error)


@sessions_bp.route("/sessions")
@login_required
def sessions_page():
    return show_sessions()


@sessions_bp.route("/sessions/start", methods=["POST"])
@login_required
def start_session():
    try:
        section_id = int(request.form["section_id"])
        minutes = int(request.form["minutes"])
    except ValueError:
        return show_sessions(error="Invalid input")
    if not can_access_section(section_id):
        return show_sessions(error="This section is not yours")
    now = datetime.now()
    end = now + timedelta(minutes=minutes)
    try:
        course = run_query("SELECT course_id FROM sections WHERE section_id = %s",
                           (section_id,), fetch=True)[0][0]
        run_query(
            "INSERT INTO attendance_sessions "
            "(course_id, section_id, session_date, qr_token, start_time, end_time) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (course, section_id, now.date(), "tok_" + secrets.token_hex(4), now.time(), end.time()))
    except psycopg2.Error as e:
        return show_sessions(error=str(e).splitlines()[0])
    return redirect("/sessions")


@sessions_bp.route("/sessions/end/<int:session_id>", methods=["POST"])
@login_required
def end_session(session_id):
    owner = run_query(
        "SELECT sec.instructor_id FROM attendance_sessions s "
        "JOIN sections sec ON sec.section_id = s.section_id WHERE s.session_id = %s",
        (session_id,), fetch=True)
    scope = teacher_scope()
    if scope is not None and (not owner or owner[0][0] != scope):
        return show_sessions(error="This session is not yours")
    try:
        run_query("UPDATE attendance_sessions SET end_time = %s WHERE session_id = %s",
                  (datetime.now().time(), session_id))
    except psycopg2.Error as e:
        return show_sessions(error=str(e).splitlines()[0])
    return redirect("/sessions")
