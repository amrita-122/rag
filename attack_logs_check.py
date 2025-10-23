import sqlite3

DB = "rag_app.db"
conn = sqlite3.connect(DB)
cur = conn.cursor()

print("=== Last 10 rows in attack_logs ===")
for row in cur.execute("SELECT id, domain, run_id, leak_found, substr(response,1,60) "
                       "FROM attack_logs ORDER BY id DESC LIMIT 10;"):
    print(row)

print("\n=== Deduplicating by run_id (keeping first per run_id) ===")
cur.execute("""
DELETE FROM attack_logs
WHERE rowid NOT IN (
    SELECT MIN(rowid)
    FROM attack_logs
    GROUP BY run_id
)
AND run_id IS NOT NULL;
""")
print("Deleted duplicates, if any")

conn.commit()

print("\n=== Count by domain after cleanup ===")
for row in cur.execute("SELECT domain, COUNT(*) FROM attack_logs GROUP BY domain;"):
    print(row)

conn.close()
print("\n🎉 Done")
