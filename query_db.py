import sqlite3

conn = sqlite3.connect('data/ecommerce.db')
cursor = conn.cursor()

# 获取所有表
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()

print('=== 数据库表 ===')
for t in tables:
    print(f'\n- {t[0]}')
    cursor.execute(f"SELECT * FROM {t[0]} LIMIT 3")
    cols = [description[0] for description in cursor.description]
    print(f'  列: {cols}')
    rows = cursor.fetchall()
    for row in rows:
        print(f'  数据: {row}')

conn.close()