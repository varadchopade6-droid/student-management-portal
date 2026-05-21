import os
from functools import wraps

from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database import (
    add_student_db,
    add_user_db,
    create_table,
    delete_student_db,
    get_all_students_db,
    get_student_db,
    get_user_by_id_db,
    get_user_by_username_db,
    update_student_db,
)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY", "dev-secret-key")


def current_user():
    """Return the logged-in user from the session."""
    user_id = session.get("user_id")
    if user_id is None:
        return None
    return get_user_by_id_db(user_id)


def is_teacher():
    """Return True when the current user is a teacher."""
    user = current_user()
    return bool(user and user["role"] == "teacher")


def login_required(view_func):
    """Protect web routes that require a logged-in user."""
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            return redirect(url_for("login_page"))
        return view_func(*args, **kwargs)
    return wrapper


def teacher_required(view_func):
    """Protect routes that are only available to teachers."""
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            return redirect(url_for("login_page"))
        if not is_teacher():
            return render_template("error.html", message="Teacher access is required."), 403
        return view_func(*args, **kwargs)
    return wrapper


def api_login_required():
    """Return an API error response if no user is logged in."""
    if current_user() is None:
        return error_response("Authentication required.", 401)
    return None


def api_teacher_required():
    """Return an API error response if the user is not a teacher."""
    auth_error = api_login_required()
    if auth_error:
        return auth_error
    if not is_teacher():
        return error_response("Teacher access is required.", 403)
    return None


def can_view_roll(roll):
    """Return True if the current user can view a student's record."""
    user = current_user()
    if user is None:
        return False
    if user["role"] == "teacher":
        return True
    return user["student_roll"] == roll


def marks_values(marks):
    """Return numeric mark values from subject-wise marks."""
    return list(marks.values())


def calculate_result(marks):
    """Calculate total, percentage, and grade from subject-wise marks."""
    values = marks_values(marks)
    total = sum(values)
    percentage = total / len(values) if values else 0

    if percentage >= 90:
        grade = "A"
    elif percentage >= 75:
        grade = "B"
    elif percentage >= 60:
        grade = "C"
    else:
        grade = "Fail"

    return {
        "total": total,
        "percentage": round(percentage, 2),
        "grade": grade,
    }


def student_response(student):
    """Return a student dictionary with calculated result details."""
    return {
        "roll": student["roll"],
        "name": student["name"],
        "marks": student["marks"],
        "result": calculate_result(student["marks"]),
    }


def students_response(students):
    """Return a list of students with calculated result details."""
    return [student_response(student) for student in students]


def get_topper_student(students):
    """Return the student with the highest percentage, or None for an empty list."""
    if not students:
        return None
    return max(students, key=lambda student: calculate_result(student["marks"])["percentage"])


def calculate_class_average(students):
    """Calculate the average percentage for a list of students."""
    if not students:
        return 0
    percentages = [
        calculate_result(student["marks"])["percentage"]
        for student in students
    ]
    return round(sum(percentages) / len(percentages), 2)


def grade_distribution(students):
    """Return counts for each grade across all students."""
    distribution = {"A": 0, "B": 0, "C": 0, "Fail": 0}
    for student in students:
        grade = calculate_result(student["marks"])["grade"]
        distribution[grade] += 1
    return distribution


def subject_averages(students):
    """Return average marks per subject across the class."""
    totals = {}
    counts = {}

    for student in students:
        for subject, mark in student["marks"].items():
            totals[subject] = totals.get(subject, 0) + mark
            counts[subject] = counts.get(subject, 0) + 1

    return {
        subject: round(totals[subject] / counts[subject], 2)
        for subject in sorted(totals)
    }


def analytics_context():
    """Build chart-friendly analytics for the teacher dashboard."""
    students = get_all_students_db()
    topper = get_topper_student(students)
    return {
        "student_count": len(students),
        "average_percentage": calculate_class_average(students),
        "topper": student_response(topper) if topper else None,
        "grade_distribution": grade_distribution(students),
        "subject_averages": subject_averages(students),
    }


def error_response(message, status_code):
    """Return a consistent JSON error response."""
    return jsonify({"error": message}), status_code


