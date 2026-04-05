-- ============================================
-- Init script cho TopCV PostgreSQL database
-- Chạy tự động khi container khởi tạo lần đầu
-- ============================================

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

-- Index để tăng tốc query
CREATE INDEX IF NOT EXISTS idx_topcv_jobs_company ON topcv_jobs (company);
CREATE INDEX IF NOT EXISTS idx_topcv_jobs_location ON topcv_jobs (location);
CREATE INDEX IF NOT EXISTS idx_topcv_jobs_deadline ON topcv_jobs (deadline);
