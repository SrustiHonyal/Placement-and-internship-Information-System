from flask import Flask, render_template, request, redirect, url_for, flash, session, send_from_directory, send_file
import mysql.connector
from mysql.connector import Error
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from passlib.hash import scrypt
import os
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
import pandas as pd
from io import BytesIO
import random
import string









app = Flask(__name__)
app.secret_key = "secret123"

# ================= ROOT =================
@app.route("/")
def index():
    return redirect(url_for("dashboard"))

# ================= CONFIG =================
UPLOAD_FOLDER = "static/uploads"
REPORT_FOLDER = "reports"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(REPORT_FOLDER, exist_ok=True)

# ================= DATABASE =================
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="Svd@2003",
        database="flask_dashboard"
    )



# ================= LOGIN =================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email_or_name = request.form["email_or_name"].strip()
        password = request.form["password"]
        selected_role = request.form["role"]

        print(f"Login attempt: email_or_name='{email_or_name}', password='{password}', role='{selected_role}'")

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT * FROM students
            WHERE LOWER(email) = LOWER(%s)
               OR LOWER(name)  = LOWER(%s)
            LIMIT 1
            """,
            (email_or_name, email_or_name)
        )

        student = cursor.fetchone()
        print(f"Query result: {student}")

        cursor.close()
        conn.close()

        if not student:
            print("No user found in database")
            flash("User not found", "danger")
            return redirect(url_for("login"))

        # ✅ Plain text password comparison
        if student["password"] != password:
            print(f"Password mismatch: stored='{student['password']}', entered='{password}'")
            flash("Invalid password", "danger")
            return redirect(url_for("login"))

        # ✅ Role check
        if student["role"].lower() != selected_role.lower():
            print(f"Role mismatch: stored='{student['role']}', selected='{selected_role}'")
            flash("Invalid user role selected", "danger")
            return redirect(url_for("login"))

        # ✅ Login success
        session["student_id"] = student["id"]
        session["student_name"] = student["name"]
        session["student_email"] = student["email"]
        session["role"] = student["role"]

        flash("Login successful!", "success")
        return redirect(url_for("dashboard"))

    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":

        role = request.form.get("role")
        password = request.form.get("password")
        confirm = request.form.get("confirm_password")

        # ---------------- PASSWORD CHECK ----------------
        if not password or not confirm:
            flash("Password fields cannot be empty", "danger")
            return redirect(url_for("register"))

        if password != confirm:
            flash("Passwords do not match", "danger")
            return redirect(url_for("register"))

        # ❌ PLAIN PASSWORD (no hashing)
        plain_password = password

        name = ""
        email = ""
        extra_data = {}

        # ---------------- STUDENT / FACULTY / PLACEMENT ----------------
        if role in ["student", "faculty", "placement"]:
            first = request.form.get("first_name", "").strip()
            middle = request.form.get("middle_name", "").strip()
            last = request.form.get("last_name", "").strip()

            name = " ".join(filter(None, [first, middle, last]))
            email = request.form.get("email", "").strip()

            extra_data = {
                "first_name": first,
                "middle_name": middle,
                "last_name": last,
                "phone": request.form.get("phone", "").strip(),
                "state": request.form.get("state", "").strip(),
                "city": request.form.get("city", "").strip(),
                "address": request.form.get("address", "").strip(),
                "zip_code": request.form.get("zip_code", "").strip()
            }

            if role == "student":
                extra_data.update({
                    "level": request.form.get("level", "").strip(),
                    "branch": request.form.get("branch", "").strip(),
                    "usn": request.form.get("usn", "").strip(),
                    "semester": request.form.get("semester", "").strip()
                })

            if role in ["faculty", "placement"]:
                extra_data["department"] = request.form.get("department", "").strip()

        # ---------------- PARENT ----------------
        elif role == "parent":
            name = request.form.get("parent_name", "").strip()
            email = request.form.get("parent_email", "").strip()

            extra_data = {
                "child_name": request.form.get("child_name", "").strip(),
                "phone": request.form.get("phone", "").strip(),
                "state": request.form.get("state", "").strip(),
                "city": request.form.get("city", "").strip(),
                "address": request.form.get("address", "").strip(),
                "zip_code": request.form.get("zip_code", "").strip()
            }

        else:
            flash("Invalid user role selected", "danger")
            return redirect(url_for("register"))

        # ---------------- DATABASE INSERT ----------------
        conn = get_db_connection()
        cursor = conn.cursor()

        try:
            # Email duplicate check
            cursor.execute("SELECT id FROM students WHERE email = %s", (email,))
            if cursor.fetchone():
                flash("Email already registered", "danger")
                return redirect(url_for("register"))

            # USN duplicate check (for students)
            if role == "student":
                usn = request.form.get("usn", "").strip()
                if usn:
                    cursor.execute("SELECT id FROM students WHERE usn = %s", (usn,))
                    if cursor.fetchone():
                        flash("This USN is already registered", "danger")
                        return redirect(url_for("register"))

            # Insert user
            columns = ["name", "email", "password", "role"] + list(extra_data.keys())
            values = [name, email, plain_password, role] + list(extra_data.values())
            placeholders = ", ".join(["%s"] * len(values))

            query = f"""
                INSERT INTO students ({', '.join(columns)})
                VALUES ({placeholders})
            """

            cursor.execute(query, values)
            conn.commit()

            flash("Registration successful! Please login.", "success")
            return redirect(url_for("register"))

        except Exception as e:
            conn.rollback()
            flash("Registration failed. Please try again.", "danger")
            print("REGISTER ERROR:", e)
            return redirect(url_for("register"))

        finally:
            cursor.close()
            conn.close()

    return render_template("register.html")



# ================= LOGOUT =================
@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully", "success")
    return redirect(url_for("login"))

# ================= DASHBOARD =================
@app.route("/dashboard")
def dashboard():
    # Fetch upcoming placements
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM placements ORDER BY date ASC LIMIT 2")
    placements = cursor.fetchall()
    cursor.close()
    conn.close()

    if "student_id" in session:
        return render_template("dashboard.html",
                             name=session["student_name"],
                             email=session["student_email"],
                             upcoming_placements=placements)
    else:
        return render_template("dashboard.html",
                             name="Guest",
                             email="",
                             upcoming_placements=placements)

# ================= VIEW SUCCESS STORIES =================
@app.route("/success-stories")
def success_stories():
    if "student_id" not in session:
        flash("Please login to view success stories.", "warning")
        return redirect(url_for("login"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM success_stories ORDER BY created_at DESC")
    stories = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template("success_stories.html", stories=stories)

# ================= ADD SUCCESS STORY =================
@app.route("/add-success-story", methods=["GET", "POST"])
def add_success_story():
    if "student_id" not in session:
        flash("Please login first.", "warning")
        return redirect(url_for("login"))

    # Check if student already has a success story
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id FROM success_stories WHERE student_id = %s", (session["student_id"],))
    existing_story = cursor.fetchone()
    cursor.close()
    conn.close()

    if existing_story:
        return render_template("add_success_story.html", show_alert=True)

    if request.method == "POST":
        name = session["student_name"]   # 🔒 FIXED (cannot add others)
        role_type = session["role"]
        title = request.form.get("title")
        company = request.form.get("company")
        job_role = request.form.get("job_role")
        batch = request.form.get("batch")
        skills = request.form.get("skills")
        story = request.form.get("story")
        advice = request.form.get("advice")

        if not all([title, company, job_role, story, advice]):
            flash("Please fill all required fields.", "danger")
            return redirect(url_for("add_success_story"))

        photo = request.files.get("photo")
        filename = None
        if photo and photo.filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            random_suffix = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
            filename = f"{timestamp}_{random_suffix}_{secure_filename(photo.filename)}"
            photo.save(os.path.join(UPLOAD_FOLDER, filename))

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO success_stories
            (student_id, name, role_type, title, company, job_role, batch, skills, story, advice, photo)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            session["student_id"], name, role_type, title, company,
            job_role, batch, skills, story, advice, filename
        ))
        conn.commit()
        cursor.close()
        conn.close()

        flash("🎉 Success story added!", "success")
        return redirect(url_for("success_stories"))

    return render_template("add_success_story.html")

# ================= EDIT SUCCESS STORY =================
@app.route("/edit_success_story/<int:id>", methods=["GET", "POST"])
def edit_success_story(id):
    if "student_id" not in session:
        flash("Please login first.", "warning")
        return redirect(url_for("login"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Check if the story belongs to the current user or if user is admin
    cursor.execute("SELECT * FROM success_stories WHERE id=%s", (id,))
    story = cursor.fetchone()

    if not story:
        cursor.close()
        conn.close()
        flash("Success story not found!", "danger")
        return redirect(url_for("success_stories"))

    if story["student_id"] != session["student_id"] and session.get("role") != "admin":
        cursor.close()
        conn.close()
        flash("You can only edit your own success stories!", "danger")
        return redirect(url_for("success_stories"))

    if request.method == "POST":
        title = request.form.get("title")
        company = request.form.get("company")
        job_role = request.form.get("job_role")
        batch = request.form.get("batch")
        skills = request.form.get("skills")
        story_text = request.form.get("story")
        advice = request.form.get("advice")

        if not all([title, company, job_role, story_text, advice]):
            flash("Please fill all required fields.", "danger")
            return redirect(url_for("edit_success_story", id=id))

        photo = request.files.get("photo")
        filename = story["photo"]  # Keep existing photo by default
        if photo and photo.filename:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            random_suffix = ''.join(random.choices(string.ascii_letters + string.digits, k=8))
            filename = f"{timestamp}_{random_suffix}_{secure_filename(photo.filename)}"
            photo.save(os.path.join(UPLOAD_FOLDER, filename))

        cursor.execute("""
            UPDATE success_stories
            SET title=%s, company=%s, job_role=%s, batch=%s, skills=%s, story=%s, advice=%s, photo=%s
            WHERE id=%s
        """, (title, company, job_role, batch, skills, story_text, advice, filename, id))
        conn.commit()

        cursor.close()
        conn.close()

        flash("🎉 Success story updated!", "success")
        return redirect(url_for("success_stories"))

    cursor.close()
    conn.close()

    return render_template("edit_success_story.html", story=story)

# ================= DELETE SUCCESS STORY =================
@app.route("/delete_success_story/<int:id>")
def delete_success_story(id):
    if "student_id" not in session:
        flash("Please login first.", "warning")
        return redirect(url_for("login"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Check if the story belongs to the current user or if user is admin
    cursor.execute("SELECT * FROM success_stories WHERE id=%s", (id,))
    story = cursor.fetchone()

    if not story:
        cursor.close()
        conn.close()
        flash("Success story not found!", "danger")
        return redirect(url_for("success_stories"))

    if story["student_id"] != session["student_id"] and session.get("role") != "admin":
        cursor.close()
        conn.close()
        flash("You can only delete your own success stories!", "danger")
        return redirect(url_for("success_stories"))

    # Delete the story
    cursor.execute("DELETE FROM success_stories WHERE id=%s", (id,))
    conn.commit()
    cursor.close()
    conn.close()

    flash("Success story deleted!", "success")
    return redirect(url_for("success_stories"))

# ================= ADMIN: REPORT LIST =================
@app.route("/admin/success-story-reports")
def success_story_reports():

    if session.get("role") != "admin":
        flash("Unauthorized!", "danger")
        return redirect(url_for("dashboard"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT *
        FROM success_story_reports
        ORDER BY generated_at DESC
    """)
    reports = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "success_story_reports.html",
        reports=reports
    )