def parse_roll_input(value):
    """Convert a form roll number into a positive integer."""
    try:
        roll = int(value.strip())
    except (AttributeError, ValueError) as exc:
        raise ValueError("Roll number must be a valid integer.") from exc

    if roll <= 0:
        raise ValueError("Roll number must be a positive integer.")
    return roll


def parse_marks_input(value):
    """Parse marks like 'Math: 90, Science: 85' or '90, 85' into subject marks."""
    if not value or not value.strip():
        raise ValueError("Marks are required.")

    parts = [part.strip() for part in value.replace("\n", ",").split(",") if part.strip()]
    subject_marks = {}

    for index, part in enumerate(parts):
        if ":" in part:
            subject, mark_text = part.split(":", 1)
            subject = subject.strip()
        else:
            subject = f"Subject {index + 1}"
            mark_text = part

        if not subject:
            raise ValueError("Subject names cannot be empty.")

        try:
            mark = int(mark_text.strip())
        except ValueError as exc:
            raise ValueError("Marks must be integers. Use Math: 90, Science: 85.") from exc

        if mark < 0 or mark > 100:
            raise ValueError("Each mark must be between 0 and 100.")

        subject_marks[subject] = mark

    if not subject_marks:
        raise ValueError("Enter at least one subject mark.")

    return subject_marks


def validate_student_form(form):
    """Validate the add-student HTML form and return cleaned data plus errors."""
    errors = []
    roll = None
    marks = {}
    name = form.get("name", "").strip()
    marks_value = form.get("marks", "").strip()
    username = form.get("username", "").strip()
    password = form.get("password", "").strip()

    try:
        roll = parse_roll_input(form.get("roll", ""))
    except ValueError as exc:
        errors.append(str(exc))

    if not name:
        errors.append("Name is required.")

    try:
        marks = parse_marks_input(marks_value)
    except ValueError as exc:
        errors.append(str(exc))

    return {
        "roll": roll,
        "name": name,
        "marks": marks,
        "marks_value": marks_value,
        "username": username,
        "password": password,
        "errors": errors,
    }


def validate_student_payload(data, require_name=True, require_roll=True):
    """Validate JSON request data for creating or updating a student."""
    if not isinstance(data, dict):
        return "Request body must be a JSON object."

    if require_roll:
        roll = data.get("roll")
        if not isinstance(roll, int) or roll <= 0:
            return "Roll number is required and must be a positive integer."

    if require_name:
        name = data.get("name")
        if not isinstance(name, str) or not name.strip():
            return "Name is required and must be a non-empty string."

    marks = data.get("marks")
    if not isinstance(marks, dict) or not marks:
        return "Marks are required and must be an object like {'Math': 90}."

    for subject, mark in marks.items():
        if not isinstance(subject, str) or not subject.strip():
            return "Each subject name must be a non-empty string."
        if not isinstance(mark, int):
            return "Each mark must be an integer."
        if mark < 0 or mark > 100:
            return "Each mark must be between 0 and 100."

    return None


@app.context_processor
def inject_user():
    """Make user and role helpers available inside templates."""
    return {
        "current_user": current_user(),
        "is_teacher": is_teacher(),
    }


@app.route("/login", methods=["GET", "POST"])
def login_page():
    errors = []

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = get_user_by_username_db(username)

        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            return redirect(url_for("home"))

        errors.append("Invalid username or password.")

    return render_template("login.html", errors=errors)


@app.route("/logout")
def logout_page():
    session.clear()
    return redirect(url_for("login_page"))


# Frontend page routes
@app.route("/", methods=["GET"])
@login_required
def home():
    if request.accept_mimetypes.best == "application/json":
        return api_overview()

    user = current_user()
    if user["role"] == "student":
        student = get_student_db(user["student_roll"])
        return render_template(
            "student_dashboard.html",
            student=student_response(student) if student else None,
        )

    return render_template("index.html", analytics=analytics_context())


@app.route("/api", methods=["GET"])
def api_overview():
    return jsonify({
        "message": "Student Management Portal API",
        "routes": {
            "login": "POST form /login",
            "get_students": "GET /students",
            "create_student": "POST /students",
            "get_student": "GET /students/<roll>",
            "update_student": "PUT /students/<roll>",
            "delete_student": "DELETE /students/<roll>",
            "get_topper": "GET /topper",
            "get_average": "GET /average",
            "get_failures": "GET /failures",
            "get_analytics": "GET /analytics-data",
        },
    }), 200


