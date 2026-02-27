import sqlite3
import os

# Relative to project root
db_path = r"d:\Programing\Vocabulary Trainer\backend\data\vocabulary.db"

print(f"Checking DB at: {db_path}")

if not os.path.exists(db_path):
    print("Error: DB file does not exist at this path.")
else:
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        print("Tables:", tables)
        
        if ('words',) in tables:
            # Check for source_document column
            cursor.execute("PRAGMA table_info(words)")
            columns = [col[1] for col in cursor.fetchall()]
            print("Columns in 'words':", columns)
            
            if 'source_document' in columns:
                cursor.execute("SELECT source_document, COUNT(*) FROM words GROUP BY source_document")
                sources = cursor.fetchall()
                print("Sources Found:", sources)
            else:
                print("Column 'source_document' NOT FOUND in 'words' table.")
            
        conn.close()
    except Exception as e:
        print(f"Error accessing DB: {e}")
