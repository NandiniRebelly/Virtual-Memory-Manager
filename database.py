import sqlite3
from datetime import datetime

from werkzeug.security import generate_password_hash, check_password_hash


class Database:

    def __init__(self):
        self.db_name = "virtual_memory.db"
        self.create_tables()

    def connect(self):
        conn = sqlite3.connect(self.db_name)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def create_tables(self):

        conn = self.connect()
        cur = conn.cursor()

        cur.execute("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT
        )
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS page_history(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            username TEXT,
            page INTEGER,
            algorithm TEXT,
            status TEXT,
            page_faults INTEGER,
            thrashing TEXT,
            timestamp TEXT,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
        """)

        conn.commit()
        conn.close()

    # ------------------------------------------------------------------
    # Users / Authentication
    # ------------------------------------------------------------------

    def create_user(self, username, password):
        """Returns True on success, False if the username is already taken."""

        conn = self.connect()
        cur = conn.cursor()

        try:
            cur.execute(
                "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                (
                    username,
                    generate_password_hash(password),
                    datetime.now().strftime("%d-%m-%Y %H:%M:%S"),
                ),
            )
            conn.commit()
            return True

        except sqlite3.IntegrityError:
            return False

        finally:
            conn.close()

    def verify_user(self, username, password):
        """Returns the user id if credentials are valid, otherwise None."""

        conn = self.connect()
        cur = conn.cursor()

        cur.execute(
            "SELECT id, password_hash FROM users WHERE username = ?", (username,)
        )
        row = cur.fetchone()

        conn.close()

        if row and check_password_hash(row[1], password):
            return row[0]

        return None

    # ------------------------------------------------------------------
    # Page access history
    # ------------------------------------------------------------------

    def save_access(self, page, algorithm, status, page_faults, thrashing, user_id, username):

        conn = self.connect()
        cur = conn.cursor()

        cur.execute(
            """
            INSERT INTO page_history
            (user_id, username, page, algorithm, status, page_faults, thrashing, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                username,
                page,
                algorithm,
                status,
                page_faults,
                thrashing,
                datetime.now().strftime("%d-%m-%Y %H:%M:%S"),
            ),
        )

        conn.commit()
        conn.close()

    def get_history(self, user_id):

        return self.filter_history(user_id)

    def filter_history(self, user_id, page=None, algorithm=None, status=None):
        """History rows for a single user, optionally filtered."""

        conn = self.connect()
        cur = conn.cursor()

        query = """
        SELECT page, algorithm, status, page_faults, thrashing, timestamp
        FROM page_history
        WHERE user_id = ?
        """
        params = [user_id]

        if page is not None:
            query += " AND page = ?"
            params.append(page)

        if algorithm:
            query += " AND UPPER(algorithm) = UPPER(?)"
            params.append(algorithm)

        if status:
            query += " AND UPPER(status) LIKE UPPER(?)"
            params.append(f"%{status}%")

        query += " ORDER BY id DESC"

        cur.execute(query, params)
        rows = cur.fetchall()

        conn.close()

        return rows

    def clear_history(self, user_id):

        conn = self.connect()
        cur = conn.cursor()

        cur.execute("DELETE FROM page_history WHERE user_id = ?", (user_id,))

        conn.commit()
        conn.close()

    # ------------------------------------------------------------------
    # Analytics
    # ------------------------------------------------------------------

    def total_requests(self, user_id):

        conn = self.connect()
        cur = conn.cursor()

        cur.execute("SELECT COUNT(*) FROM page_history WHERE user_id = ?", (user_id,))
        count = cur.fetchone()[0]

        conn.close()

        return count

    def count_status(self, user_id, status):

        conn = self.connect()
        cur = conn.cursor()

        cur.execute(
            "SELECT COUNT(*) FROM page_history WHERE user_id = ? AND status = ?",
            (user_id, status),
        )
        count = cur.fetchone()[0]

        conn.close()

        return count

    def top_pages(self, user_id):

        conn = self.connect()
        cur = conn.cursor()

        cur.execute(
            """
            SELECT page, COUNT(*) as total
            FROM page_history
            WHERE user_id = ?
            GROUP BY page
            ORDER BY total DESC
            LIMIT 5
            """,
            (user_id,),
        )
        rows = cur.fetchall()

        conn.close()

        return rows
