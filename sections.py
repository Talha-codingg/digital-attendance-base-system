import psycopg2
from flask import Blueprint, request, redirect, render_template
from auth import login_required, admin_required, teacher_scope
from db import run_query

sections_bp = Blueprint("sections", __name__)


def show_sections(error=None):
    scope = teacher_scope()
    where = "WHERE sec.instructor_id = %s" if scope else ""
    sections = run_query(
        "SELECT sec.section_id, c.course_name, sec.section_name, sec.semester, "
        "i.instructor_name, sec.room_number, "
        "(SELECT COUNT(*) FROM enrollment e WHERE e.section_id = sec.section_id) "
        "FROM sections sec JOIN courses c ON c.course_id = sec.course_id "
        "JOIN instructors i ON i.instructor_id = sec.instructor_id "
        + where + " ORDER BY sec.semester DESC, c.course_name, sec.section_name",
        (scope,) if scope else (), fetch=True)
    courses = run_query("SELECT course_id, course_name FROM courses ORDER BY course_name", fetch=True)
    instructors = run_query(
        "SELECT instructor_id, instructor_name FROM instructors ORDER BY instructor_name", fetch=True)
    return render_template("sections.html", sections=sections, courses=courses,
                           instructors=instructors, error=error)


@sections_bp.route("/sections")
@login_required
def sections_page():
    return show_sections()


@sections_bp.route("/sections/add", methods=["POST"])
@admin_required
def add_section():
    try:
        room = request.form["room_number"].strip()
        run_query(
            "INSERT INTO sections (course_id, instructor_id, section_name, semester, room_number) "
            "VALUES (%s, %s, %s, %s, %s)",
            (int(request.form["course_id"]), int(request.form["instructor_id"]),
             request.form["section_name"].strip(), request.form["semester"].strip(), room or None))
    except (psycopg2.Error, ValueError) as e:
        return show_sections(error=str(e).splitlines()[0])
    return redirect("/sections")


@sections_bp.route("/sections/delete/<int:section_id>", methods=["POST"])
@admin_required
def delete_section(section_id):
    try:
        run_query("DELETE FROM sections WHERE section_id = %s", (section_id,))
    except psycopg2.Error as e:
        return show_sections(error=str(e).splitlines()[0])
    return redirect("/sections")


def can_access_section(section_id):
    scope = teacher_scope()
    if scope is None:
        return True
    return bool(run_query("SELECT 1 FROM sections WHERE section_id = %s AND instructor_id = %s",
                          (section_id, scope), fetch=True))


def not_yours():
    return render_template("error.html", message="This section is not yours."), 403


@sections_bp.route("/sections/<int:section_id>")
@login_required
def section_detail(section_id, error=None):
    if not can_access_section(section_id):
        return not_yours()
    info = run_query(
        "SELECT sec.section_id, c.course_name, sec.section_name, sec.semester "
        "FROM sections sec JOIN courses c ON c.course_id = sec.course_id "
        "WHERE sec.section_id = %s", (section_id,), fetch=True)
    if not info:
        return render_template("error.html", message="Section not found."), 404
    enrolled = run_query(
        "SELECT st.student_id, st.student_name, st.roll_number, st.department "
        "FROM enrollment e JOIN students st ON st.student_id = e.student_id "
        "WHERE e.section_id = %s ORDER BY st.roll_number", (section_id,), fetch=True)
    available = run_query(
        "SELECT student_id, student_name, roll_number, semester FROM students "
        "WHERE student_id NOT IN (SELECT student_id FROM enrollment WHERE section_id = %s) "
        "ORDER BY roll_number", (section_id,), fetch=True)
    same_semester = run_query(
        "SELECT COUNT(*) FROM students st WHERE st.semester = %s "
        "AND st.student_id NOT IN (SELECT student_id FROM enrollment WHERE section_id = %s)",
        (info[0][3], section_id), fetch=True)[0][0]
    return render_template("section_detail.html", info=info[0], enrolled=enrolled,
                           available=available, same_semester=same_semester, error=error)


@sections_bp.route("/sections/<int:section_id>/enroll", methods=["POST"])
@login_required
def enroll(section_id):
    if not can_access_section(section_id):
        return not_yours()
    try:
        for sid in request.form.getlist("student_id"):
            run_query("INSERT INTO enrollment (student_id, section_id) VALUES (%s, %s) "
                      "ON CONFLICT DO NOTHING", (int(sid), section_id))
    except (psycopg2.Error, ValueError) as e:
        return section_detail(section_id, error=str(e).splitlines()[0])
    return redirect("/sections/%d" % section_id)


@sections_bp.route("/sections/<int:section_id>/enroll_semester", methods=["POST"])
@login_required
def enroll_semester(section_id):
    if not can_access_section(section_id):
        return not_yours()
    try:
        run_query(
            "INSERT INTO enrollment (student_id, section_id) "
            "SELECT st.student_id, %s FROM students st "
            "WHERE st.semester = (SELECT semester FROM sections WHERE section_id = %s) "
            "ON CONFLICT DO NOTHING", (section_id, section_id))
    except psycopg2.Error as e:
        return section_detail(section_id, error=str(e).splitlines()[0])
    return redirect("/sections/%d" % section_id)


@sections_bp.route("/sections/<int:section_id>/unenroll/<int:student_id>", methods=["POST"])
@login_required
def unenroll(section_id, student_id):
    if not can_access_section(section_id):
        return not_yours()
    run_query("DELETE FROM enrollment WHERE section_id = %s AND student_id = %s",
              (section_id, student_id))
    return redirect("/sections/%d" % section_id)
