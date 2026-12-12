"""SQLite persistence layer with full CRUD support.

``Database`` owns the connection and schema. ``BaseRepository`` holds the
shared CRUD logic, and ``PropertyRepository`` and ``PredictionRepository``
inherit from it for their own tables.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from house_price.config import DB_PATH, FEATURES
from house_price.entities import Property
from house_price.exceptions import DatabaseError, RecordNotFoundError, ValidationError

SCHEMA = """
CREATE TABLE IF NOT EXISTS properties (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    title           TEXT    NOT NULL,
    location        TEXT    NOT NULL,
    property_type   TEXT    NOT NULL,
    bedrooms        INTEGER NOT NULL CHECK (bedrooms > 0),
    bathrooms       INTEGER NOT NULL CHECK (bathrooms > 0),
    size_sqm        REAL    NOT NULL CHECK (size_sqm > 0),
    year_built      INTEGER NOT NULL,
    parking_spaces  INTEGER NOT NULL DEFAULT 0,
    furnished       INTEGER NOT NULL DEFAULT 0,
    has_pool        INTEGER NOT NULL DEFAULT 0,
    has_security    INTEGER NOT NULL DEFAULT 0,
    price           REAL    NOT NULL CHECK (price > 0),
    created_at      TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS predictions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    location        TEXT    NOT NULL,
    property_type   TEXT    NOT NULL,
    bedrooms        INTEGER NOT NULL,
    bathrooms       INTEGER NOT NULL,
    size_sqm        REAL    NOT NULL,
    year_built      INTEGER NOT NULL,
    parking_spaces  INTEGER NOT NULL,
    furnished       INTEGER NOT NULL,
    has_pool        INTEGER NOT NULL,
    has_security    INTEGER NOT NULL,
    predicted_price REAL    NOT NULL,
    lower_bound     REAL    NOT NULL,
    upper_bound     REAL    NOT NULL,
    model_name      TEXT    NOT NULL,
    note            TEXT    NOT NULL DEFAULT '',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
"""


class Database:
    """Manages the SQLite connection and creates the schema."""

    def __init__(self, path: str | Path = DB_PATH) -> None:
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        # An in-memory database only lives as long as its connection, so keep one open.
        self._memory_conn = sqlite3.connect(":memory:", check_same_thread=False) if self.path == ":memory:" else None
        self.initialise()

    def _connect(self) -> sqlite3.Connection:
        if self._memory_conn is not None:
            return self._memory_conn
        conn = sqlite3.connect(self.path)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Yield a connection that commits on success and rolls back on error."""
        conn = self._connect()
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except sqlite3.Error as exc:
            conn.rollback()
            raise DatabaseError(f"Database operation failed: {exc}") from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            if self._memory_conn is None:
                conn.close()

    def initialise(self) -> None:
        """Create tables if they do not exist."""
        with self.connection() as conn:
            conn.executescript(SCHEMA)


class BaseRepository:
    """Generic CRUD operations for one table. Subclasses set ``table`` and ``columns``."""

    table: str = ""
    columns: list[str] = []

    def __init__(self, db: Database) -> None:
        self.db = db

    def _insert(self, values: dict[str, Any]) -> int:
        cols = [c for c in self.columns if c in values]
        sql = f"INSERT INTO {self.table} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})"
        with self.db.connection() as conn:
            cur = conn.execute(sql, [values[c] for c in cols])
            return int(cur.lastrowid)

    def _update(self, record_id: int, values: dict[str, Any]) -> None:
        cols = [c for c in self.columns if c in values]
        sql = f"UPDATE {self.table} SET {', '.join(f'{c} = ?' for c in cols)} WHERE id = ?"
        with self.db.connection() as conn:
            cur = conn.execute(sql, [values[c] for c in cols] + [record_id])
            if cur.rowcount == 0:
                raise RecordNotFoundError(f"No {self.table[:-1]} with id {record_id}")

    def get_row(self, record_id: int) -> dict[str, Any]:
        """Return one row as a dict or raise :class:`RecordNotFoundError`."""
        with self.db.connection() as conn:
            row = conn.execute(f"SELECT * FROM {self.table} WHERE id = ?", (record_id,)).fetchone()
        if row is None:
            raise RecordNotFoundError(f"No {self.table[:-1]} with id {record_id}")
        return dict(row)

    def list_rows(
        self,
        where: str = "",
        params: tuple[Any, ...] = (),
        order_by: str = "id DESC",
        limit: int | None = None,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        sql = f"SELECT * FROM {self.table}"
        if where:
            sql += f" WHERE {where}"
        sql += f" ORDER BY {order_by}"
        if limit is not None:
            sql += f" LIMIT {int(limit)} OFFSET {int(offset)}"
        with self.db.connection() as conn:
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def count(self, where: str = "", params: tuple[Any, ...] = ()) -> int:
        sql = f"SELECT COUNT(*) FROM {self.table}" + (f" WHERE {where}" if where else "")
        with self.db.connection() as conn:
            return int(conn.execute(sql, params).fetchone()[0])

    def delete(self, record_id: int) -> None:
        """Delete one row or raise :class:`RecordNotFoundError`."""
        with self.db.connection() as conn:
            cur = conn.execute(f"DELETE FROM {self.table} WHERE id = ?", (record_id,))
            if cur.rowcount == 0:
                raise RecordNotFoundError(f"No {self.table[:-1]} with id {record_id}")

    def delete_all(self) -> int:
        with self.db.connection() as conn:
            return conn.execute(f"DELETE FROM {self.table}").rowcount


class PropertyRepository(BaseRepository):
    """CRUD for property listings."""

    table = "properties"
    columns = ["title", *FEATURES, "price", "created_at"]
    sortable = {"id", "price", "size_sqm", "bedrooms", "location", "year_built", "created_at"}

    def create(self, prop: Property) -> Property:
        data = prop.to_dict()
        new_id = self._insert(data)
        return self.get(new_id)

    def get(self, property_id: int) -> Property:
        return Property.from_dict(self.get_row(property_id))

    def update(self, property_id: int, prop: Property) -> Property:
        data = prop.to_dict()
        data.pop("created_at", None)  # keep the original creation time
        self._update(property_id, data)
        return self.get(property_id)

    def search(
        self,
        text: str = "",
        location: str = "",
        property_type: str = "",
        min_bedrooms: int | None = None,
        sort: str = "id",
        descending: bool = True,
        limit: int | None = None,
        offset: int = 0,
    ) -> tuple[list[Property], int]:
        """Filter, sort and paginate listings. Returns (page, total matches)."""
        clauses, params = self._filters(text, location, property_type, min_bedrooms)
        where = " AND ".join(clauses)
        sort = sort if sort in self.sortable else "id"
        order = f"{sort} {'DESC' if descending else 'ASC'}"
        rows = self.list_rows(where, tuple(params), order, limit, offset)
        return [Property.from_dict(r) for r in rows], self.count(where, tuple(params))

    @staticmethod
    def _filters(text: str, location: str, property_type: str, min_bedrooms: int | None):
        clauses: list[str] = []
        params: list[Any] = []
        if text:
            clauses.append("(title LIKE ? OR location LIKE ?)")
            params += [f"%{text}%", f"%{text}%"]
        if location:
            clauses.append("location = ?")
            params.append(location)
        if property_type:
            clauses.append("property_type = ?")
            params.append(property_type)
        if min_bedrooms:
            clauses.append("bedrooms >= ?")
            params.append(int(min_bedrooms))
        return clauses, params

    def all(self) -> list[Property]:
        return [Property.from_dict(r) for r in self.list_rows(order_by="id ASC")]

    def bulk_create(self, props: list[Property]) -> int:
        """Insert many listings in one transaction. Returns the number inserted."""
        if not props:
            return 0
        cols = self.columns
        sql = f"INSERT INTO {self.table} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})"
        rows = [[p.to_dict()[c] for c in cols] for p in props]
        with self.db.connection() as conn:
            conn.executemany(sql, rows)
        return len(rows)

    def stats(self) -> dict[str, Any]:
        """Summary statistics for the dashboard."""
        with self.db.connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS n, AVG(price) AS avg_price, MIN(price) AS min_price, "
                "MAX(price) AS max_price, AVG(size_sqm) AS avg_size FROM properties"
            ).fetchone()
            by_location = conn.execute(
                "SELECT location, COUNT(*) AS n, AVG(price) AS avg_price, AVG(price / size_sqm) AS avg_ppsqm "
                "FROM properties GROUP BY location ORDER BY avg_price DESC"
            ).fetchall()
        return {**dict(row), "by_location": [dict(r) for r in by_location]}


class PredictionRepository(BaseRepository):
    """CRUD for saved price predictions."""

    table = "predictions"
    columns = [
        *FEATURES,
        "predicted_price",
        "lower_bound",
        "upper_bound",
        "model_name",
        "note",
    ]

    def create(self, features: dict[str, Any], result: dict[str, Any], note: str = "") -> dict[str, Any]:
        values = {**features, **result, "note": note.strip()[:200]}
        return self.get_row(self._insert(values))

    def update_note(self, prediction_id: int, note: str) -> dict[str, Any]:
        """Predictions are immutable except for the user's note."""
        note = (note or "").strip()
        if len(note) > 200:
            raise ValidationError({"note": "must be 200 characters or fewer"})
        self._update(prediction_id, {"note": note})
        return self.get_row(prediction_id)

    def recent(self, limit: int = 50) -> list[dict[str, Any]]:
        return self.list_rows(limit=limit)
