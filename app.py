import calendar
import sqlite3
import os
import threading
import time

from datetime import date
from flask import Flask, render_template, request, redirect, url_for, session
from database import initialize_database, get_connection
from urllib.request import urlopen, Request
from urllib.parse import urlparse
from urllib.error import URLError
from canvas_importer import parse_canvas_calendar, save_canvas_assignments
from study_scheduler import generate_study_schedule
from dotenv import load_dotenv
from supabase_client import get_supabase
from flask_session import Session

app = Flask(__name__)
load_dotenv()
app.config["SECRET_KEY"] = os.environ["FLASK_SECRET_KEY"]
app.config["SESSION_TYPE"] = "filesystem"
app.config["SESSION_PERMANENT"] = False
Session(app)
initialize_database()


def return_to_calendar():
    value = request.form.get("return_to", "")
    try:
        year, month = map(int, value.split("-"))
        if 1 <= year <= 9999 and 1 <= month <= 12:
            return redirect(url_for("home", year=year, month=month))
    except (ValueError, TypeError):
        pass

    return redirect(url_for("home"))


def auto_sync_canvas():
    feed_url = os.getenv("CANVAS_FEED_URL", "").strip()

    if not feed_url:
        return

    parsed_url = urlparse(feed_url)

    if (
        parsed_url.scheme != "https"
        or parsed_url.hostname != "canvas.umd.umich.edu"
        or parsed_url.username is not None
        or parsed_url.password is not None
        or parsed_url.port not in (None, 443)
    ):
        print("Canvas auto-sync: invalid feed URL.")
        return

    try:
        canvas_request = Request(feed_url, headers={"User-Agent": "Syndex/1.0"})

        with urlopen(canvas_request, timeout=15) as response:
            ics_data = response.read(5_000_001)

        if len(ics_data) > 5_000_000:
            raise ValueError("Canvas feed is too large.")

        assignments = parse_canvas_calendar(ics_data)
        added, updated = save_canvas_assignments(assignments)

        print(f"Canvas auto-sync complete: " f"{added} added, {updated} updated.")

    except Exception as error:
        print(f"Canvas auto-sync failed: {type(error).__name__}")


def canvas_sync_loop():
    while True:
        auto_sync_canvas()
        time.sleep(24 * 60 * 60)


@app.before_request
def require_login():
    public_routes = {"login", "signup", "static"}

    if request.endpoint not in public_routes and "user_id" not in session:
        return redirect(url_for("login"))


@app.route("/")
def home():
    # Get the month and year from the URL
    today = date.today()
    year = request.args.get("year", default=today.year, type=int)
    month = request.args.get("month", default=today.month, type=int)

    # Prevent invalid month values
    if month < 1 or month > 12 or year < 1 or year > 9999:
        return "Invalid calendar date", 400

    # Load assignments from SQLite
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    tasks = connection.execute("SELECT * FROM tasks ORDER BY due_date").fetchall()

    connection.close()

    total_tasks = len(tasks)

    completed_tasks = sum(1 for task in tasks if task["status"] == "Completed")

    remaining_tasks = total_tasks - completed_tasks
    upcoming_tasks = [
        task
        for task in tasks
        if task["status"] != "Completed" and task["due_date"] >= today.isoformat()
    ][:5]

    progress_percentage = (
        round((completed_tasks / total_tasks) * 100) if total_tasks > 0 else 0
    )

    # Organize assignments by due date
    tasks_by_date = {}

    for task in tasks:
        due_date = task["due_date"]
        tasks_by_date.setdefault(due_date, []).append(task)

    # Generate weeks for the calendar
    cal = calendar.Calendar(firstweekday=6)
    weeks = cal.monthdatescalendar(year, month)

    # Calculate previous and next months
    previous_year = year if month > 1 else year - 1
    previous_month = month - 1 if month > 1 else 12

    next_year = year if month < 12 else year + 1
    next_month = month + 1 if month < 12 else 1

    return render_template(
        "index.html",
        upcoming_tasks=upcoming_tasks,
        total_tasks=total_tasks,
        completed_tasks=completed_tasks,
        remaining_tasks=remaining_tasks,
        progress_percentage=progress_percentage,
        tasks=tasks,
        tasks_by_date=tasks_by_date,
        weeks=weeks,
        month_name=calendar.month_name[month],
        year=year,
        month=month,
        previous_year=previous_year,
        previous_month=previous_month,
        next_year=next_year,
        next_month=next_month,
        today=today,
    )


