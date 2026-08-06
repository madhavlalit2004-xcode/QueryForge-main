import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from queryforge.database import create_database, delete_database, initialize_database_system, select_database
from queryforge.parser import execute_query


class QueryForgeTests(unittest.TestCase):
    def test_sql_lifecycle_and_joins(self):
        with tempfile.TemporaryDirectory() as directory, patch("queryforge.database.DATABASE_ROOT", Path(directory) / "Databases"):
            initialize_database_system()
            db = create_database("demo")
            execute_query(db, "CREATE TABLE users (id INT, name STRING, active BOOL)")
            execute_query(db, "CREATE TABLE teams (id INT, title STRING)")
            execute_query(db, "INSERT INTO users VALUES (1, 'Ada', TRUE)")
            execute_query(db, "INSERT INTO users (name, id) VALUES ('Lin', 2)")
            execute_query(db, "INSERT INTO teams VALUES (1, 'Engineering')")
            self.assertIn("Ada", execute_query(db, "SELECT name FROM users"))
            self.assertIn("Engineering", execute_query(db, "SELECT * FROM users LEFT JOIN teams ON id = id"))
            execute_query(db, "RENAME TABLE users TO people")
            self.assertIn("people", execute_query(db, "SHOW TABLES"))
            execute_query(db, "TRUNCATE TABLE people")
            self.assertIn("No data", execute_query(db, "SELECT * FROM people"))
            execute_query(db, "DROP TABLE people")
            self.assertFalse(select_database("demo").table_exists("people"))
            delete_database("demo")
            with self.assertRaisesRegex(ValueError, "does not exist"):
                select_database("demo")

    def test_base_database_cannot_be_deleted(self):
        with tempfile.TemporaryDirectory() as directory, patch("queryforge.database.DATABASE_ROOT", Path(directory) / "Databases"):
            initialize_database_system()
            with self.assertRaisesRegex(ValueError, "cannot be deleted"):
                delete_database("baseDb")

    def test_filter_sort_limit_update_and_delete(self):
        with tempfile.TemporaryDirectory() as directory, patch("queryforge.database.DATABASE_ROOT", Path(directory) / "Databases"):
            initialize_database_system()
            db = create_database("demo")
            execute_query(db, "CREATE TABLE scores (id INT, name STRING, score FLOAT, active BOOL)")
            execute_query(db, "INSERT INTO scores VALUES (1, 'Ada', 91.5, TRUE)")
            execute_query(db, "INSERT INTO scores VALUES (2, 'Lin', 72.0, TRUE)")
            execute_query(db, "INSERT INTO scores VALUES (3, 'Jo', 85.0, FALSE)")
            result = execute_query(db, "SELECT name, score FROM scores WHERE score >= 80 ORDER BY score DESC LIMIT 1")
            self.assertIn("Ada", result)
            self.assertNotIn("Jo", result)
            self.assertEqual("1 row(s) updated in table scores.", execute_query(db, "UPDATE scores SET active = FALSE WHERE id = 1"))
            self.assertIn("FALSE", execute_query(db, "SELECT active FROM scores WHERE id = 1"))
            self.assertEqual("1 row(s) deleted from table scores.", execute_query(db, "DELETE FROM scores WHERE id = 2"))
            self.assertNotIn("Lin", execute_query(db, "SELECT * FROM scores"))


if __name__ == "__main__":
    unittest.main()
