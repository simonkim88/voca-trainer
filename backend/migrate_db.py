
import sqlite3
import os

DB_PATH = "data/vocabulary.db"

def migrate():
    if not os.path.exists(DB_PATH):
        print(f"Database {DB_PATH} not found.")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check words table columns
    cursor.execute("PRAGMA table_info(words)")
    columns = [info[1] for info in cursor.fetchall()]
    
    if 'priority' not in columns:
        print("Column 'priority' not found in 'words' table. Adding it...")
        try:
            cursor.execute("ALTER TABLE words ADD COLUMN priority INTEGER DEFAULT 0")
            conn.commit()
            print("Migration successful: Added 'priority' column.")
        except Exception as e:
            print(f"Migration failed: {e}")
    else:
        print("Column 'priority' already exists. No migration needed.")
        
    conn.close()

if __name__ == "__main__":
    migrate()
