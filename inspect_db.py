import sqlite3
import pandas as pd

conn = sqlite3.connect("cct.db")

print("Users table:")
print(pd.read_sql_query("SELECT * FROM users", conn))

print("\nVideos table:")
print(pd.read_sql_query("SELECT * FROM videos", conn))

conn.close()
