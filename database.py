import sqlite3

DB_NAME = "college_admission.db"

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Create tables
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS colleges (
            college_code TEXT PRIMARY KEY,
            college_name TEXT
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cutoffs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            college_code TEXT,
            branch_code TEXT,
            branch_name TEXT,
            year INTEGER,
            category TEXT,
            cutoff_score REAL,
            FOREIGN KEY (college_code) REFERENCES colleges (college_code)
        )
    ''')

    # Indexes for fast querying
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_cutoff_score ON cutoffs (cutoff_score)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_category ON cutoffs (category)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_college_code ON cutoffs (college_code)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_branch_name ON cutoffs (branch_name)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_year ON cutoffs (year)')

    conn.commit()
    conn.close()
    print("Database initialized successfully.")

if __name__ == "__main__":
    init_db()
