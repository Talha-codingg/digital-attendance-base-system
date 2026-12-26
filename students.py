import hashlib
import psycopg2
from flask import Blueprint, request, redirect, render_template
from auth import admin_required
from db import run_query

students_bp = Blueprint("students", __name__)


def show_students(error=None):
    students = run_query(
        "SELECT student_id, student_name, roll_number, department, semester "
        "FROM students ORDER BY semester, roll_number", fetch=True)
    return render_template("students.html", students=students, error=error)


def form_values():
    return (request.form["student_name"].strip(), request.form["roll_number"].strip(),
            request.form["department"].strip(), request.form.get("semester", "").strip() or None)


@students_bp.route("/")
@students_bp.route("/students")
@admin_required
def students_page():
    return show_students()


@students_bp.route("/students/add", methods=["POST"])
@admin_required
def add_student():
    values = form_values()
    try:
        run_query(
            "INSERT INTO students (student_name, roll_number, department, semester, qr_code_hash) "
            "VALUES (%s, %s, %s, %s, %s)",
            values + (hashlib.sha256(values[1].encode()).hexdigest(),))
    except psycopg2.Error as e:
        return show_students(error=str(e).splitlines()[0])
    return redirect("/students")


@students_bp.route("/students/update/<int:student_id>", methods=["POST"])
@admin_required
def update_student(student_id):
    try:
        run_query(
            "UPDATE students SET student_name = %s, roll_number = %s, department = %s, semester = %s "
            "WHERE student_id = %s", form_values() + (student_id,))
    except psycopg2.Error as e:
        return show_students(error=str(e).splitlines()[0])
    return redirect("/students")


@students_bp.route("/students/delete/<int:student_id>", methods=["POST"])
@admin_required
def delete_student(student_id):
    try:
        run_query("DELETE FROM students WHERE student_id = %s", (student_id,))
    except psycopg2.Error as e:
        return show_students(error=str(e).splitlines()[0])
    return redirect("/students")
