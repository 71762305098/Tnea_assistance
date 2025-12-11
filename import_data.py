import csv
import sqlite3
import os
from database import get_db_connection, init_db

CSV_FILES = {
    2022: "tnea2022.csv",
    2023: "tnea2023.csv",
    2024: "tnea2024.csv"
}

CATEGORIES = ["OC", "BC", "BCM", "MBC", "MBCDNC", "MBCV", "SC", "SCA", "ST"]

def import_data():
    init_db()
    conn = get_db_connection()
    cursor = conn.cursor()

    # Clear existing data to avoid duplicates if re-run
    cursor.execute("DELETE FROM cutoffs")
    cursor.execute("DELETE FROM colleges")
    
    college_cache = set()

    for year, filename in CSV_FILES.items():
        if not os.path.exists(filename):
            print(f"Warning: {filename} not found. Skipping.")
            continue
            
        print(f"Importing {filename} for year {year}...")
        
        with open(filename, 'r', encoding='utf-8', errors='replace') as f:
            reader = csv.DictReader(f)
            
            # Normalize headers (strip spaces)
            reader.fieldnames = [name.strip() for name in reader.fieldnames]
            
            for row in reader:
                try:
                    college_code = row.get('College Code', '').strip()
                    college_name = row.get('College Name', '').strip()
                    branch_code = row.get('Branch Code', '').strip()
                    branch_name = row.get('Branch Name', '').strip()
                    
                    if not college_code:
                        continue

                    # Insert College if not exists
                    if college_code not in college_cache:
                        cursor.execute("INSERT OR IGNORE INTO colleges (college_code, college_name) VALUES (?, ?)", 
                                       (college_code, college_name))
                        college_cache.add(college_code)
                    
                    # Insert Cutoffs for each category
                    for category in CATEGORIES:
                        score_str = row.get(category, '').strip()
                        
                        # Handle invalid scores
                        if not score_str or score_str == '***' or not score_str.replace('.', '', 1).isdigit():
                            continue
                            
                        cutoff_score = float(score_str)
                        
                        cursor.execute('''
                            INSERT INTO cutoffs (college_code, branch_code, branch_name, year, category, cutoff_score)
                            VALUES (?, ?, ?, ?, ?, ?)
                        ''', (college_code, branch_code, branch_name, year, category, cutoff_score))
                        
                except Exception as e:
                    print(f"Error processing row in {filename}: {e}")
                    continue

    conn.commit()
    conn.close()
    print("Data import completed successfully.")

if __name__ == "__main__":
    import_data()
