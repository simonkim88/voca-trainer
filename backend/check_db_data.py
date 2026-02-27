
import sqlite3
import json

DB_PATH = "data/vocabulary.db"

def check_data():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    try:
        cursor.execute("SELECT id, word, priority, synonyms_list FROM words LIMIT 5")
        rows = cursor.fetchall()
        print(f"Checking {len(rows)} words...")
        for row in rows:
            print(f"ID: {row['id']}, Word: {row['word']}, Priority: {row['priority']}, Synonyms: {row['synonyms_list']}")
            
            # Check priority type
            if row['priority'] is None:
                print("!! Priority is None !!")
    except Exception as e:
        print(f"Query failed: {e}")
        
    conn.close()

if __name__ == "__main__":
    check_data()
