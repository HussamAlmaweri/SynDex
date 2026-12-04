import sqlite3

DATABASE = "syndex.db"


def get_connection():
    return sqlite3.connect(DATABASE)


def initialize_database():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            due_date TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Not Started'
            )
            """)

    cursor.execute("PRAGMA table_info(tasks)")
    existing_columns = [column[1] for column in cursor.fetchall()]

    if "source" not in existing_columns:
        cursor.execute(
            "ALTER TABLE tasks ADD COLUMN source TEXT NOT NULL DEFAULT 'manual'"
        )

    if "canvas_uid" not in existing_columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN canvas_uid TEXT")

    if "description" not in existing_columns:
        cursor.execute("ALTER TABLE tasks ADD COLUMN description TEXT")

    if "priority" not in existing_columns:
        cursor.execute("""
            ALTER TABLE tasks
            ADD COLUMN priority TEXT NOT NULL DEFAULT 'Medium'
        """)

    if "estimated_hours" not in existing_columns:
        cursor.execute("""
            ALTER TABLE tasks
            ADD COLUMN estimated_hours REAL NOT NULL DEFAULT 1.0
        """)

    cursor.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_tasks_canvas_uid
        ON tasks(canvas_uid)
    """)

    connection.commit()
    connection.close()


if __name__ == "__main__":
    initialize_database()
    print("Syndex database initalized successfully.")
