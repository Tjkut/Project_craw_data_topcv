"""
TopCV Scraper DAG — ETL Pipeline
=================================
Pipeline gồm 3 bước:
  1. Scrape  : Crawl dữ liệu từ TopCV → CSV raw
  2. Process : Làm sạch và transform dữ liệu → CSV clean
  3. Load    : Nạp dữ liệu clean vào PostgreSQL

Schedule: Chạy hàng ngày lúc 2:00 AM (UTC+7 = 19:00 UTC ngày trước)
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.bash import BashOperator

# ============================================
# Default arguments
# ============================================
default_args = {
    "owner": "airflow",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

# ============================================
# DAG Definition
# ============================================
with DAG(
    dag_id="run_scrape_topcv",
    default_args=default_args,
    description="ETL pipeline: Scrape TopCV → Process → Load to PostgreSQL",
    schedule_interval="0 19 * * *",   # 2:00 AM Vietnam time (UTC+7)
    start_date=datetime(2026, 4, 1),
    catchup=False,
    tags=["topcv", "etl", "scraper"],
) as dag:

    # ============================================
    # Task 1: Scrape dữ liệu từ TopCV
    # ============================================
    scrape_task = BashOperator(
        task_id="scrape_topcv",
        bash_command="cd /opt/airflow/scripts && python scrape_topcv.py",
    )

    # ============================================
    # Task 2: Xử lý và làm sạch dữ liệu
    # ============================================
    process_task = BashOperator(
        task_id="process_data",
        bash_command="cd /opt/airflow/scripts && python processor.py",
    )

    # ============================================
    # Task 3: Load dữ liệu vào PostgreSQL
    # ============================================
    load_task = BashOperator(
        task_id="load_to_postgres",
        bash_command="cd /opt/airflow/scripts && python load.py",
    )

    # ============================================
    # Pipeline: scrape → process → load
    # ============================================
    scrape_task >> process_task >> load_task