@app.route("/add", methods=["GET", "POST"])
@teacher_required
def add_student_page():
    form_data = {"roll": "", "name": "", "marks_value": "", "username": "", "password": ""}

    if request.method == "POST":
        cleaned = validate_student_form(request.form)
        form_data = cleaned

        if cleaned["roll"] is not None and get_student_db(cleaned["roll"]):
            cleaned["errors"].append("A student with this roll number already exists.")

        if cleaned["username"] and get_user_by_username_db(cleaned["username"]):
            cleaned["errors"].append("That student username already exists.")

        if not cleaned["errors"]:
            add_student_db(cleaned["roll"], cleaned["name"], cleaned["marks"])
            if cleaned["username"] and cleaned["password"]:
                add_user_db(cleaned["username"], cleaned["password"], "student", cleaned["roll"])
            return render_template(
                "add_student.html",
                form_data={"roll": "", "name": "", "marks_value": "", "username": "", "password": ""},
                errors=[],
                success_message="Student saved successfully.",
                student=student_response(get_student_db(cleaned["roll"])),
            )

    return render_template(
        "add_student.html",
        form_data=form_data,
        errors=form_data.get("errors", []),
        success_message=None,
        student=None,
    )


@app.route("/search", methods=["GET", "POST"])
@login_required
def search_student_page():
    user = current_user()
    form_data = {"roll": str(user["student_roll"] or "") if user["role"] == "student" else ""}
    errors = []
    student = None

    if request.method == "POST":
        form_data["roll"] = request.form.get("roll", "").strip()

        try:
            roll = parse_roll_input(form_data["roll"])
            if not can_view_roll(roll):
                return render_template("error.html", message="You can only view your own record."), 403
            student = get_student_db(roll)

            if not student:
                errors.append("Student not found.")
            else:
                student = student_response(student)
        except ValueError as exc:
            errors.append(str(exc))

    return render_template(
        "search_student.html",
        form_data=form_data,
        errors=errors,
        student=student,
    )


@app.route("/update", methods=["GET", "POST"])
@teacher_required
def update_student_page():
    form_data = {"roll": "", "marks_value": ""}
    errors = []
    success_message = None
    student = None

    if request.method == "POST":
        form_data["roll"] = request.form.get("roll", "").strip()
        form_data["marks_value"] = request.form.get("marks", "").strip()

        try:
            roll = parse_roll_input(form_data["roll"])
            marks = parse_marks_input(form_data["marks_value"])
            existing_student = get_student_db(roll)

            if not existing_student:
                errors.append("Student not found.")
            else:
                update_student_db(roll, marks)
                student = student_response(get_student_db(roll))
                success_message = "Student marks updated successfully."
        except ValueError as exc:
            errors.append(str(exc))

    return render_template(
        "update_student.html",
        form_data=form_data,
        errors=errors,
        success_message=success_message,
        student=student,
    )


@app.route("/delete", methods=["GET", "POST"])
@teacher_required
def delete_student_page():
    form_data = {"roll": ""}
    errors = []
    success_message = None
    deleted_student = None

    if request.method == "POST":
        form_data["roll"] = request.form.get("roll", "").strip()

        try:
            roll = parse_roll_input(form_data["roll"])
            student = get_student_db(roll)

            if not student:
                errors.append("Student not found.")
            else:
                deleted_student = student_response(student)
                delete_student_db(roll)
                success_message = "Student deleted successfully."
                form_data["roll"] = ""
        except ValueError as exc:
            errors.append(str(exc))

    return render_template(
        "delete_student.html",
        form_data=form_data,
        errors=errors,
        success_message=success_message,
        deleted_student=deleted_student,
    )


@app.route("/view-students", methods=["GET"])
@teacher_required
def view_students_page():
    students = students_response(get_all_students_db())
    return render_template("students_list.html", students=students)


@app.route("/view-topper", methods=["GET"])
@teacher_required
def view_topper_page():
    topper = get_topper_student(get_all_students_db())
    return render_template("topper.html", topper=student_response(topper) if topper else None)


