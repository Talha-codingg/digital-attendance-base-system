import os
from dotenv import load_dotenv
from flask import Flask

load_dotenv()

from auth import auth_bp, current_user
from dashboard import dashboard_bp
from students import students_bp
from courses import courses_bp
from instructors import instructors_bp
from sections import sections_bp
from sessions import sessions_bp
from reports import reports_bp
from student import student_bp
from live import live_bp
from manage import manage_bp

app = Flask(__name__)
secret_key = os.environ.get("SECRET_KEY")
if not secret_key:
    raise RuntimeError("SECRET_KEY is missing in .env")
app.secret_key = secret_key
@app.context_processor
def inject_user():
    return {"user": current_user()}


for bp in (auth_bp, dashboard_bp, students_bp, courses_bp, instructors_bp, sections_bp,
           sessions_bp, reports_bp, student_bp, live_bp, manage_bp):
    app.register_blueprint(bp)

if __name__ == "__main__":
        app.run(host="0.0.0.0", debug=os.environ.get("FLASK_DEBUG") == "1", port=5001)
