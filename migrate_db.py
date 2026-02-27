import sqlite3

# 기존 데이터베이스에 새 컬럼 추가
db_path = 'backend/data/vocabulary.db'

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# 기존 컬럼 확인
cursor.execute("PRAGMA table_info(words)")
columns = [col[1] for col in cursor.fetchall()]
print(f"현재 words 테이블 컬럼: {columns}")

# synonyms_list 컬럼 추가
if 'synonyms_list' not in columns:
    cursor.execute("ALTER TABLE words ADD COLUMN synonyms_list JSON")
    print("✓ synonyms_list 컬럼 추가됨")
else:
    print("- synonyms_list 컬럼 이미 존재")

# example_sentences 컬럼 추가
if 'example_sentences' not in columns:
    cursor.execute("ALTER TABLE words ADD COLUMN example_sentences JSON")
    print("✓ example_sentences 컬럼 추가됨")
else:
    print("- example_sentences 컬럼 이미 존재")

conn.commit()

# 결과 확인
cursor.execute("PRAGMA table_info(words)")
columns = cursor.fetchall()
print("\n업데이트된 words 테이블 구조:")
for col in columns:
    print(f"  - {col[1]} ({col[2]})")

conn.close()
print("\n마이그레이션 완료!")
