from src.database.manager import DatabaseManager


class CheckedRunRepository:
    def __init__(self, db: DatabaseManager):
        self.db = db

    def is_checked(self, run_url: str) -> bool:
        query = "SELECT 1 FROM checked_runs WHERE run_url = %s"
        with self.db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query, (run_url,))
                return cursor.fetchone() is not None

    def mark_as_checked(self, run_url: str) -> None:
        query = "INSERT INTO checked_runs (run_url) VALUES (%s) ON CONFLICT (run_url) DO NOTHING"
        with self.db.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query, (run_url,))
                conn.commit()
