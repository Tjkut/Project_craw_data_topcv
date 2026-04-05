import psycopg2
from psycopg2 import sql
import pandas as pd
import os
from datetime import datetime

# ============================================
# DATABASE CONNECTION
# ============================================

DB_CONFIG = {
    'host': os.getenv('TOPCV_DB_HOST', 'localhost'),
    'database': os.getenv('TOPCV_DB_NAME', 'topcv_db'),
    'user': os.getenv('TOPCV_DB_USER', 'postgres'),
    'password': os.getenv('TOPCV_DB_PASSWORD', 'postgres'),
    'port': int(os.getenv('TOPCV_DB_PORT', '5432')),
}

# ============================================
# LOAD CSV
# ============================================

print("[INFO] Loading CSV file...")

current_dir = os.path.dirname(os.path.abspath(__file__))
csv_file = os.path.join(current_dir, "..", "data-files", "topcv_clean_data.csv")

print(f"[INFO] CSV path: {csv_file}")

try:
    df = pd.read_csv(csv_file)
    print(f"[SUCCESS] Loaded {len(df)} rows from CSV")
    print(f"[INFO] Columns: {list(df.columns)}")
except FileNotFoundError:
    print(f"[ERROR] File not found: {csv_file}")
    exit(1)
except Exception as e:
    print(f"[ERROR] Error loading CSV: {e}")
    exit(1)

# ============================================
# CONNECT TO DATABASE
# ============================================

print("\n[INFO] Connecting to PostgreSQL...")

try:
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    print("[SUCCESS] Connected to database!")
except psycopg2.OperationalError as e:
    print(f"[ERROR] Cannot connect to database: {e}")
    print("\n[HINT] Check:")
    print("  1. PostgreSQL is running")
    print("  2. Password is correct in DB_CONFIG")
    print("  3. Database 'topcv_db' exists")
    exit(1)

# ============================================
# INITIALIZE TABLES
# ============================================

print("\n[INFO] Ensuring table exists...")

create_table_query = """
CREATE TABLE IF NOT EXISTS topcv_jobs (
    id              SERIAL PRIMARY KEY,
    title           TEXT,
    company         TEXT,
    location        TEXT,
    salary_min      NUMERIC,
    salary_max      NUMERIC,
    salary_avg      NUMERIC,
    exp_years       NUMERIC,
    deadline        DATE,
    job_url         TEXT UNIQUE,
    company_url     TEXT,
    tags            TEXT,
    working_addresses TEXT,
    working_times   TEXT,
    desc_mota       TEXT,
    desc_yeucau     TEXT,
    desc_quyenloi   TEXT,
    created_at      TIMESTAMP DEFAULT NOW()
);
"""
try:
    cur.execute(create_table_query)
    conn.commit()
    print("[SUCCESS] Table topcv_jobs is ready!")
except Exception as e:
    print(f"[ERROR] Failed to ensure table exists: {e}")
    conn.rollback()

# ============================================
# INSERT DATA
# ============================================

print(f"\n[INFO] Inserting {len(df)} rows into topcv_jobs table...")

# Column names for INSERT
columns = [
    'title', 'company', 'location', 'salary_min', 'salary_max', 'salary_avg',
    'exp_years', 'deadline', 'job_url', 'company_url', 'tags',
    'working_addresses', 'working_times', 'desc_mota', 'desc_yeucau', 'desc_quyenloi'
]

insert_count = 0
error_count = 0

for idx, row in df.iterrows():
    try:
        # Prepare values
        values = [
            row.get('title'),
            row.get('company'),
            row.get('location'),
            row.get('salary_min') if pd.notna(row.get('salary_min')) else None,
            row.get('salary_max') if pd.notna(row.get('salary_max')) else None,
            row.get('salary_avg') if pd.notna(row.get('salary_avg')) else None,
            row.get('exp_years') if pd.notna(row.get('exp_years')) else None,
            row.get('deadline') if pd.notna(row.get('deadline')) else None,
            row.get('job_url'),
            row.get('company_url'),
            row.get('tags'),
            row.get('working_addresses'),
            row.get('working_times'),
            row.get('desc_mota'),
            row.get('desc_yeucau'),
            row.get('desc_quyenloi')
        ]
        
        # Build INSERT query
        placeholders = ','.join(['%s'] * len(columns))
        insert_query = f"""
            INSERT INTO topcv_jobs ({','.join(columns)})
            VALUES ({placeholders})
            ON CONFLICT (job_url) DO NOTHING
        """
        
        # Execute
        cur.execute(insert_query, values)
        insert_count += 1
        
        # Progress
        if (idx + 1) % 10 == 0:
            print(f"  • Inserted {idx + 1}/{len(df)} rows...")
            
    except Exception as e:
        error_count += 1
        print(f"  [WARN] Row {idx + 1} error: {e}")
        continue

# ============================================
# COMMIT & CLOSE
# ============================================

try:
    conn.commit()
    print(f"\n[SUCCESS] Committed all changes!")
except Exception as e:
    print(f"[ERROR] Commit failed: {e}")
    conn.rollback()
    exit(1)
finally:
    cur.close()
    conn.close()

# ============================================
# SUMMARY
# ============================================

print("\n" + "="*60)
print("📊 INSERT SUMMARY")
print("="*60)
print(f"✅ Total rows processed: {len(df)}")
print(f"✅ Successfully inserted: {insert_count}")
print(f"⚠️  Errors: {error_count}")
print(f"⏭️  Skipped (duplicates): {len(df) - insert_count - error_count}")
print("="*60)

# ============================================
# VERIFY
# ============================================

print("\n[INFO] Verifying data in database...")

try:
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    
    cur.execute("SELECT COUNT(*) FROM topcv_jobs")
    total = cur.fetchone()[0]
    
    cur.execute("SELECT COUNT(DISTINCT company) FROM topcv_jobs")
    companies = cur.fetchone()[0]
    
    cur.execute("SELECT COUNT(DISTINCT location) FROM topcv_jobs")
    locations = cur.fetchone()[0]
    
    cur.execute("SELECT AVG(salary_avg) FROM topcv_jobs WHERE salary_avg IS NOT NULL")
    avg_salary = cur.fetchone()[0]
    
    cur.close()
    conn.close()
    
    print(f"\n📈 Database Statistics:")
    print(f"  • Total jobs: {total}")
    print(f"  • Total companies: {companies}")
    print(f"  • Total locations: {locations}")
    print(f"  • Average salary: {avg_salary:.1f}M VND" if avg_salary else "  • Average salary: N/A")
    
except Exception as e:
    print(f"[ERROR] Verification failed: {e}")

print("\n✨ Done! Data successfully inserted into PostgreSQL!")