import calendar
import sqlite3
from datetime import date

from flask import Flask, render_template, request, redirect, url_for
from database import initialize_database, get_connection

app = Flask(__name__)

initialize_database()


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

    tasks = connection.execute(
        "SELECT * FROM tasks ORDER BY due_date"
    ).fetchall()

    connection.close()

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
        today=today
    )



@app.route("/add", methods=["POST"])
def add_task():
    title = request.form["title"]
    due_date = request.form["due_date"]

    connection = get_connection()
    connection.execute(
        "INSERT INTO tasks (title, due_date) VALUES (?, ?)",
        (title, due_date)
    )
    connection.commit()
    connection.close()

    return redirect(url_for("home"))


@app.route("/update/<int:task_id>", methods=["POST"])
def update_task(task_id):
    connection = get_connection()

    connection.execute(
        "UPDATE tasks SET status = ? WHERE id = ?",
        ("Completed", task_id)
    )

    connection.commit()
    connection.close()

    return redirect(url_for("home"))


@app.route("/delete/<int:task_id>", methods=["POST"])
def delete_task(task_id):
    connection = get_connection()

    connection.execute(
        "DELETE FROM tasks WHERE id = ?",
        (task_id,)
    )

    connection.commit()
    connection.close()

    return redirect(url_for("home"))



@app.route("/edit/<int:task_id>", methods=["GET", "POST"])
def edit_task(task_id):
    connection = get_connection()
    connection.row_factory = __import__("sqlite3").Row

    if request.method == "POST":
        title = request.form["title"]
        due_date = request.form["due_date"]

        connection.execute(
            "UPDATE tasks SET title = ?, due_date = ? WHERE id = ?",
            (title, due_date, task_id)
        )

        connection.commit()
        connection.close()

        return redirect(url_for("home"))

    task = connection.execute(
        "SELECT * FROM tasks WHERE id = ?",
        (task_id,)
    ).fetchone()

    connection.close()

    if task is None:
        return "Assignment not found", 404

    return render_template("edit.html", task=task)




if __name__ == "__main__":
    app.run(debug=True)
