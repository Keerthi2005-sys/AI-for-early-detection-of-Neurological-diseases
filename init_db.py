import sqlite3

# Create / connect to database file
conn = sqlite3.connect("patients.db")
c = conn.cursor()

# Users table
c.execute("""
CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT
)
""")

# Patients table
c.execute("""
CREATE TABLE IF NOT EXISTS patients(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    age INTEGER NOT NULL,
    gender TEXT NOT NULL,
    city TEXT,
    reason TEXT,
    admitted INTEGER DEFAULT 0,
    room TEXT,
    admit_date TEXT
)
""")

# Bills table (IMPORTANT → includes created_at)
c.execute("""
CREATE TABLE IF NOT EXISTS bills(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL,
    amount REAL NOT NULL,
    created_at TEXT,
    FOREIGN KEY(patient_id) REFERENCES patients(id)
)
""")

# Default login user
c.execute("INSERT OR IGNORE INTO users (username, password) VALUES (?, ?)", 
          ("admin", "admin"))

conn.commit()
conn.close()

print("Database initialized successfully.")
