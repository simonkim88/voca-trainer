import sqlite3

# backend 폴더의 데이터베이스 확인
db_path = 'backend/data/vocabulary.db'
print(f"데이터베이스 경로: {db_path}")

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# 테이블 목록
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()

output = []
output.append("=" * 60)
output.append(f"데이터베이스: {db_path}")
output.append("=" * 60)

if not tables:
    output.append("\n테이블이 없습니다.")
else:
    for table in tables:
        table_name = table[0]
        output.append(f"\n[테이블: {table_name}]")
        output.append("-" * 40)
        
        # 스키마 정보
        cursor.execute(f"PRAGMA table_info({table_name})")
        columns = cursor.fetchall()
        output.append("필드 목록:")
        for col in columns:
            output.append(f"  - {col[1]} ({col[2]})")
        
        # 데이터 개수
        cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        count = cursor.fetchone()[0]
        output.append(f"\n총 레코드 수: {count}")
        
        # 샘플 데이터 (최대 3개)
        if count > 0:
            cursor.execute(f"SELECT * FROM {table_name} LIMIT 3")
            rows = cursor.fetchall()
            col_names = [col[1] for col in columns]
            output.append(f"\n샘플 데이터 (최대 3개):")
            for idx, row in enumerate(rows):
                output.append(f"  [{idx+1}]")
                for i, val in enumerate(row):
                    val_str = str(val)[:80] if val else str(val)
                    output.append(f"    {col_names[i]}: {val_str}")

conn.close()

result = "\n".join(output)

with open("db_info.txt", "w", encoding="utf-8") as f:
    f.write(result)

print(result)
