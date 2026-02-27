import sqlite3

def add_priority_column():
    db_path = 'backend/data/vocabulary.db'
    print(f"Connecting to database: {db_path}")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Check if column exists
        cursor.execute("PRAGMA table_info(words)")
        columns = [info[1] for info in cursor.fetchall()]
        
        if 'priority' not in columns:
            print("Adding 'priority' column to 'words' table...")
            cursor.execute("ALTER TABLE words ADD COLUMN priority INTEGER DEFAULT 0")
            conn.commit()
            print("Successfully added 'priority' column.")
        else:
            print("'priority' column already exists.")
            
    except Exception as e:
        print(f"Error: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    add_priority_column()
