import psycopg2
from flask import Blueprint, request, redirect, render_template
from auth import login_required, admin_required
from db import run_query

courses_bp = Blueprint("courses", __name__)


def show_courses(error=None):
    courses = run_query(
        "SELECT course_id, course_name, instructor_id, room_number, course_code FROM courses ORDER BY course_code, course_name",
        fetch=True)
    instructors = run_query(
        "SELECT instructor_id, instructor_name FROM instructors ORDER BY instructor_name", fetch=True)
    return render_template("courses.html", courses=courses, instructors=instructors, error=error)


def form_values():
    return (request.form["course_name"].strip(), int(request.form["instructor_id"]),
            request.form["room_number"].strip() or None,
            request.form["course_code"].strip().upper().replace(" ", ""))


@courses_bp.route("/courses")
@login_required
def courses_page():
    return show_courses()


@courses_bp.route("/courses/add", methods=["POST"])
@admin_required
def add_course():
    try:
        run_query("INSERT INTO courses (course_name, instructor_id, room_number, course_code) VALUES (%s, %s, %s, %s)",
                  form_values())
    except (psycopg2.Error, ValueError) as e:
        return show_courses(error=str(e).splitlines()[0])
    return redirect("/courses")


@courses_bp.route("/courses/update/<int:course_id>", methods=["POST"])
@admin_required
def update_course(course_id):
    try:
        run_query("UPDATE courses SET course_name = %s, instructor_id = %s, room_number = %s, course_code = %s "
                  "WHERE course_id = %s", form_values() + (course_id,))
    except (psycopg2.Error, ValueError) as e:
        return show_courses(error=str(e).splitlines()[0])
    return redirect("/courses")


@courses_bp.route("/courses/delete/<int:course_id>", methods=["POST"])
@admin_required
def delete_course(course_id):
    try:
        run_query("DELETE FROM courses WHERE course_id = %s", (course_id,))
    except psycopg2.Error as e:
        return show_courses(error=str(e).splitlines()[0])
    return redirect("/courses")