# ================= ADMIN: GENERATE PDF =================
@app.route("/admin/generate-success-story-pdf")
def generate_success_story_pdf():

    if session.get("role") != "admin":
        flash("Unauthorized!", "danger")
        return redirect(url_for("dashboard"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT name, role_type, company, job_role, story
        FROM success_stories
        ORDER BY created_at DESC
    """)
    stories = cursor.fetchall()

    filename = f"success_stories_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    filepath = os.path.join(REPORT_FOLDER, filename)

    pdf = canvas.Canvas(filepath, pagesize=A4)
    width, height = A4
    y = height - 50

    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawCentredString(width / 2, y, "SUCCESS STORIES REPORT")
    y -= 40

    pdf.setFont("Helvetica", 10)

    for s in stories:

        if y < 120:
            pdf.showPage()
            y = height - 50
            pdf.setFont("Helvetica", 10)

        pdf.drawString(40, y, f"Name: {s['name']} ({s['role_type']})")
        y -= 14
        pdf.drawString(40, y, f"Company: {s['company']}")
        y -= 14
        pdf.drawString(40, y, f"Role: {s['job_role']}")
        y -= 16

        text = pdf.beginText(60, y)
        for line in s["story"].split("\n"):
            if y < 100:
                pdf.drawText(text)
                pdf.showPage()
                y = height - 50
                text = pdf.beginText(60, y)
                pdf.setFont("Helvetica", 10)

            text.textLine(line)
            y -= 12

        pdf.drawText(text)
        y -= 20
        pdf.line(40, y, width - 40, y)
        y -= 30

    pdf.save()

    # Save report info
    cursor2 = conn.cursor()
    cursor2.execute("""
        INSERT INTO success_story_reports (file_name, generated_by)
        VALUES (%s, %s)
    """, (filename, session.get("student_name")))

    conn.commit()
    cursor.close()
    cursor2.close()
    conn.close()

    flash("📄 PDF generated successfully!", "success")
    return redirect(url_for("success_story_reports"))


# ================= ADMIN: DOWNLOAD PDF =================
@app.route("/admin/download-report/<int:report_id>")
def admin_download_report(report_id):

    if session.get("role") != "admin":
        flash("Unauthorized!", "danger")
        return redirect(url_for("dashboard"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute(
        "SELECT * FROM success_story_reports WHERE id=%s",
        (report_id,)
    )
    report = cursor.fetchone()

    cursor.close()
    conn.close()

    if not report:
        flash("Report not found!", "danger")
        return redirect(url_for("success_story_reports"))

    return send_from_directory(
        REPORT_FOLDER,
        report["file_name"],
        as_attachment=True
    )


# ================= ADMIN: DOWNLOAD INDIVIDUAL SUCCESS STORY PDF =================
@app.route("/admin/download-success-story-pdf/<int:story_id>")
def download_success_story_pdf(story_id):

    if session.get("role") != "admin":
        flash("Unauthorized!", "danger")
        return redirect(url_for("dashboard"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM success_stories WHERE id=%s", (story_id,))
    story = cursor.fetchone()

    cursor.close()
    conn.close()

    if not story:
        flash("Success story not found!", "danger")
        return redirect(url_for("success_stories"))

    filename = f"success_story_{story_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    filepath = os.path.join(REPORT_FOLDER, filename)

    pdf = canvas.Canvas(filepath, pagesize=A4)
    width, height = A4
    y = height - 50

    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawCentredString(width / 2, y, "SUCCESS STORY REPORT")
    y -= 40

    # Add image if available
    if story['photo']:
        image_path = os.path.join(UPLOAD_FOLDER, story['photo'])
        if os.path.exists(image_path):
            try:
                pdf.drawImage(image_path, 40, y - 100, width=100, height=100)
                y -= 120
            except Exception as e:
                # If image can't be loaded, skip it
                pass

    pdf.setFont("Helvetica", 10)

    pdf.drawString(40, y, f"Title: {story['title']}")
    y -= 14
    pdf.drawString(40, y, f"Name: {story['name']} ({story['role_type']})")
    y -= 14
    pdf.drawString(40, y, f"Company: {story['company']}")
    y -= 14
    pdf.drawString(40, y, f"Role: {story['job_role']}")
    y -= 16

    if story['batch']:
        pdf.drawString(40, y, f"Batch: {story['batch']}")
        y -= 14

    if story['skills']:
        pdf.drawString(40, y, f"Skills: {story['skills']}")
        y -= 16

    text = pdf.beginText(60, y)
    for line in story["story"].split("\n"):
        if y < 100:
            pdf.drawText(text)
            pdf.showPage()
            y = height - 50
            text = pdf.beginText(60, y)
            pdf.setFont("Helvetica", 10)

        text.textLine(line)
        y -= 12

    pdf.drawText(text)
    y -= 20

    if story['advice']:
        pdf.line(40, y, width - 40, y)
        y -= 20
        pdf.drawString(40, y, "Advice:")
        y -= 14
        text = pdf.beginText(60, y)
        for line in story["advice"].split("\n"):
            if y < 100:
                pdf.drawText(text)
                pdf.showPage()
                y = height - 50
                text = pdf.beginText(60, y)
                pdf.setFont("Helvetica", 10)

            text.textLine(line)
            y -= 12

        pdf.drawText(text)

    pdf.save()

    return send_from_directory(
        REPORT_FOLDER,
        filename,
        as_attachment=True
    )


# ================= PLACED STUDENTS =================
@app.route("/placed_students")
def placed_students():
    if "student_id" not in session:
        flash("Please login to view placed students.", "warning")
        return redirect(url_for("login"))

    level = request.args.get("level")
    branch = request.args.get("branch")
    year = request.args.get("year")
    q = request.args.get("q")
    if q:
        q = q.strip()


    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    query = "SELECT * FROM placed_students WHERE 1=1"
    params = []

    if level:
        query += " AND level=%s"
        params.append(level)

    if branch:
        query += " AND LOWER(branch)=LOWER(%s)"
        params.append(branch)

    if year:
        query += " AND year=%s"
        params.append(year)



    if q:
        q = q.strip()
        query += " AND (LOWER(student_name) LIKE %s OR LOWER(company) LIKE %s OR LOWER(role) LIKE %s)"
        search_term = f"%{q.lower()}%"
        params.extend([search_term, search_term, search_term])



    query += " ORDER BY year DESC, student_name ASC"

    cursor.execute(query, params)
    students = cursor.fetchall()

    # Get distinct years for filter
    cursor.execute("SELECT DISTINCT year FROM placed_students ORDER BY year DESC")
    years = [row["year"] for row in cursor.fetchall()]

    cursor.close()
    conn.close()

    return render_template(
        "placed_students.html",
        students=students,
        level=level,
        branch=branch,
        year=year,
        years=years,
        is_admin=session.get("role") == "admin"
    )

# ================= ADD PLACED STUDENT =================
@app.route("/add_student", methods=["GET", "POST"])
def add_student():
    if session.get("role") != "admin":
        flash("Unauthorized!", "danger")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        student_name = request.form.get("full_name")
        email = request.form.get("email")
        phone = request.form.get("phone")
        level = request.form.get("level")
        branch = request.form.get("branch")
        semester = request.form.get("semester")
        skills = request.form.get("skills")
        year = request.form.get("year")
        company = request.form.get("company_name")
        role = request.form.get("role")
        package = request.form.get("package")

        if branch == "Others":
            branch = request.form.get("other_branch")

        if not all([student_name, email, phone, level, branch, semester, year, company, role, package]):
            flash("Please fill all required fields.", "danger")
            return redirect(url_for("add_student"))

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO placed_students
            (student_name, email, phone, level, branch, semester, skills, year, company, role, package)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (student_name, email, phone, level, branch, semester, skills, year, company, role, package))
        conn.commit()
        cursor.close()
        conn.close()

        flash("Placed student added!", "success")
        return redirect(url_for("placed_students", level=level, branch=branch))

    return render_template("add_student.html")

# ================= EDIT PLACED STUDENT =================
@app.route("/edit_student/<int:id>", methods=["GET", "POST"])
def edit_student(id):
    if session.get("role") != "admin":
        flash("Unauthorized!", "danger")
        return redirect(url_for("dashboard"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        student_name = request.form.get("student_name")
        email = request.form.get("email")
        phone = request.form.get("phone")
        level = request.form.get("level")
        branch = request.form.get("branch")
        semester = request.form.get("semester")
        skills = request.form.get("skills")
        year = request.form.get("year")
        company = request.form.get("company")
        role = request.form.get("role")
        package = request.form.get("package")

        if not all([student_name, email, phone, level, branch, semester, year, company, role, package]):
            flash("Please fill all required fields.", "danger")
            return redirect(url_for("edit_student", id=id))

        cursor.execute("""
            UPDATE placed_students
            SET student_name=%s, email=%s, phone=%s, level=%s, branch=%s, semester=%s, skills=%s, year=%s, company=%s, role=%s, package=%s
            WHERE id=%s
        """, (student_name, email, phone, level, branch, semester, skills, year, company, role, package, id))
        conn.commit()

        flash("Placed student updated!", "success")
        return redirect(url_for("placed_students"))

    cursor.execute("SELECT * FROM placed_students WHERE id=%s", (id,))
    student = cursor.fetchone()
    cursor.close()
    conn.close()

    if not student:
        flash("Student not found!", "danger")
        return redirect(url_for("placed_students"))

    return render_template("edit_student.html", student=student)



# ================= DELETE PLACED STUDENT =================
@app.route("/delete_student/<int:id>")
def delete_student(id):
    if session.get("role") != "admin":
        flash("Unauthorized!", "danger")
        return redirect(url_for("dashboard"))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM placed_students WHERE id=%s", (id,))
    conn.commit()
    cursor.close()
    conn.close()

    flash("Placed student deleted!", "success")
    return redirect(url_for("placed_students"))

# ================= UPCOMING PLACEMENTS =================
@app.route("/upcoming_placements")
def upcoming_placements():
    if "student_id" not in session:
        flash("Please login to view upcoming placements.", "warning")
        return redirect(url_for("login"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM placements ORDER BY date ASC")
    placements = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template("upcoming_placements.html", placements=placements)

# ================= ADD PLACEMENT =================
@app.route("/add_placement", methods=["GET", "POST"])
def add_placement():
    if session.get("role") != "admin":
        flash("Unauthorized!", "danger")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        company = request.form.get("company")
        role = request.form.get("role")
        package = request.form.get("package")
        location = request.form.get("location")
        date = request.form.get("date")
        eligibility = request.form.get("eligibility")
        description = request.form.get("description")

        if not all([company, role, package, location, date, eligibility]):
            flash("Please fill all required fields.", "danger")
            return redirect(url_for("add_placement"))

        # Validate that the date is not in the past
        try:
            placement_date = datetime.strptime(date, "%Y-%m-%d").date()
            today = datetime.now().date()
            if placement_date < today:
                flash("Placement date cannot be in the past. Please select a future date.", "danger")
                return redirect(url_for("add_placement"))
        except ValueError:
            flash("Invalid date format.", "danger")
            return redirect(url_for("add_placement"))

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO placements (company, role, package, location, date, eligibility, description)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (company, role, package, location, date, eligibility, description))
        conn.commit()
        cursor.close()
        conn.close()

        flash("Placement drive added!", "success")
        return redirect(url_for("upcoming_placements"))

    return render_template("add_placement.html", today=datetime.now().date())

# ================= DELETE PLACEMENT =================
@app.route("/delete_placement/<int:id>")
def delete_placement(id):
    if session.get("role") != "admin":
        flash("Unauthorized!", "danger")
        return redirect(url_for("dashboard"))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM placements WHERE id=%s", (id,))
    conn.commit()
    cursor.close()
    conn.close()

    flash("Placement drive deleted!", "success")
    return redirect(url_for("upcoming_placements"))

# ================= INTERNSHIPS =================
@app.route("/internships")
def internships():
    if "student_id" not in session:
        flash("Please login to view internships.", "warning")
        return redirect(url_for("login"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM internships ORDER BY created_at DESC")
    internships_list = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template("internships.html", internships=internships_list)

# ================= ADD INTERNSHIP =================
@app.route("/add_internship", methods=["GET", "POST"])
def add_internship():
    if session.get("role") != "admin":
        flash("Unauthorized!", "danger")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        title = request.form.get("title")
        company = request.form.get("company")
        description = request.form.get("description")
        stipend = request.form.get("stipend")
        location = request.form.get("location")
        apply_link = request.form.get("apply_link")
        deadline = request.form.get("deadline")
        role = request.form.get("role")
        eligibility = request.form.get("eligibility")
        duration = request.form.get("duration")

        if not all([title, company, description, stipend, location, apply_link, deadline, role, eligibility, duration]):
            flash("Please fill all required fields.", "danger")
            return redirect(url_for("add_internship"))

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO internships (title, company, description, stipend, location, apply_link, deadline, role, eligibility, duration)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (title, company, description, stipend, location, apply_link, deadline, role, eligibility, duration))
        conn.commit()
        cursor.close()
        conn.close()

        flash("Internship added!", "success")
        return redirect(url_for("internships"))

    return render_template("add_internship.html")

# ================= EDIT INTERNSHIP =================
@app.route("/edit_internship/<int:id>", methods=["GET", "POST"])
def edit_internship(id):
    if session.get("role") != "admin":
        flash("Unauthorized!", "danger")
        return redirect(url_for("dashboard"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        title = request.form.get("title")
        company = request.form.get("company")
        description = request.form.get("description")
        stipend = request.form.get("stipend")
        location = request.form.get("location")
        apply_link = request.form.get("apply_link")
        deadline = request.form.get("deadline")
        role = request.form.get("role")
        eligibility = request.form.get("eligibility")
        duration = request.form.get("duration")

        if not all([title, company, description, stipend, location, apply_link, deadline, role, eligibility, duration]):
            flash("Please fill all required fields.", "danger")
            return redirect(url_for("edit_internship", id=id))

        cursor.execute("""
            UPDATE internships
            SET title=%s, company=%s, description=%s, stipend=%s, location=%s, apply_link=%s, deadline=%s, role=%s, eligibility=%s, duration=%s
            WHERE id=%s
        """, (title, company, description, stipend, location, apply_link, deadline, role, eligibility, duration, id))
        conn.commit()

        flash("Internship updated!", "success")
        return redirect(url_for("internships"))

    cursor.execute("SELECT * FROM internships WHERE id=%s", (id,))
    internship = cursor.fetchone()
    cursor.close()
    conn.close()

    if not internship:
        flash("Internship not found!", "danger")
        return redirect(url_for("internships"))

    return render_template("edit_internship.html", internship=internship)

# ================= DELETE INTERNSHIP =================
@app.route("/delete_internship/<int:id>")
def delete_internship(id):
    if session.get("role") != "admin":
        flash("Unauthorized!", "danger")
        return redirect(url_for("dashboard"))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM internships WHERE id=%s", (id,))
    conn.commit()
    cursor.close()
    conn.close()

    flash("Internship deleted!", "success")
    return redirect(url_for("internships"))









# ================= SUBMIT PLACED STUDENT =================
@app.route("/submit-placed-student", methods=["GET", "POST"])
def submit_placed_student():
    if request.method == "POST":
        student_name = request.form.get("student_name")
        email = request.form.get("email")
        phone = request.form.get("phone")
        level = request.form.get("level")
        branch = request.form.get("branch")
        semester = request.form.get("semester")
        skills = request.form.get("skills")
        year = request.form.get("year")
        company = request.form.get("company_name")
        role = request.form.get("role")
        package = request.form.get("package")

        if branch == "Others":
            branch = request.form.get("other_branch")

        if not all([student_name, email, phone, level, branch, semester, year, company, role, package]):
            flash("Please fill all required fields.", "danger")
            return redirect(url_for("submit_placed_student"))

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO placed_students
            (student_name, email, phone, level, branch, semester, skills, year, company, role, package)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (student_name, email, phone, level, branch, semester, skills, year, company, role, package))
        conn.commit()
        cursor.close()
        conn.close()

        flash("Your placement details have been submitted for review!", "success")
        return redirect(url_for("dashboard"))

    return render_template("submit_placed_student.html")






# ================= QR MODULE =================
@app.route("/qr_module")
def qr_module():
    if "student_id" not in session:
        flash("Please login to view QR module.", "warning")
        return redirect(url_for("login"))

    return render_template("qr_module.html", role=session.get("role"))

# ================= RUN =================
if __name__ == "__main__":
    app.run(debug=True)
