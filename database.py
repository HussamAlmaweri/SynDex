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

    connection.commit()
    connection.close()

if __name__ == "__main__":
    initialize_database()
    print("Syndex database initalized successfully.")