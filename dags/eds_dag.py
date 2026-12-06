"""DAG Apache Airflow: pipeline EDS berjalan sekali sehari setelah batas penerimaan (H+1 pukul 06.00 WIB).
Tujuh tugas berurutan dijalankan di dalam satu proses `etl.pipeline`; tiap tugas hanya berjalan bila tugas
sebelumnya berhasil, dan galat di tugas mana pun menghentikan proses dengan kode keluar bukan nol sehingga
Airflow menandai DAG gagal.  (Berkas ini belum diuji di instalasi Airflow; sintaksnya standar Airflow 2.x.)"""
import pendulum
from airflow import DAG
from airflow.operators.bash import BashOperator

with DAG(
    dag_id="eds_pipeline_harian",
    schedule="10 6 * * *",                                   # 06.10 WIB, sesudah tenggat 06.00
    start_date=pendulum.datetime(2022, 8, 1, tz="Asia/Jakarta"),
    catchup=False,
    default_args={"retries": 1},
    tags=["eds"],
) as dag:
    BashOperator(
        task_id="jalankan_pipeline",
        # {{ ds }} = tanggal data (kemarin) pada jadwal harian
        bash_command="cd /opt/eds && python -m etl.pipeline --input /data/eds_masuk --tanggal {{ ds }}",
        env={"EDS_DSN": "host=localhost dbname=eds user=eds_bi sslmode=require"},
        append_env=True,
    )
