from datetime import datetime, date
from zoneinfo import ZoneInfo
from icalendar import Calendar
from database import get_connection


def parse_canvas_calendar(ics_data):
    calendar = Calendar.from_ical(ics_data)
    assignments = []

    for event in calendar.walk("VEVENT"):
        uid = str(event.get("UID", "")).strip()
        title = str(event.get("SUMMARY", "")).strip()
        description = str(event.get("DESCRIPTION", ""))

        due = event.decoded("DTSTART", None)

        if not uid or not title or due is None:
            continue

        if isinstance(due, datetime):
            if due.tzinfo is not None:
                due = due.astimezone(ZoneInfo("America/Detroit"))
            due_date = due.date().isoformat()
        elif isinstance(due, date):
            due_date = due.isoformat()
        else:
            continue

        assignments.append(
            {
                "canvas_uid": uid,
                "title": title,
                "due_date": due_date,
                "description": description,
                "source": "canvas",
            }
        )

    return assignments


def save_canvas_assignments(assignments):
    connection = get_connection()
    cursor = connection.cursor()

    added = 0
    updated = 0

    try:
        for assignment in assignments:
            cursor.execute(
                """
                SELECT id, title, due_date, description
                FROM tasks
                WHERE canvas_uid = ?
            """,
                (assignment["canvas_uid"],),
            )

            existing = cursor.fetchone()

            if existing is None:
                cursor.execute(
                    """
                    INSERT INTO tasks
                    (title, due_date, description, source, canvas_uid)
                    VALUES (?, ?, ?, ?, ?)
                """,
                    (
                        assignment["title"],
                        assignment["due_date"],
                        assignment["description"],
                        "canvas",
                        assignment["canvas_uid"],
                    ),
                )
                added += 1
            else:
                cursor.execute(
                    """
                    UPDATE tasks
                    SET title = ?, due_date = ?, description = ?
                    WHERE id = ?
                """,
                    (
                        assignment["title"],
                        assignment["due_date"],
                        assignment["description"],
                        existing[0],
                    ),
                )

                if (
                    existing[1] != assignment["title"]
                    or existing[2] != assignment["due_date"]
                    or existing[3] != assignment["description"]
                ):
                    updated += 1

        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    return added, updated
