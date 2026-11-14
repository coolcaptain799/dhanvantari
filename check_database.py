import sqlite3

connection = sqlite3.connect("data/dhanvantari.db")

print("SQLite version:", sqlite3.sqlite_version)
print("Database integrity:", connection.execute(
    "PRAGMA integrity_check"
).fetchone()[0])

tables = connection.execute(
    "SELECT name FROM sqlite_master WHERE type='table'"
).fetchall()

print("Existing tables:", tables)

connection.close()