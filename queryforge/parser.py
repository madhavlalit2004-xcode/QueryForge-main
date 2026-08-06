from __future__ import annotations

import csv
import io
import re

from .database import Database, list_databases
from .table import Table, create_table, drop_table, rename_table, select_table, truncate_table


def _values(text: str) -> list[str]:
    return [value.strip() for value in next(csv.reader(io.StringIO(text), skipinitialspace=True))]


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def _predicate(table: Table, expression: str | None):
    if expression is None:
        return lambda row: True
    match = re.fullmatch(r"(\w+)\s*(=|!=|<>|<=|>=|<|>)\s*(.+)", expression.strip(), re.S)
    if not match:
        raise ValueError("WHERE supports one condition: column =, !=, <, <=, >, or >= value.")
    name, operator, raw_value = match.groups()
    names = [column for column, _ in table.columns]
    name = name.lower()
    if name not in names:
        raise ValueError(f"Column does not exist in table '{table.name}': {name}")
    index, data_type = names.index(name), table.columns[names.index(name)][1]
    expected = _unquote(raw_value)

    def coerce(value: str):
        if value.upper() == "NULL":
            return None
        if data_type == "INT":
            return int(value)
        if data_type == "FLOAT":
            return float(value)
        if data_type in {"BOOL", "BOOLEAN"}:
            return {"TRUE": True, "1": True, "FALSE": False, "0": False}[value.upper()]
        return _unquote(value)

    try:
        expected_value = coerce(expected)
    except (ValueError, KeyError) as error:
        raise ValueError(f"Invalid value '{raw_value}' for WHERE column '{name}'.") from error

    def matches(row: list[str]) -> bool:
        actual = coerce(row[index] if index < len(row) else "NULL")
        if actual is None or expected_value is None:
            return operator == "=" and actual is expected_value
        return {
            "=": actual == expected_value,
            "!=": actual != expected_value,
            "<>": actual != expected_value,
            "<": actual < expected_value,
            "<=": actual <= expected_value,
            ">": actual > expected_value,
            ">=": actual >= expected_value,
        }[operator]

    return matches


def _order_rows(table: Table, rows: list[list[str]], column: str, direction: str | None) -> list[list[str]]:
    names = [name for name, _ in table.columns]
    column = column.lower()
    if column not in names:
        raise ValueError(f"Column does not exist in table '{table.name}': {column}")
    index, data_type = names.index(column), table.columns[names.index(column)][1]

    def key(row: list[str]):
        value = row[index] if index < len(row) else "NULL"
        if value.upper() == "NULL":
            return (1, "")
        if data_type == "INT":
            return (0, int(value))
        if data_type == "FLOAT":
            return (0, float(value))
        return (0, _unquote(value))

    return sorted(rows, key=key, reverse=(direction or "ASC").upper() == "DESC")