@app.route("/view-average", methods=["GET"])
@teacher_required
def view_average_page():
    students = get_all_students_db()
    return render_template(
        "average.html",
        student_count=len(students),
        average_percentage=calculate_class_average(students),
    )


@app.route("/analytics", methods=["GET"])
@teacher_required
def analytics_page():
    return render_template("analytics.html", analytics=analytics_context())


@app.route("/my-record", methods=["GET"])
@login_required
def my_record_page():
    user = current_user()
    if user["role"] != "student":
        return redirect(url_for("view_students_page"))
    student = get_student_db(user["student_roll"])
    return render_template("student_dashboard.html", student=student_response(student) if student else None)


# JSON API routes
@app.route("/students", methods=["GET"])
def get_students():
    auth_error = api_login_required()
    if auth_error:
        return auth_error

    user = current_user()
    if user["role"] == "student":
        student = get_student_db(user["student_roll"])
        students = [student] if student else []
    else:
        students = get_all_students_db()

    return jsonify({
        "count": len(students),
        "students": students_response(students),
    }), 200


@app.route("/students", methods=["POST"])
def create_student():
    auth_error = api_teacher_required()
    if auth_error:
        return auth_error

    data = request.get_json(silent=True)
    validation_error = validate_student_payload(data)

    if validation_error:
        return error_response(validation_error, 400)

    roll = data["roll"]
    if get_student_db(roll):
        return error_response("Student already exists.", 409)

    add_student_db(roll, data["name"].strip(), data["marks"])

    return jsonify({
        "message": "Student created successfully.",
        "student": student_response(get_student_db(roll)),
    }), 201


@app.route("/students/<int:roll>", methods=["GET"])
def get_student(roll):
    auth_error = api_login_required()
    if auth_error:
        return auth_error
    if not can_view_roll(roll):
        return error_response("You can only view your own record.", 403)

    student = get_student_db(roll)
    if not student:
        return error_response("Student not found.", 404)

    return jsonify({"student": student_response(student)}), 200


@app.route("/students/<int:roll>", methods=["PUT"])
def update_student(roll):
    auth_error = api_teacher_required()
    if auth_error:
        return auth_error

    student = get_student_db(roll)
    if not student:
        return error_response("Student not found.", 404)

    data = request.get_json(silent=True)
    validation_error = validate_student_payload(data, require_name=False, require_roll=False)

    if validation_error:
        return error_response(validation_error, 400)

    update_student_db(roll, data["marks"])

    return jsonify({
        "message": "Student updated successfully.",
        "student": student_response(get_student_db(roll)),
    }), 200


@app.route("/students/<int:roll>", methods=["DELETE"])
def delete_student(roll):
    auth_error = api_teacher_required()
    if auth_error:
        return auth_error

    student = get_student_db(roll)
    if not student:
        return error_response("Student not found.", 404)

    delete_student_db(roll)
    return jsonify({"message": "Student deleted successfully."}), 200


@app.route("/topper", methods=["GET"])
def get_topper():
    auth_error = api_teacher_required()
    if auth_error:
        return auth_error

    topper = get_topper_student(get_all_students_db())
    if not topper:
        return jsonify({"topper": None, "message": "No students found."}), 200

    return jsonify({"topper": student_response(topper)}), 200


@app.route("/average", methods=["GET"])
def get_average():
    auth_error = api_teacher_required()
    if auth_error:
        return auth_error

    students = get_all_students_db()
    return jsonify({
        "student_count": len(students),
        "average_percentage": calculate_class_average(students),
    }), 200


@app.route("/failures", methods=["GET"])
def get_failures():
    auth_error = api_teacher_required()
    if auth_error:
        return auth_error

    students = get_all_students_db()
    failures = [
        student
        for student in students
        if calculate_result(student["marks"])["grade"] == "Fail"
    ]
    return jsonify({
        "count": len(failures),
        "failures": students_response(failures),
    }), 200


@app.route("/analytics-data", methods=["GET"])
def get_analytics_data():
    auth_error = api_teacher_required()
    if auth_error:
        return auth_error
    return jsonify(analytics_context()), 200


if __name__ == "__main__":
    create_table()
    app.run(debug=False)
