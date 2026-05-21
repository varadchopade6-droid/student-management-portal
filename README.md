# Student Management Portal

A Flask + SQLite role-based student management portal with secure login, teacher/student roles, subject-wise marks, analytics, HTML pages, and JSON API routes.



## What The App Does

Teachers can manage all student records, update subject-wise marks, delete records, and view class analytics. Students can log in and view only their own result record.

Default teacher login for local testing:

```text
Username: admin
Password: admin123
```



## Features

- Teacher and student login/logout
- Passwords stored as hashes, not plaintext
- Teacher role can add, search, update, delete, and view all students
- Student role can view only its linked student record
- Subject-wise marks, for example `Math: 90, Science: 85`
- Automatic migration from older flat marks to subject-wise marks
- Dashboard analytics with lightweight CSS charts
- Class average, topper, grade distribution, and subject performance
- Responsive HTML/CSS interface
- JSON API routes protected by role checks



## Tech Stack

- Python
- Flask
- Jinja2 templates
- SQLite
- Werkzeug password hashing
- HTML/CSS


















## Folder Structure

```text
result tracker/
|-- app.py
|-- database.py
|-- students.db
|-- README.md
|-- templates/
|   |-- base.html
|   |-- login.html
|   |-- index.html
|   |-- student_dashboard.html
|   |-- add_student.html
|   |-- search_student.html
|   |-- update_student.html
|   |-- delete_student.html
|   |-- students_list.html
|   |-- topper.html
|   |-- average.html
|   |-- analytics.html
|   `-- error.html
`-- static/
    `-- css/
        `-- style.css
```

## How To Run Locally

Install Flask:

```bash
pip install flask
```

Optionally set a secret key:

```bash
set FLASK_SECRET_KEY=your-secret-key
```

Run the app:

```bash
python app.py
```

Open:

```text
http://127.0.0.1:5000
```
## Screenshots

### Login Page
![Login Page](screenshots/login_page.png)

### Teacher Dashboard
![Teacher Dashboard](screenshots/teacher_dashboard.png)

### Analytics Page
![Analytics Page](screenshots/analytics.png)

### Student Dashboard
![Student Dashboard](screenshots/student_dash.png)

## Notes About Flask, SQLite, And CRUD

- `app.py` contains Flask routes, authentication checks, validation, and UI/API response formatting.
- `database.py` contains SQLite table creation and all database helper functions.
- SQLite stores students and users locally in `students.db`.
- The app demonstrates CRUD: create, read, update, and delete student records.
- Passwords are hashed with Werkzeug before saving.
- Subject-wise marks are stored as JSON text in SQLite.
- Existing flat marks are migrated into `Subject 1`, `Subject 2`, etc. when the app initializes.

## Web Routes

| Route | Access | Description |
| --- | --- | --- |
| `/login` | Public | Login page |
| `/logout` | Logged in | Logout |
| `/` | Teacher/student | Role-aware dashboard |
| `/add` | Teacher | Add student and optional student login |
| `/search` | Teacher/student | Search student, student limited to own roll |
| `/update` | Teacher | Update subject-wise marks |
| `/delete` | Teacher | Delete student |
| `/view-students` | Teacher | View all student records |
| `/view-topper` | Teacher | View topper student |
| `/view-average` | Teacher | View class average |
| `/analytics` | Teacher | View chart-style analytics |
| `/my-record` | Student | View own record |

## API Routes

| Method | Route | Access | Description |
| --- | --- | --- | --- |
| `GET` | `/api` | Public | API route overview |
| `GET` | `/students` | Teacher/student | Teacher gets all, student gets own record |
| `POST` | `/students` | Teacher | Add a student |
| `GET` | `/students/<roll>` | Teacher/student | Teacher can view all, student only own roll |
| `PUT` | `/students/<roll>` | Teacher | Update student marks |
| `DELETE` | `/students/<roll>` | Teacher | Delete one student |
| `GET` | `/topper` | Teacher | Fetch topper student |
| `GET` | `/average` | Teacher | Fetch class average percentage |
| `GET` | `/failures` | Teacher | Fetch failed students |
| `GET` | `/analytics-data` | Teacher | Fetch analytics data as JSON |

## Example API Request

```bash
curl -X POST http://127.0.0.1:5000/students \
  -H "Content-Type: application/json" \
  -d "{\"roll\": 1, \"name\": \"Aarav Sharma\", \"marks\": {\"Math\": 92, \"Science\": 88, \"English\": 95}}"
```

Example response:

```json
{
  "message": "Student created successfully.",
  "student": {
    "roll": 1,
    "name": "Aarav Sharma",
    "marks": {
      "Math": 92,
      "Science": 88,
      "English": 95
    },
    "result": {
      "total": 275,
      "percentage": 91.67,
      "grade": "A"
    }
  }
}
```

## Validation Rules

- Roll number must be a positive integer.
- Name cannot be empty.
- Marks must be integers between `0` and `100`.
- Web form marks use `Subject: Mark` format, separated by commas.
- Students cannot view or change another student record.

