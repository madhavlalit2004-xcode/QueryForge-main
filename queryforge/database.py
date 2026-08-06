from __future__ import annotations

import csv
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

DATABASE_ROOT = Path("Databases")


def current_datetime() -> str:
    return datetime.now().strftime("%Y-%m-%d.%H:%M:%S")


def _read_csv(path: Path) -> list[list[str]]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.reader(file))


def _write_csv(path: Path, rows: list[list[str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        csv.writer(file).writerows(rows)


def initialize_database_system() -> None:
    DATABASE_ROOT.mkdir(exist_ok=True)
    schema = DATABASE_ROOT / "information_schema.csv"
    if not schema.exists():
        _write_csv(schema, [["database_name", "date_created"], ["baseDb", current_datetime()]])
    base_db = DATABASE_ROOT / "baseDb"
    base_db.mkdir(exist_ok=True)
    tables = base_db / "tables.csv"
    if not tables.exists():
        _write_csv(tables, [["table_name", "date_created"]])


@dataclass
class Database:
    name: str = ""
    tables: list[str] = field(default_factory=list)

    @property
    def path(self) -> Path:
        return DATABASE_ROOT / self.name

    @property
    def valid(self) -> bool:
        return bool(self.name)

    def table_exists(self, table_name: str) -> bool:
        return table_name in self.tables

    def add_table(self, table_name: str) -> None:
        if table_name not in self.tables:
            self.tables.append(table_name)

    def display_tables(self) -> str:
        title = f"Tables in {self.name}"
        width = max(15, len(title), *(len(table) for table in self.tables)) + 2
        lines = [f"+{'-' * width}+", f"| {title:<{width - 2}} |", f"+{'-' * width}+"]
        entries = self.tables or ["No tables"]
        lines.extend(f"| {entry:<{width - 2}} |" for entry in entries)
        lines.append(f"+{'-' * width}+")
        return "\n".join(lines)

    def remove_table_metadata(self, table_name: str) -> None:
        self.tables.remove(table_name)
        rows = _read_csv(self.path / "tables.csv")
        _write_csv(self.path / "tables.csv", [row for row in rows if not row or row[0] != table_name])

    def rename_table_metadata(self, old_name: str, new_name: str) -> None:
        index = self.tables.index(old_name)
        self.tables[index] = new_name
        rows = _read_csv(self.path / "tables.csv")
        for row in rows[1:]:
            if row and row[0] == old_name:
                row[0] = new_name
                if len(row) > 1:
                    row[1] = current_datetime()
        _write_csv(self.path / "tables.csv", rows)


def create_database(name: str) -> Database:
    name = name.strip()
    if not name:
        raise ValueError("Database name cannot be empty.")
    initialize_database_system()
    existing = {row[0] for row in _read_csv(DATABASE_ROOT / "information_schema.csv")[1:] if row}
    if name in existing:
        raise ValueError(f"Database already exists: {name}")
    path = DATABASE_ROOT / name
    path.mkdir()
    with (DATABASE_ROOT / "information_schema.csv").open("a", newline="", encoding="utf-8") as file:
        csv.writer(file).writerow([name, current_datetime()])
    _write_csv(path / "tables.csv", [["table_name", "date_created"]])
    return Database(name)


def select_database(name: str) -> Database:
    initialize_database_system()
    path = DATABASE_ROOT / name
    if not path.is_dir():
        raise ValueError(f"Database does not exist: {name}")
    rows = _read_csv(path / "tables.csv")
    return Database(name, [row[0] for row in rows[1:] if row])


def delete_database(name: str) -> None:
    """Permanently delete a user database and its table data."""
    initialize_database_system()
    name = name.strip()
    if name == "baseDb":
        raise ValueError("The built-in baseDb database cannot be deleted.")
    path = DATABASE_ROOT / name
    if not path.is_dir():
        raise ValueError(f"Database does not exist: {name}")
    shutil.rmtree(path)
    schema = DATABASE_ROOT / "information_schema.csv"
    rows = _read_csv(schema)
    _write_csv(schema, [row for row in rows if not row or row[0] != name])


def list_databases() -> str:
    rows = _read_csv(DATABASE_ROOT / "information_schema.csv")[1:]
    width_name, width_date = 20, 19
    lines = [f"+{'-' * 22}+{'-' * 21}+", f"| {'Database Name':<{width_name}} | {'Date Created':<{width_date}} |", f"+{'-' * 22}+{'-' * 21}+"]
    lines.extend(f"| {row[0]:<{width_name}} | {(row[1] if len(row) > 1 else ''):<{width_date}} |" for row in rows if row)
    lines.append(f"+{'-' * 22}+{'-' * 21}+")
    return "\n".join(lines)
