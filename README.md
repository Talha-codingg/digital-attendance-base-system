Digital Attendance Base System
A low-cost, web-based classroom attendance platform built for universities where budgets are tight and classroom internet is unreliable. It replaces paper registers and expensive biometric hardware with something every student already owns: a smartphone.
The Problem
Traditional attendance is slow, easy to forge, and hard to audit. Proxy attendance, where one student marks another present, is the most common failure. Card-based QR systems do not solve it, because a card can simply be handed to a friend. Biometric devices solve it, but they cost too much for most departments.
Our Approach
The teacher, or a teacher-approved class representative, starts a session. The classroom screen shows a QR code that rotates every five seconds. Each student scans it with their own phone while logged in to their personal account. Because the code lives only on the classroom screen and expires almost immediately, a photo sent to an absent friend is already useless by the time it arrives.
Why It Is Affordable
• No scanners, fingerprint readers or cameras to buy.
• No app to install: it runs in the phone browser.
• One lightweight server on open-source software.
• Existing classroom projector or any spare phone displays the code.
Key Features
• Rotating QR codes. A fresh code every five seconds; the server accepts only the last few, so slow connections still work.
• Authenticated scanning. Students must be signed in, enrolled in the section, and scanning within the session window.
• CR delegation. A class representative can request a session, but only the teacher can approve it.
• Late marking. Sessions stay open, and latecomers are automatically marked Late.
• Verified sign-up. A student’s college email is built from the roll number, and a one-time code sent to it confirms ownership before the account is created.
• Semester and section structure. Students are organised by semester and section, and each teacher sees only their own sections.
• Bulk section splitting. An administrator divides a semester’s students into any number of balanced sections in one step.
• Teacher self-service. Teachers add new students and enrol whole semesters without waiting for an administrator.
• Attendance analytics. Class average, per-student percentage, low-attendance highlighting below 75 percent, and full attendance history per student.
• Student portal. Each student sees their own attendance percentage for every course.
Technology Stack
Python, Flask, PostgreSQL, psycopg2, and a plain HTML front end. Passwords are hashed with Werkzeug.
Roles
• Administrator: manages teachers, courses, sections and students.
• Teacher: runs sessions, approves CR requests, adds students, and reads reports for their own sections only.
• Student: signs up, scans, and views personal attendance. A student may also be designated CR.
Setup
1.  Create the database and run sql/03_students_cr_qr.sql in pgAdmin.
2.  Copy .env.example to .env and fill in the database password, a long random SECRET_KEY, and COLLEGE_DOMAIN.
3.  Install dependencies: pip install -r requirements.txt.
4.  Create the first administrator: python create_admin.py admin YourPassword "Admin Name".
5.  Start the server with python app.py and open /login.
The browser camera requires HTTPS, so deploy behind a secure domain.
Security Notes
Never commit your .env file. Only .env.example belongs in the repository.
Known Limitations
A student could still forward a live code within its short validity window. Binding each account to one registered device would reduce this and is a natural next step
