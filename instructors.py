import psycopg2
from flask import Blueprint, request, redirect, render_template
from werkzeug.security import generate_password_hash
from auth import admin_required, login_name
from db import run_query

instructors_bp = Blueprint("instructors", __name__)


def show_instructors(error=None):
    instructors = run_query(
        "SELECT i.instructor_id, i.instructor_name, i.email, i.department, u.username, i.employee_id, (u.password_hash IS NOT NULL) "
        "FROM instructors i LEFT JOIN users u ON u.instructor_id = i.instructor_id "
        "ORDER BY i.instructor_id", fetch=True)
    return render_template("instructors.html", instructors=instructors, error=error)


@instructors_bp.route("/instructors")
@admin_required
def instructors_page():
    return show_instructors()


@instructors_bp.route("/instructors/add", methods=["POST"])
@admin_required
def add_instructor():
    name = request.form["instructor_name"].strip()
    employee_id = request.form["employee_id"].strip().upper().replace(" ", "")
    username = login_name(employee_id)
    password = request.form["password"]
    if not employee_id:
        return show_instructors(error="Instructor ID is required")
    if len(password) < 6:
        return show_instructors(error="Password must be at least 6 characters")
    try:
        new_id = run_query(
            "INSERT INTO instructors (instructor_name, email, department, employee_id) "
            "VALUES (%s, %s, %s, %s) RETURNING instructor_id",
            (name, username, request.form["department"].strip(), employee_id), fetch=True)[0][0]
        run_query(
            "INSERT INTO users (username, password_hash, full_name, role, instructor_id) "
            "VALUES (%s, %s, %s, 'teacher', %s)",
            (username, generate_password_hash(password), name, new_id))
    except psycopg2.Error as e:
        return show_instructors(error=str(e).splitlines()[0])
    return redirect("/instructors")


@instructors_bp.route("/instructors/update/<int:instructor_id>", methods=["POST"])
@admin_required
def update_instructor(instructor_id):
    try:
        old = run_query("SELECT employee_id FROM instructors WHERE instructor_id = %s",
                        (instructor_id,), fetch=True)
        new_eid = request.form.get("employee_id", "").strip().upper().replace(" ", "")
        if not old:
            return show_instructors(error="Instructor not found")
        if not new_eid:
            return show_instructors(error="Instructor ID is required")
        run_query(
            "UPDATE instructors SET instructor_name = %s, department = %s, employee_id = %s, email = %s "
            "WHERE instructor_id = %s",
            (request.form["instructor_name"].strip(),
             request.form["department"].strip(), new_eid, login_name(new_eid), instructor_id))
        if new_eid != (old[0][0] or ""):
            # ID changed: new login name, old password wiped, instructor sets a new one himself
            run_query("UPDATE users SET username = %s, password_hash = NULL WHERE instructor_id = %s",
                      (login_name(new_eid), instructor_id))
        new_password = request.form.get("new_password", "")
        if new_password:
            if len(new_password) < 6:
                return show_instructors(error="Password must be at least 6 characters")
            run_query("UPDATE users SET password_hash = %s WHERE instructor_id = %s",
                      (generate_password_hash(new_password), instructor_id))
    except psycopg2.Error as e:
        return show_instructors(error=str(e).splitlines()[0])
    return redirect("/instructors")


@instructors_bp.route("/instructors/delete/<int:instructor_id>", methods=["POST"])
@admin_required
def delete_instructor(instructor_id):
    try:
        run_query("DELETE FROM instructors WHERE instructor_id = %s", (instructor_id,))
    except psycopg2.Error as e:
        return show_instructors(error=str(e).splitlines()[0])
    return redirect("/instructors")
