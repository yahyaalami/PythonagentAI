import json
import logging
from typing import Optional
import sqlite3
from pathlib import Path

import aiosqlite
import pandas as pd

from terminal_colors import TerminalColors as tc
from utilities import Utilities

# Correct DB path relative to shared/
DATA_BASE = "database/data-generator/contoso-sales.db"

logging.basicConfig(level=logging.ERROR)
logger = logging.getLogger(__name__)

class SalesData:
    conn: Optional[aiosqlite.Connection]

    def __init__(self, utilities: Utilities) -> None:
        self.conn = None
        self.utilities = utilities

    # ------------------------------------------------------------------
    # Internal: get DB path with guard
    # ------------------------------------------------------------------
    def _db_path(self) -> Path:
        db_path = self.utilities.shared_files_path / DATA_BASE
        if not db_path.exists():
            raise FileNotFoundError(
                f"SQLite DB not found at: {db_path}\n"
                "Check that the file exists and path is correct."
            )
        return db_path

    # ------------------------------------------------------------------
    # Async methods
    # ------------------------------------------------------------------
    async def connect(self) -> None:
        """Open a connection to the local SQLite database file."""
        try:
            self.conn = await aiosqlite.connect(str(self._db_path()))
            logger.debug(f"Opened database at: {self._db_path()}")
        except Exception as e:
            logger.exception("Failed to open database file", exc_info=e)
            self.conn = None

    async def close(self) -> None:
        """Close the async SQLite connection."""
        if self.conn:
            await self.conn.close()
            logger.debug("Database connection closed.")

    async def _get_table_names(self) -> list[str]:
        async with self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table';"
        ) as tables:
            return [
                row[0]
                for row in await tables.fetchall()
                if row[0] != "sqlite_sequence"
            ]

    async def _get_column_info(self, table_name: str) -> list[str]:
        async with self.conn.execute(f"PRAGMA table_info('{table_name}');") as cols:
            return [f"{col[1]}: {col[2]}" async for col in cols]

    # ------------------------------------------------------------------
    # Async: fetch sales data with arbitrary SQL
    # ------------------------------------------------------------------
    async def async_fetch_sales_data_using_sqlite_query(
        self, sqlite_query: str
    ) -> str:
        print(f"\n{tc.BLUE}Function Call Tools: async_fetch_sales_data_using_sqlite_query{tc.RESET}\n")
        print(f"{tc.BLUE}Executing query: {sqlite_query}{tc.RESET}\n")

        try:
            async with self.conn.execute(sqlite_query) as cursor:
                rows = await cursor.fetchall()
                columns = [d[0] for d in cursor.description]

            if not rows:
                return json.dumps("The query returned no results. Try a different question.")

            df = pd.DataFrame(rows, columns=columns)
            return df.to_json(index=False, orient="split")

        except Exception as e:
            return json.dumps({"SQLite query failed with error": str(e), "query": sqlite_query})

    # ------------------------------------------------------------------
    # Helper: detect actual sales table
    # ------------------------------------------------------------------
    def _detect_sales_table(self, conn, tables: list[str]) -> str:
        wanted = {"region", "product_type", "main_category", "year"}
        cur = conn.cursor()
        for t in tables:
            cur.execute(f"PRAGMA table_info('{t}');")
            cols = {row[1].lower() for row in cur.fetchall()}
            if wanted & cols:  # at least one overlap
                return t
        return tables[0] if tables else ""

    # ------------------------------------------------------------------
    # Sync: get database schema info
    # ------------------------------------------------------------------
    def get_database_info_sync(self) -> str:
        conn = sqlite3.connect(str(self._db_path()))
        try:
            parts = []
            cursor = conn.cursor()

            # List all tables
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = [r[0] for r in cursor.fetchall() if r[0] != "sqlite_sequence"]
            parts.append("Tables: " + ", ".join(tables))

            sales_tbl = self._detect_sales_table(conn, tables)
            parts.append(f"Using sales table: {sales_tbl}")

            # Schema
            cursor.execute(f"PRAGMA table_info('{sales_tbl}');")
            cols = [f"{col[1]}: {col[2]}" for col in cursor.fetchall()]
            parts.append(f"Table {sales_tbl} Schema: Columns: {', '.join(cols)}")

            # Distinct values with guards
            def distinct(col):
                try:
                    cursor.execute(f"SELECT DISTINCT {col} FROM {sales_tbl} ORDER BY {col};")
                    return [str(r[0]) for r in cursor.fetchall()]
                except sqlite3.OperationalError:
                    return []

            regions = distinct("region")
            ptypes = distinct("product_type")
            cats   = distinct("main_category")
            years  = distinct("year")

            if regions: parts.append("Regions: " + ", ".join(regions))
            if ptypes:  parts.append("Product Types: " + ", ".join(ptypes))
            if cats:    parts.append("Product Categories: " + ", ".join(cats))
            if years:   parts.append("Reporting Years: " + ", ".join(years))

            return "\n".join(parts) + "\n\n"

        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Sync: fetch sales data with arbitrary SQL
    # ------------------------------------------------------------------
    def fetch_sales_data_sync(self, sqlite_query: str) -> str:
        print(f"\n{tc.BLUE}Function Call Tools: fetch_sales_data_sync{tc.RESET}\n")
        print(f"{tc.BLUE}Executing query: {sqlite_query}{tc.RESET}\n")

        conn = sqlite3.connect(str(self._db_path()))
        conn.row_factory = sqlite3.Row
        try:
            cursor = conn.execute(sqlite_query)
            rows = cursor.fetchall()
            if not rows:
                return json.dumps("The query returned no results. Try a different question.")

            df = pd.DataFrame([tuple(row) for row in rows], columns=rows[0].keys())
            return df.to_json(index=False, orient="split")

        except Exception as e:
            return json.dumps({"SQLite query failed with error": str(e), "query": sqlite_query})

        finally:
            conn.close()
