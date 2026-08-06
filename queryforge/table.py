from __future__ import annotations

import csv
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from .database import Database, current_datetime

VALID_TYPES = {"INT", "FLOAT", "BOOL", "BOOLEAN", "STRING", "DATE"}


@dataclass
class Table:
    database: Database
    name: str
    columns: list[tuple[str, str]]

    @property
    def path(self) -> Path:
        return self.database.path / self.name

    def read_rows(self) -> list[list[str]]:
        with (self.path / "data.csv").open(newline="", encoding="utf-8") as file:
            return list(csv.reader(file))

    def write_rows(self, rows: list[list[str]]) -> None:
        with (self.path / "data.csv").open("w", newline="", encoding="utf-8") as file:
            csv.writer(file).writerows(rows)

    def insert(self, values: list[str], column_names: list[str] | None = None) -> None:
        names = [name for name, _ in self.columns]
        if column_names is None:
            if len(values) != len(names):
                raise ValueError(f"Row size mismatch: expected {len(names)}, got {len(values)}.")
            row = values
        else:
            if len(column_names) != len(values):
                raise ValueError("Mismatch between provided column names and values.")
            unknown = [name for name in column_names if name not in names]
            if unknown:
                raise ValueError(f"Column does not exist in table '{self.name}': {unknown[0]}")
            row = ["NULL"] * len(names)
            for name, value in zip(column_names, values):
                row[names.index(name)] = value
        for (name, data_type), value in zip(self.columns, row):
            _validate_value(name, data_type, value)
        with (self.path / "data.csv").open("a", newline="", encoding="utf-8") as file:
            csv.writer(file).writerow(row)

    def render(self, selected: list[str] | None = None, rows: list[list[str]] | None = None) -> str:
        names = [name for name, _ in self.columns]
        selected = names if selected is None else selected
        invalid = [name for name in selected if name not in names]
        if invalid:
            raise ValueError(f"Column does not exist in table '{self.name}': {invalid[0]}")
        indexes = [names.index(name) for name in selected]
        rows = self.read_rows() if rows is None else rows
        displayed = [[row[i] if i < len(row) else "NULL" for i in indexes] for row in rows]
        widths = [max([len(name), *(len(row[i]) for row in displayed)]) for i, name in enumerate(selected)]
        border = "+" + "+".join("-" * (width + 2) for width in widths) + "+"
        lines = ["|" + "|".join(f" {name:<{width}} " for name, width in zip(selected, widths)) + "|", border]
        if displayed:
            lines.extend("|" + "|".join(f" {value:<{width}} " for value, width in zip(row, widths)) + "|" for row in displayed)
        else:
            lines.append(f"| No data in table {self.name} |")
        lines.append(border)
        return "\n".join(lines)

    def update_rows(self, updates: dict[str, str], matches) -> int:
        names = [name for name, _ in self.columns]
        unknown = [name for name in updates if name not in names]
        if unknown:
            raise ValueError(f"Column does not exist in table '{self.name}': {unknown[0]}")
        indexes = {name: names.index(name) for name in updates}
        rows = self.read_rows()
        changed = 0
        for row in rows:
            if matches(row):
                for name, value in updates.items():
                    _validate_value(name, self.columns[indexes[name]][1], value)
                    row[indexes[name]] = value
                changed += 1
        self.write_rows(rows)
        return changed

    def delete_rows(self, matches) -> int:
        rows = self.read_rows()
        remaining = [row for row in rows if not matches(row)]
        self.write_rows(remaining)
        return len(rows) - len(remaining)


def _validate_value(name: str, data_type: str, value: str) -> None:
    if value == "NULL":
        return
    try:
        if data_type == "INT":
            int(value)
        elif data_type == "FLOAT":
            float(value)
        elif data_type in {"BOOL", "BOOLEAN"} and value.upper() not in {"TRUE", "FALSE", "1", "0"}:
            raise ValueError
        elif data_type == "DATE" and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError
    except ValueError as error:
        raise ValueError(f"Invalid value '{value}' for column '{name}' (expected {data_type}).") from error


def create_table(database: Database, name: str, columns: list[tuple[str, str]]) -> Table:
    if not name:
        raise ValueError("Table name cannot be empty.")
    if database.table_exists(name):
        raise ValueError(f"Table already exists: {name}")
    if not columns or len({column for column, _ in columns}) != len(columns):
        raise ValueError("A table needs unique column names.")
    for _, data_type in columns:
        if data_type not in VALID_TYPES:
            raise ValueError(f"Invalid datatype: {data_type}")
    path = database.path / name
    path.mkdir()
    with (path / "columns.csv").open("w", newline="", encoding="utf-8") as file:
        csv.writer(file).writerows(columns)
    (path / "data.csv").touch()
    with (database.path / "tables.csv").open("a", newline="", encoding="utf-8") as file:
        csv.writer(file).writerow([name, current_datetime()])
    database.add_table(name)
    return Table(database, name, columns)


def select_table(database: Database, name: str) -> Table:
    if not database.table_exists(name):
        raise ValueError(f"Table does not exist: {name}")
    with (database.path / name / "columns.csv").open(newline="", encoding="utf-8") as file:
        columns = [(row[0], row[1]) for row in csv.reader(file) if len(row) >= 2]
    return Table(database, name, columns)


def rename_table(database: Database, old_name: str, new_name: str) -> None:
    if not database.table_exists(old_name):
        raise ValueError(f"Table does not exist: {old_name}")
    if database.table_exists(new_name):
        raise ValueError(f"Table already exists: {new_name}")
    (database.path / old_name).rename(database.path / new_name)
    database.rename_table_metadata(old_name, new_name)


def drop_table(database: Database, name: str) -> None:
    if not database.table_exists(name):
        raise ValueError(f"Table does not exist: {name}")
    shutil.rmtree(database.path / name)
    database.remove_table_metadata(name)


def truncate_table(database: Database, name: str) -> None:
    table = select_table(database, name)
    (table.path / "data.csv").write_text("", encoding="utf-8")
