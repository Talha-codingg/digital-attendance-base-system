import hashlib
import psycopg2
from flask import Blueprint, request, render_template, abort
from auth import login_required, admin_required, current_user
from db import DB_SETTINGS, run_query
from sections import can_access_section

manage_bp = Blueprint("manage", __name__)


@manage_bp.route("/sections/<int:section_id>/manage", methods=["GET", "POST"])
@login_required
def manage(section_id):
    if not can_access_section(section_id):
        abort(403)
    msg = None
    if request.method == "POST":
        f = request.form
        if "cr_id" in f:
            run_query("UPDATE enrollment SET is_cr = (student_id = %s) WHERE section_id = %s",
                      (int(f["cr_id"]), section_id))
        else:
            roll = f["roll_number"].strip()
            try:
                run_query(
                    "INSERT INTO students (student_name, roll_number, department, semester, qr_code_hash, created_by) "
                    "SELECT %s, %s, %s, semester, %s, %s FROM sections WHERE section_id = %s "
                    "ON CONFLICT (roll_number) DO NOTHING",
                    (f["student_name"].strip(), roll, f["department"].strip(),
                     hashlib.sha256(roll.encode()).hexdigest(), current_user()["id"], section_id))
                run_query(
                    "INSERT INTO enrollment (student_id, section_id) SELECT student_id, %s FROM students "
                    "WHERE roll_number = %s ON CONFLICT DO NOTHING", (section_id, roll))
                msg = "Added " + roll
            except psycopg2.Error as e:
                msg = str(e).splitlines()[0]
    students = run_query(
        "SELECT st.student_id, st.student_name, st.roll_number, e.is_cr FROM enrollment e "
        "JOIN students st ON st.student_id = e.student_id WHERE e.section_id = %s ORDER BY st.roll_number",
        (section_id,), fetch=True)
    return render_template("manage.html", students=students, msg=msg)


@manage_bp.route("/admin/split", methods=["GET", "POST"])
@admin_required
def split():
    msg = None
    if request.method == "POST":
        f = request.form
        semester, n = f["semester"].strip(), f.get("count", 0, type=int)
        conn = psycopg2.connect(**DB_SETTINGS)
        try:
            with conn, conn.cursor() as cur:  # all or nothing
                cur.execute("SELECT student_id FROM students WHERE semester::text = %s ORDER BY roll_number",
                            (semester,))
                ids = [r[0] for r in cur.fetchall()]
                if not 1 <= n <= len(ids):
                    msg = "Sections must be between 1 and the number of students (%d)." % len(ids)
                else:
                    size, extra, start = len(ids) // n, len(ids) % n, 0
                    for i in range(n):
                        cur.execute(
                            "INSERT INTO sections (course_id, instructor_id, section_name, semester) "
                            "VALUES (%s, %s, %s, %s) RETURNING section_id",
                            (f["course_id"], f["instructor_id"], f["prefix"].strip() + str(i + 1), semester))
                        sec = cur.fetchone()[0]
                        end = start + size + (1 if i < extra else 0)
                        for sid in ids[start:end]:
                            cur.execute("INSERT INTO enrollment (student_id, section_id) VALUES (%s, %s)", (sid, sec))
                        start = end
                    msg = "Created %d sections for %d students." % (n, len(ids))
        except psycopg2.Error as e:
            msg = str(e).splitlines()[0]
        finally:
            conn.close()
    return render_template(
        "split.html", msg=msg,
        courses=run_query("SELECT course_id, course_name FROM courses ORDER BY 2", fetch=True),
        teachers=run_query("SELECT instructor_id, instructor_name FROM instructors ORDER BY 2", fetch=True))