def execute_query(database: Database, query: str) -> str:
    query = query.strip().rstrip(";").strip()
    if not query:
        return ""
    if match := re.fullmatch(r"CREATE\s+TABLE\s+(\w+)\s*\((.+)\)", query, re.I | re.S):
        columns = []
        for definition in _values(match.group(2)):
            pieces = definition.split()
            if len(pieces) < 2:
                raise ValueError(f"Invalid column definition: {definition}")
            columns.append((pieces[0].lower(), pieces[1].upper()))
        table = create_table(database, match.group(1).lower(), columns)
        return f"Table {table.name} created successfully."
    if match := re.fullmatch(r"INSERT\s+INTO\s+(\w+)\s*(?:\(([^)]*)\)\s*)?VALUES\s*\((.*)\)", query, re.I | re.S):
        table = select_table(database, match.group(1).lower())
        supplied_columns = [part.strip().lower() for part in _values(match.group(2))] if match.group(2) else None
        table.insert(_values(match.group(3)), supplied_columns)
        return f"Row added successfully to table {table.name}."
    if match := re.fullmatch(r"SELECT\s+(.+?)\s+FROM\s+(\w+)(?:\s+WHERE\s+(.+?))?(?:\s+ORDER\s+BY\s+(\w+)(?:\s+(ASC|DESC))?)?(?:\s+LIMIT\s+(\d+))?", query, re.I | re.S):
        selected, first_name, where, order_column, direction, limit = match.groups()
        first = select_table(database, first_name.lower())
        wanted = None if selected.strip() == "*" else [part.strip().lower() for part in selected.split(",")]
        matches = _predicate(first, where)
        rows = [row for row in first.read_rows() if matches(row)]
        if order_column:
            rows = _order_rows(first, rows, order_column, direction)
        if limit is not None:
            rows = rows[:int(limit)]
        return first.render(wanted, rows)
    if match := re.fullmatch(r"SELECT\s+(.+?)\s+FROM\s+(\w+)\s+(INNER|LEFT|RIGHT|FULL)\s+JOIN\s+(\w+)\s+ON\s+(\w+)\s*=\s*(\w+)", query, re.I | re.S):
        selected, first_name, join_kind, second_name, first_key, second_key = match.groups()
        first = select_table(database, first_name.lower())
        wanted = None if selected.strip() == "*" else [part.strip().lower() for part in selected.split(",")]
        second = select_table(database, second_name.lower())
        return _render_join(first, second, first_key.lower(), second_key.lower(), join_kind.upper(), wanted)
    if match := re.fullmatch(r"UPDATE\s+(\w+)\s+SET\s+(.+?)(?:\s+WHERE\s+(.+))?", query, re.I | re.S):
        table = select_table(database, match.group(1).lower())
        updates: dict[str, str] = {}
        for assignment in _values(match.group(2)):
            if "=" not in assignment:
                raise ValueError("Invalid SET assignment.")
            name, value = assignment.split("=", 1)
            updates[name.strip().lower()] = value.strip()
        changed = table.update_rows(updates, _predicate(table, match.group(3)))
        return f"{changed} row(s) updated in table {table.name}."
    if match := re.fullmatch(r"DELETE\s+FROM\s+(\w+)(?:\s+WHERE\s+(.+))?", query, re.I | re.S):
        table = select_table(database, match.group(1).lower())
        deleted = table.delete_rows(_predicate(table, match.group(2)))
        return f"{deleted} row(s) deleted from table {table.name}."
    if match := re.fullmatch(r"RENAME\s+TABLE\s+(\w+)\s+TO\s+(\w+)", query, re.I):
        old, new = match.group(1).lower(), match.group(2).lower()
        rename_table(database, old, new)
        return f"Table {old} renamed to {new}."
    if match := re.fullmatch(r"DROP\s+TABLE\s+(\w+)", query, re.I):
        name = match.group(1).lower()
        drop_table(database, name)
        return f"Table {name} dropped successfully."
    if match := re.fullmatch(r"TRUNCATE\s+TABLE\s+(\w+)", query, re.I):
        name = match.group(1).lower()
        truncate_table(database, name)
        return f"Table {name} truncated successfully."
    if re.fullmatch(r"SHOW\s+TABLES", query, re.I):
        return database.display_tables()
    if re.fullmatch(r"SHOW\s+DATABASES", query, re.I):
        return list_databases()
    raise ValueError("Invalid or unsupported SQL query.")


def _render_join(left: Table, right: Table, left_key: str, right_key: str, kind: str, wanted: list[str] | None) -> str:
    left_names, right_names = [name for name, _ in left.columns], [name for name, _ in right.columns]
    if left_key not in left_names or right_key not in right_names:
        raise ValueError("Join column does not exist.")
    left_key_index, right_key_index = left_names.index(left_key), right_names.index(right_key)
    right_output_indexes = [index for index, name in enumerate(right_names) if name != right_key]
    names = left_names + [right_names[index] for index in right_output_indexes]
    left_rows, right_rows = left.read_rows(), right.read_rows()
    right_matched = [False] * len(right_rows)
    rows: list[list[str]] = []
    for left_row in left_rows:
        matches = [(index, row) for index, row in enumerate(right_rows) if left_row[left_key_index] == row[right_key_index]]
        if matches:
            for index, right_row in matches:
                right_matched[index] = True
                rows.append(left_row + [right_row[index] for index in right_output_indexes])
        elif kind in {"LEFT", "FULL"}:
            rows.append(left_row + ["NULL"] * len(right_output_indexes))
    if kind in {"RIGHT", "FULL"}:
        for matched, right_row in zip(right_matched, right_rows):
            if not matched:
                left_part = ["NULL"] * len(left_names)
                left_part[left_key_index] = right_row[right_key_index]
                rows.append(left_part + [right_row[index] for index in right_output_indexes])
    if kind == "RIGHT":
        rows = [row for row in rows if row]
    selected = names if wanted is None else wanted
    unknown = [name for name in selected if name not in names]
    if unknown:
        raise ValueError(f"Column does not exist in join result: {unknown[0]}")
    indexes = [names.index(name) for name in selected]
    shown = [[row[index] for index in indexes] for row in rows]
    widths = [max([len(name), *(len(row[index]) for row in shown)]) for index, name in enumerate(selected)]
    border = "+" + "+".join("-" * (width + 2) for width in widths) + "+"
    lines = ["|" + "|".join(f" {name:<{width}} " for name, width in zip(selected, widths)) + "|", border]
    lines.extend("|" + "|".join(f" {value:<{width}} " for value, width in zip(row, widths)) + "|" for row in shown)
    lines.append(border)
    return "\n".join(lines)
