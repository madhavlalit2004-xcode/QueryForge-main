# QueryForge (Python)

A file-based mini DBMS in Python with an interactive CLI and a lightweight SQL parser.
The system stores metadata and table data as CSV files inside the Databases folder.

## Project Layout

```text
QueryForge/
  queryforge/             # Python package: CLI, parser, storage engine
  main.py                 # Python CLI entrypoint
  tests/                  # Query test input files
  docs/                   # Feature and SQL notes
  tools/                  # Standalone experiments/utilities
  Databases/              # Runtime storage (generated/updated at runtime)
  output/                 # Build output artifacts
```

## What Is Implemented

- Multi-database management (create, select, list, delete)
- Table lifecycle operations (create, rename, truncate, drop, list)
- Row insertion in two modes:
  - positional insert
  - insert with explicit column list (missing columns are stored as NULL)
- Data type validation at insert and update time
- SELECT queries with column projection
- SELECT filtering, ordering, and result limits (`WHERE`, `ORDER BY`, `LIMIT`)
- Row updates and deletion (`UPDATE`, `DELETE`)
- JOIN queries:
  - INNER JOIN
  - LEFT JOIN
  - RIGHT JOIN
  - FULL JOIN
- SHOW commands:
  - SHOW TABLES
  - SHOW DATABASES
- Automatic bootstrapping of required storage files/folders at startup

## Supported SQL Commands

The parser in `queryforge/parser.py` supports the following commands:

### DDL

- CREATE TABLE
- RENAME TABLE ... TO ...
- DROP TABLE
- TRUNCATE TABLE

### DML

- INSERT INTO table VALUES (...)
- INSERT INTO table (col1, col2, ...) VALUES (...)
- UPDATE table SET column = value WHERE column = value
- DELETE FROM table WHERE column = value

### DQL

- SELECT * FROM table
- SELECT col1, col2 FROM table
- SELECT ... FROM table WHERE column >= value ORDER BY column DESC LIMIT 10
- SELECT ... FROM table1 <JOIN_TYPE> JOIN table2 ON colA = colB

### Utility

- SHOW TABLES
- SHOW DATABASES

## Data Types

The engine validates and stores these logical types:

| SQL Type | Internal ID | Notes |
|----------|-------------|-------|
| INT      | 0           | Parsed with stoi |
| FLOAT    | 1           | Parsed with stof |
| BOOL     | 2           | Accepts TRUE/FALSE/1/0 |
| BOOLEAN  | 2           | Alias of BOOL |
| STRING   | 3           | Single-quoted strings supported |
| DATE     | 4           | Expected format: YYYY-MM-DD |

## CLI Flow

The executable starts with:

1. Initialization of Databases/information_schema.csv and Databases/baseDb
2. Main menu:
   - Create Database
   - Select Database
   - Show Databases
   - Delete Database (requires typing `DELETE` to confirm)
   - Exit
3. Table operations menu (after selecting a database):
   - Create Table (via SQL)
   - Show Tables
   - Run SQL Query loop

## Run

```bash
# Clone the repository
git clone https://github.com/aks0298/QueryForge.git
cd QueryForge

# Run directly (no third-party dependencies)
python main.py

# Or install the command-line script
python -m pip install .
queryforge

# Run automated tests
python -m unittest discover -s tests
```

On Windows, run the produced executable directly (for example `main.exe`).

## Example Queries

```sql
CREATE TABLE users (id INT, name STRING, age INT, is_active BOOL);
CREATE TABLE departments (id INT, department_name STRING);

INSERT INTO users (1, 'Alice', 30, TRUE);
INSERT INTO users (id, name) VALUES (2, 'Bob');

SELECT * FROM users;
SELECT id, name FROM users;

SELECT * FROM users INNER JOIN departments ON id = id;
SELECT * FROM users LEFT JOIN departments ON id = id;

SHOW TABLES;
SHOW DATABASES;

RENAME TABLE users TO app_users;
TRUNCATE TABLE app_users;
DROP TABLE app_users;
```

## Storage Layout

```text
Databases/
  information_schema.csv            # database_name,date_created
  <db_name>/
    tables.csv                      # table_name,date_created
    <table_name>/
      columns.csv                   # col_name,data_type
      data.csv                      # raw rows
```

## Current Limitations

Current SQL restrictions:

- `WHERE` supports one comparison only (`=`, `!=`, `<>`, `<`, `<=`, `>`, `>=`); `AND` and `OR` are not yet supported.
- `ORDER BY` and `LIMIT` apply to single-table SELECT queries, not JOIN queries.
- GROUP BY, HAVING, OFFSET, DISTINCT, and aggregate functions are not implemented.
- ALTER TABLE
- CROSS JOIN and SELF JOIN (commented placeholders)
- PK/FK/constraint enforcement

Notes:

- Table and column identifiers are normalized to lowercase by the parser.
- JOIN queries print a temporary joined table result and then drop that temp table.

## Key Source Files

- queryforge/cli.py: menu-driven CLI
- queryforge/parser.py: query parsing, dispatch, and joins
- queryforge/database.py: database creation, selection, and listing
- queryforge/table.py: table creation, insert, display, rename, drop, and truncate
