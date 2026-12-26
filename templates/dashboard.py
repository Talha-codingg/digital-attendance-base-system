from datetime import datetime
from flask import Blueprint, render_template
from auth import login_required, teacher_scope, current_user
from db import run_query

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def dashboard_page():
    scope = teacher_scope()
    sec_where = "WHERE sec.instructor_id = %s" if scope else ""
    p = (scope,) if scope else ()
    if scope:
        total_students = run_query(
            "SELECT COUNT(DISTINCT e.student_id) FROM enrollment e "
            "JOIN sections sec ON sec.section_id = e.section_id "
            "WHERE sec.instructor_id = %s", p, fetch=True)[0][0]
        total_instructors = 1
    else:
        total_students = run_query("SELECT COUNT(*) FROM students", fetch=True)[0][0]
        total_instructors = run_query("SELECT COUNT(*) FROM instructors", fetch=True)[0][0]
    total_sections = run_query("SELECT COUNT(*) FROM sections sec " + sec_where, p, fetch=True)[0][0]
    today_sessions = run_query(
        "SELECT COUNT(*) FROM attendance_sessions s JOIN sections sec ON sec.section_id = s.section_id "
        + (sec_where + " AND " if sec_where else "WHERE ") + "s.session_date = %s",
        p + (datetime.now().date(),), fetch=True)[0][0]
    latest = run_query(
        "SELECT s.session_id, c.course_name, sec.section_name, s.qr_token, "
        "s.session_date, s.start_time, s.end_time FROM attendance_sessions s "
        "JOIN sections sec ON sec.section_id = s.section_id "
        "JOIN courses c ON c.course_id = sec.course_id "
        + sec_where + " ORDER BY s.session_id DESC LIMIT 1", p, fetch=True)
    latest_session = None
    if latest:
        sid, course, section, token, sdate, start, end = latest[0]
        now = datetime.now()
        running = sdate == now.date() and start <= now.time() <= end
        scanned = run_query("SELECT COUNT(*) FROM attendance_records WHERE session_id = %s",
                            (sid,), fetch=True)[0][0]
        latest_session = {"id": sid, "course": course + " - Section " + section,
                          "token": token, "running": running, "scanned": scanned}
    recent = run_query(
        "SELECT st.student_name, st.roll_number, ar.scanned_at, ar.status "
        "FROM attendance_records ar JOIN students st ON st.student_id = ar.student_id "
        "JOIN attendance_sessions s ON s.session_id = ar.session_id "
        "JOIN sections sec ON sec.section_id = s.section_id "
        + sec_where + " ORDER BY ar.scanned_at DESC LIMIT 5", p, fetch=True)
    semesters = sorted({str(r[0]) for r in run_query(
        "SELECT DISTINCT sec.semester FROM sections sec " + sec_where, p, fetch=True)})
    return render_template(
        "dashboard.html", semesters=semesters, user=current_user(), total_students=total_students,
        total_sections=total_sections, total_instructors=total_instructors,
        today_sessions=today_sessions, latest_session=latest_session,
        recent_rows=[(r[0], r[1], r[2].strftime("%H:%M:%S"), r[3]) for r in recent])
