#!/usr/bin/env bash
# Membuat basis data eds dan menjalankan semua skrip SQL berurutan.
# Pemakaian:  ./buat_basis_data.sh [host] [port] [pengguna_super]
set -euo pipefail
HOST=${1:-localhost}; PORT=${2:-5432}; USR=${3:-postgres}
psql -h "$HOST" -p "$PORT" -U "$USR" -v ON_ERROR_STOP=1 -c "CREATE DATABASE eds" || echo "(basis data eds sudah ada)"
for f in sql/01_skema.sql sql/02_seed_aturan.sql sql/03_view_kpi.sql sql/04_keamanan_rls.sql sql/05_retensi.sql; do
  echo ">> $f"; psql -h "$HOST" -p "$PORT" -U "$USR" -d eds -v ON_ERROR_STOP=1 -q -f "$f"
done
echo "Selesai. Buat akun pipeline:  CREATE ROLE eds_etl LOGIN PASSWORD '...'; GRANT eds_bi TO eds_etl;"