@app.route("/add", methods=["POST"])
def add_task():
    title = request.form["title"]
    due_date = request.form["due_date"]

    connection = get_connection()
    cursor = connection.cursor()

    priority = request.form.get("priority", "Medium")
    estimated_hours = float(request.form.get("estimated_hours", 1))

    cursor.execute(
        """
        INSERT INTO tasks (title, due_date, priority, estimated_hours)
        VALUES (?, ?, ?, ?)
    """,
        (title, due_date, priority, estimated_hours),
    )

    connection.commit()
    connection.close()

    return redirect(url_for("home"))


@app.route("/update/<int:task_id>", methods=["POST"])
def update_task(task_id):
    connection = get_connection()

    connection.execute(
        "UPDATE tasks SET status = ? WHERE id = ?", ("Completed", task_id)
    )

    connection.commit()
    connection.close()

    return return_to_calendar()


@app.route("/delete/<int:task_id>", methods=["POST"])
def delete_task(task_id):
    connection = get_connection()

    connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))

    connection.commit()
    connection.close()

    return return_to_calendar()


@app.route("/edit/<int:task_id>", methods=["GET", "POST"])
def edit_task(task_id):
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    if request.method == "POST":
        title = request.form["title"]
        due_date = request.form["due_date"]
        priority = request.form.get("priority", "Medium")
        estimated_hours = float(request.form.get("estimated_hours", 1))
        connection.execute(
            """
            UPDATE tasks
            SET title = ?, due_date = ?, priority = ?, estimated_hours = ?
            WHERE id = ?
            """,
            (title, due_date, priority, estimated_hours, task_id),
        )
        connection.commit()
        connection.close()

        return return_to_calendar()

    task = connection.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()

    connection.close()

    if task is None:
        return "Assignment not found", 404

    return render_template("edit.html", task=task)


@app.route("/import-canvas", methods=["POST"])
def import_canvas():
    feed_url = request.form.get("canvas_url", "").strip()

    parsed_url = urlparse(feed_url)

    if (
        parsed_url.scheme != "https"
        or parsed_url.hostname != "canvas.umd.umich.edu"
        or parsed_url.username is not None
        or parsed_url.password is not None
        or parsed_url.port not in (None, 443)
    ):
        return "Invalid Canvas calendar URL.", 400

    try:
        canvas_request = Request(feed_url, headers={"User-Agent": "Syndex/1.0"})

        with urlopen(canvas_request, timeout=15) as response:
            ics_data = response.read(5_000_001)

        if len(ics_data) > 5_000_000:
            return "Canvas calendar feed is too large.", 400

        assignments = parse_canvas_calendar(ics_data)
        added, updated = save_canvas_assignments(assignments)

        return (
            f"Canvas import complete! "
            f"Added: {added}, Updated: {updated}. "
            f'<a href="{url_for("home")}">Back to Calendar</a>'
        )

    except (URLError, ValueError) as error:
        return "Could not import Canvas calendar. Check the URL and try again.", 400


@app.route("/study-schedule", methods=["GET", "POST"])
def study_schedule():
    schedule = None
    warnings = []
    hours_per_day = 2

    if request.method == "POST":
        try:
            hours_per_day = float(request.form["hours_per_day"])

            if not 0 < hours_per_day <= 24:
                raise ValueError("Invalid study hours")

            connection = get_connection()
            connection.row_factory = sqlite3.Row
            tasks = connection.execute(
                "SELECT * FROM tasks ORDER BY due_date"
            ).fetchall()
            connection.close()

            schedule, warnings = generate_study_schedule(tasks, hours_per_day)

        except ValueError:
            warnings = ["Enter a valid number of study hours (0–24)."]

    overdue_warnings = [
        warning for warning in warnings if warning.endswith(" is overdue.")
    ]

    scheduling_warnings = [
        warning for warning in warnings if not warning.endswith(" is overdue.")
    ]

    return render_template(
        "study_schedule.html",
        schedule=schedule,
        overdue_warnings=overdue_warnings,
        scheduling_warnings=scheduling_warnings,
        hours_per_day=hours_per_day,
    )


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        email = request.form["email"].strip()
        password = request.form["password"]

        try:
            supabase = get_supabase()
            supabase.auth.sign_up({"email": email, "password": password})

            return (
                "Signup request submitted. " "Check your email for a confirmation link."
            )

        except Exception:
            return "Signup failed. Please check your information and try again.", 400

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip()
        password = request.form["password"]

        try:
            supabase = get_supabase()

            response = supabase.auth.sign_in_with_password(
                {"email": email, "password": password}
            )

            if response.user and response.session:
                session.clear()
                session["user_id"] = response.user.id

                return redirect(url_for("home"))

        except Exception as error:
            print(f"Login error: {type(error).__name__} - {error}")
            return "Login failed. Check the Flask terminal.", 401

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    if os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        sync_thread = threading.Thread(target=canvas_sync_loop, daemon=True)
        sync_thread.start()

    app.run(debug=True)
