from __future__ import annotations

from .database import create_database, delete_database, initialize_database_system, list_databases, select_database
from .parser import execute_query


def _query_menu(database) -> None:
    while True:
        query = input("SQL> ").strip()
        if query.upper() in {"EXIT", "BACK"}:
            return
        try:
            result = execute_query(database, query)
            if result:
                print(result)
        except ValueError as error:
            print(f"Error: {error}")


def main() -> None:
    initialize_database_system()
    print("Database system initialized.")
    while True:
        print("\n1. Create Database\n2. Select Database\n3. Show Databases\n4. Delete Database\n5. Exit")
        choice = input("Enter your choice: ").strip()
        try:
            if choice == "1":
                database = create_database(input("Enter database name: ").strip())
                print(f"Database {database.name} created successfully.")
            elif choice == "2":
                database = select_database(input("Enter database name: ").strip())
                print(f"Database '{database.name}' selected successfully.")
                _query_menu(database)
            elif choice == "3":
                print(list_databases())
            elif choice == "4":
                name = input("Enter database name to delete: ").strip()
                confirmation = input(f"This permanently deletes '{name}' and all its tables. Type DELETE to confirm: ").strip()
                if confirmation == "DELETE":
                    delete_database(name)
                    print(f"Database {name} deleted successfully.")
                else:
                    print("Database deletion cancelled.")
            elif choice == "5":
                return
            else:
                print("Invalid choice. Try again.")
        except ValueError as error:
            print(f"Error: {error}")


if __name__ == "__main__":
    main()
