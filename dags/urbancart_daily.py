"""
UrbanCart daily sales pipeline (Week 3).

Every day at 06:00 Tashkent time, load yesterday's POS files into the warehouse, check the data
quality, publish the mart and write the daily report. Requirements: TASKS.md, T8-T10.

Tasks:   [wait_for_sales, create_tables] >> load_sales >> check_quality >> build_daily_summary >> write_report

Useful imports (Airflow 3):
    import pendulum
    from airflow.sdk import DAG, task, Variable
    from airflow.exceptions import AirflowFailException
    from airflow.providers.standard.sensors.python import PythonSensor
    from airflow.providers.postgres.hooks.postgres import PostgresHook

Your pipeline code is the `urbancart` package in include/ (it's on PYTHONPATH):
    from urbancart import files, transform, warehouse, report
"""
from __future__ import annotations
import datetime as dt
import pendulum
from airflow.sdk import DAG, task, Variable
from airflow.exceptions import AirflowFailException
from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.providers.standard.sensors.python import PythonSensor

# TODO: T8-T10. Remember: no work at the top level of this file, only the DAG definition.
with DAG(
    dag_id = "urbancart_daily",
    schedule = "0 6 * * *",
    start_date = pendulum.datetime(2026, 12, 2, tz="Asia/Tashkent"),
    end_date = pendulum.datetime(2026, 12, 15, 6, tz="Asia/Tashkent"),
    catchup = True,
    max_active_runs = 1,
    default_args = {
        "owner": "data-team",
        "retries": 2,
        "retry_delay": dt.timedelta(minutes=5)
    },
    tags = ["urbancart"]
) as dag:

    def get_conn():
        return PostgresHook(postgres_conn_id="urbancart_dw").get_conn()

    def get_business_date(logical_date):
        return logical_date.in_timezone("Asia/Tashkent").date() - dt.timedelta(days=1)

    @task
    def create_tables():
        from urbancart import warehouse
        conn = get_conn()

        try:
            warehouse.create_tables(conn)
        finally:
            conn.close()

    def _sales_ready(logical_date):
        from airflow.sdk import Variable
        from urbancart import files

        landing_dir = Variable.get("urbancart_landing_dir", default="/opt/airflow/data/landing")
        min_share = float(Variable.get("urbancart_min_store_share", default = 0.8))
        business_date = logical_date.in_timezone("Asia/Tashkent").date() - dt.timedelta(days=1)
        return files.sales_ready(landing_dir, business_date, min_share)

    wait_for_sales = PythonSensor(
        task_id = "wait_for_sales",
        python_callable=_sales_ready,
        mode = "reschedule",
        poke_interval = 10 * 60,
        timeout = 3 * (60 * 60)
    )

    @task
    def load_sales(logical_date=None):
        from urbancart import files, warehouse, transform

        business_date = get_business_date(logical_date)
        landing_dir = Variable.get("urbancart_landing_dir", default="/opt/airflow/data/landing")

        expected = files.expected_stores(landing_dir, business_date)
        found = files.list_sales_files(landing_dir, business_date)
        catalog =  transform.load_catalog(landing_dir)

        batches = {}
        for store_id, path in found.items():
            if store_id in expected:
                batches[store_id] = transform.read_sales_file(path, business_date, catalog)

        conn = get_conn()
        try:
            warehouse.load_sales(conn, business_date, batches)
        finally:
            conn.close()


        total = 0
        for batch in batches.values():
            total += len(batch.rows)

        return {
            "business_date": business_date.isoformat(),
            "stores": len(batches),
            "rows_loaded": total
        }

    @task
    def check_quality(logical_date=None):
        from urbancart import warehouse

        business_date = get_business_date(logical_date)
        max_reject_rate = float(Variable.get("urbancart_max_reject_rate", default = 0.05))

        conn = get_conn()

        try:
            problems = warehouse.check_quality(conn, business_date, max_reject_rate)
        finally:
            conn.close()

        if problems:
            raise AirflowFailException(f"{business_date}: {problems}")

    @task
    def build_daily_summary(logical_date=None):
        from urbancart import warehouse
        conn = get_conn()
        business_date = get_business_date(logical_date)

        try:
            warehouse.build_daily_summary(conn, business_date)
        finally:
            conn.close()

    @task
    def write_report(logical_date=None):
        import json
        from pathlib import Path
        from urbancart import report, files

        conn = get_conn()
        business_date = get_business_date(logical_date)
        landing_dir = Variable.get("urbancart_landing_dir", default="/opt/airflow/data/landing")
        expected = files.expected_stores(landing_dir, business_date)
        found = files.list_sales_files(landing_dir, business_date)
        reports_dir = Variable.get("urbancart_reports_dir", default="/opt/airflow/reports")

        try:
            result = report.build_report(conn, business_date, expected, found)
        finally:
            conn.close()

        folder = Path(reports_dir)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{business_date.isoformat()}.json"
        path.write_text(json.dumps(result, indent=2), encoding="utf-8")






    [create_tables(), wait_for_sales] >> load_sales() >> check_quality() >> build_daily_summary() >> write_report()