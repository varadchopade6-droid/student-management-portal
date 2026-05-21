import json
import sqlite3

from werkzeug.security import generate_password_hash

DATABASE_NAME = "students.db"


def connect_db():
    """Open and return a connection to the SQLite database."""
    return sqlite3.connect(DATABASE_NAME)


def create_table():
    """Create required tables and seed the default teacher account."""
    conn = connect_db()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS students (
                roll INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                marks TEXT NOT NULL
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('teacher', 'student')),
                student_roll INTEGER,
                FOREIGN KEY(student_roll) REFERENCES students(roll)
            )
        """)
        conn.commit()
        _migrate_marks_to_subjects(conn)
        _create_default_teacher(conn)
    finally:
        conn.close()


def _create_default_teacher(conn):
    """Create a default teacher login for first-time testing."""
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE username = ?", ("admin",))

    if cursor.fetchone() is None:
        cursor.execute(
            """
            INSERT INTO users (username, password_hash, role, student_roll)
            VALUES (?, ?, ?, ?)
            """,
            ("admin", generate_password_hash("admin123"), "teacher", None)
        )
        conn.commit()


def _migrate_marks_to_subjects(conn):
    """Convert old comma-separated marks into subject-wise JSON marks."""
    cursor = conn.cursor()
    cursor.execute("SELECT roll, marks FROM students")

    for roll, marks_text in cursor.fetchall():
        try:
            parsed = json.loads(marks_text)
        except json.JSONDecodeError:
            parsed = None

        if isinstance(parsed, dict):
            continue

        marks = [
            int(mark)
            for mark in marks_text.split(",")
            if mark.strip()
        ]
        subject_marks = {
            f"Subject {index + 1}": mark
            for index, mark in enumerate(marks)
        }
        cursor.execute(
            "UPDATE students SET marks = ? WHERE roll = ?",
            (json.dumps(subject_marks), roll)
        )

    conn.commit()


def _format_student(row):
    """Convert a database row into a student dictionary."""
    if row is None:
        return None

    roll, name, marks_text = row
    return {
        "roll": roll,
        "name": name,
        "marks": _parse_marks(marks_text)
    }


def _parse_marks(marks_text):
    """Convert stored marks text into a subject-to-mark dictionary."""
    try:
        parsed = json.loads(marks_text)
    except json.JSONDecodeError:
        parsed = None

    if isinstance(parsed, dict):
        return {str(subject): int(mark) for subject, mark in parsed.items()}

    marks = [int(mark) for mark in marks_text.split(",") if mark.strip()]
    return {
        f"Subject {index + 1}": mark
        for index, mark in enumerate(marks)
    }


def _format_marks(marks):
    """Convert marks into JSON text for SQLite storage."""
    if isinstance(marks, dict):
        subject_marks = marks
    else:
        subject_marks = {
            f"Subject {index + 1}": mark
            for index, mark in enumerate(marks)
        }

    return json.dumps(subject_marks)


def add_student_db(roll, name, marks):
    """Add a new student or replace an existing student with the same roll number."""
    conn = connect_db()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT OR REPLACE INTO students (roll, name, marks)
            VALUES (?, ?, ?)
            """,
            (roll, name, _format_marks(marks))
        )
        conn.commit()
    finally:
        conn.close()


def get_student_db(roll):
    """Return one student by roll number, or None if no student exists."""
    conn = connect_db()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT roll, name, marks FROM students WHERE roll = ?",
            (roll,)
        )
        return _format_student(cursor.fetchone())
    finally:
        conn.close()


def get_all_students_db():
    """Return all students ordered by roll number."""
    conn = connect_db()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT roll, name, marks FROM students ORDER BY roll")
        return [_format_student(row) for row in cursor.fetchall()]
    finally:
        conn.close()


def update_student_db(roll, marks):
    """Update the marks for an existing student by roll number."""
    conn = connect_db()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE students SET marks = ? WHERE roll = ?",
            (_format_marks(marks), roll)
        )
        conn.commit()
    finally:
        conn.close()


def delete_student_db(roll):
    """Delete a student and any linked student user by roll number."""
    conn = connect_db()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM users WHERE student_roll = ?", (roll,))
        cursor.execute("DELETE FROM students WHERE roll = ?", (roll,))
        conn.commit()
    finally:
        conn.close()


def add_user_db(username, password, role, student_roll=None):
    """Create a user with a hashed password."""
    conn = connect_db()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO users (username, password_hash, role, student_roll)
            VALUES (?, ?, ?, ?)
            """,
            (username, generate_password_hash(password), role, student_roll)
        )
        conn.commit()
    finally:
        conn.close()


def get_user_by_username_db(username):
    """Return a user by username, or None if it does not exist."""
    conn = connect_db()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, username, password_hash, role, student_roll
            FROM users
            WHERE username = ?
            """,
            (username,)
        )
        row = cursor.fetchone()
    finally:
        conn.close()

    if row is None:
        return None

    user_id, username, password_hash, role, student_roll = row
    return {
        "id": user_id,
        "username": username,
        "password_hash": password_hash,
        "role": role,
        "student_roll": student_roll
    }


def get_user_by_id_db(user_id):
    """Return a user by id, or None if it does not exist."""
    conn = connect_db()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, username, password_hash, role, student_roll
            FROM users
            WHERE id = ?
            """,
            (user_id,)
        )
        row = cursor.fetchone()
    finally:
        conn.close()

    if row is None:
        return None

    user_id, username, password_hash, role, student_roll = row
    return {
        "id": user_id,
        "username": username,
        "password_hash": password_hash,
        "role": role,
        "student_roll": student_roll
    }
