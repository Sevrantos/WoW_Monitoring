import logging
from typing import Optional
from contextlib import contextmanager

import psycopg2
from psycopg2 import pool

from src.config.database import DatabaseConfig
from src.database.schema import CREATE_TABLES_SQL

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Менеджер підключень до PostgreSQL."""

    def __init__(self, config: DatabaseConfig, min_conn: int = 1, max_conn: int = 10):
        self.config = config
        self._pool: Optional[pool.ThreadedConnectionPool] = None
        self.min_conn = min_conn
        self.max_conn = max_conn

    def connect(self) -> None:
        self._pool = pool.ThreadedConnectionPool(
            self.min_conn, self.max_conn,
            host=self.config.host,
            port=self.config.port,
            database=self.config.database,
            user=self.config.user,
            password=self.config.password
        )
        logger.info(f"БД підключено: {self.config.database}")

    def disconnect(self) -> None:
        if self._pool:
            self._pool.closeall()
            logger.info(" БД відключено")

    @contextmanager
    def get_connection(self):
        conn = None
        try:
            conn = self._pool.getconn()
            yield conn
        finally:
            if conn:
                self._pool.putconn(conn)

    def init_database(self) -> None:
        with self.get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(CREATE_TABLES_SQL)
                conn.commit()
        logger.info("Таблиці створено")
