from flask import Blueprint, request, render_template
from auth import login_required, teacher_scope
from db import run_query

reports_bp = Blueprint("reports", __name__)


@reports_bp.route("/reports")
@login_required
def reports_page():
    scope = teacher_scope()
    where = "WHERE sec.instructor_id = %s" if scope else ""
    sessions = run_query(
        "SELECT s.session_id, c.course_name, sec.section_name, s.session_date "
        "FROM attendance_sessions s JOIN sections sec ON sec.section_id = s.section_id "
        "JOIN courses c ON c.course_id = sec.course_id " + where + " ORDER BY s.session_id DESC",
        (scope,) if scope else (), fetch=True)
    chosen = request.args.get("session_id", type=int)
    if chosen not in {s[0] for s in sessions}:
        chosen = sessions[0][0] if sessions else None
    present_rows, late_rows, absent_rows = [], [], []
    if chosen:
        data = run_query(
            "SELECT st.student_name, st.roll_number, st.department, ar.status, ar.scanned_at "
            "FROM attendance_sessions s JOIN enrollment e ON e.section_id = s.section_id "
            "JOIN students st ON st.student_id = e.student_id "
            "LEFT JOIN attendance_records ar "
            "ON ar.student_id = st.student_id AND ar.session_id = s.session_id "
            "WHERE s.session_id = %s ORDER BY st.roll_number", (chosen,), fetch=True)
        for d in data:
            if d[3] is None:
                absent_rows.append((d[0], d[1], d[2], "Absent", "-"))
            else:
                row = (d[0], d[1], d[2], d[3], d[4].strftime("%H:%M:%S"))
                (late_rows if "late" in str(d[3]).lower() else present_rows).append(row)
    # ---- semester -> subject -> section -> attendance and absent rate
    sec_rows = run_query(
        "SELECT sec.section_id, sec.semester, sec.section_name, c.course_id, c.course_name "
        "FROM sections sec JOIN courses c ON c.course_id = sec.course_id " + where +
        " ORDER BY sec.semester, c.course_name, sec.section_name",
        (scope,) if scope else (), fetch=True)
    semesters = sorted({str(r[1]) for r in sec_rows})
    semester = request.args.get("semester", "")
    if semester not in semesters:
        semester = ""
    in_sem = [r for r in sec_rows if str(r[1]) == semester]
    classes = sorted({r[2] for r in in_sem})
    class_name = request.args.get("class_name", "")
    if class_name not in classes:
        class_name = ""
    sem_sections = [r for r in in_sem if r[2] == class_name]
    section_id = request.args.get("section_id", type=int)
    if section_id not in {r[0] for r in sem_sections}:
        section_id = None
    # whole section: every subject of this semester + section name, per student
    subject_ids = [section_id] if section_id else [r[0] for r in sem_sections]
    rates, held, present_rate, absent_rate = [], 0, None, None
    if class_name and subject_ids:
        held = run_query(
            "SELECT COUNT(*) FROM attendance_sessions WHERE section_id = ANY(%s)",
            (subject_ids,), fetch=True)[0][0]
        data = run_query(
            "SELECT st.student_id, st.student_name, st.roll_number, COUNT(DISTINCT ar.session_id), "
            "COUNT(DISTINCT s.session_id) "
            "FROM enrollment e JOIN students st ON st.student_id = e.student_id "
            "LEFT JOIN attendance_sessions s ON s.section_id = e.section_id "
            "LEFT JOIN attendance_records ar ON ar.session_id = s.session_id "
            "AND ar.student_id = st.student_id "
            "WHERE e.section_id = ANY(%s) "
            "GROUP BY st.student_id, st.student_name, st.roll_number ORDER BY st.roll_number",
            (subject_ids,), fetch=True)
        total_came = total_possible = 0
        for sid, name, roll, came, possible in data:
            pct = round(came * 100 / possible) if possible else None
            rates.append((name, roll, came, possible - came, pct, None if pct is None else 100 - pct, sid))
            total_came += came
            total_possible += possible
        if total_possible:
            present_rate = round(total_came * 100 / total_possible)
            absent_rate = 100 - present_rate
    return render_template(
        "reports.html", semesters=semesters, semester=semester, classes=classes, class_name=class_name,
        sem_sections=sem_sections, all_sections=[list(x) for x in sec_rows],
        section_id=section_id, rates=rates, held=held, whole=bool(class_name),
        present_rate=present_rate, absent_rate=absent_rate, sessions=sessions, chosen=chosen,
        present_rows=present_rows, late_rows=late_rows, absent_rows=absent_rows,
        present_count=len(present_rows), late_count=len(late_rows), absent_count=len(absent_rows),
        total=len(present_rows) + len(late_rows) + len(absent_rows))


@reports_bp.route("/reports/student/<int:student_id>")
@login_required
def student_report(student_id):
    scope = teacher_scope()
    who = run_query("SELECT student_name, roll_number FROM students WHERE student_id = %s",
                    (student_id,), fetch=True)
    if not who:
        return render_template("error.html", message="Student not found."), 404
    rows = run_query(
        "SELECT c.course_name, sec.semester, sec.section_name, COUNT(DISTINCT s.session_id), "
        "COUNT(DISTINCT ar.session_id) "
        "FROM enrollment e JOIN sections sec ON sec.section_id = e.section_id "
        "JOIN courses c ON c.course_id = sec.course_id "
        "LEFT JOIN attendance_sessions s ON s.section_id = sec.section_id "
        "LEFT JOIN attendance_records ar ON ar.session_id = s.session_id AND ar.student_id = e.student_id "
        "WHERE e.student_id = %s " + ("AND sec.instructor_id = %s " if scope else "") +
        "GROUP BY c.course_name, sec.semester, sec.section_name ORDER BY sec.semester, c.course_name",
        (student_id, scope) if scope else (student_id,), fetch=True)
    subjects = []
    for course, sem, sec, held, came in rows:
        pct = round(came * 100 / held) if held else None
        subjects.append((course, sem, sec, came, held - came, held, pct, None if pct is None else 100 - pct))
    total_held = sum(s[5] for s in subjects)
    overall = round(sum(s[3] for s in subjects) * 100 / total_held) if total_held else None
    return render_template("student_report.html", name=who[0][0], roll=who[0][1],
                           subjects=subjects, overall=overall)
