"""
Zero-CLI Cloud MySQL Exporter & Importer for Krushi Samruddhi Odisha AI.
Preserves full UTF-8 (utf8mb4) Odia Unicode across all 18 MySQL 8.0 tables.

Usage:
  1. Export local MySQL database to a compressed SQL dump:
       .\\backend\\venv\\Scripts\\python.exe database\\export_and_import_cloud_db.py export

  2. Import compressed SQL dump into Free Aiven / TiDB Cloud MySQL over TLS:
       .\\backend\\venv\\Scripts\\python.exe database\\export_and_import_cloud_db.py import ^
           --host <AIVEN_HOST> --port <AIVEN_PORT> --user avnadmin ^
           --password <AIVEN_PASS> --database defaultdb
"""
import argparse
import gzip
import os
import ssl
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pymysql

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "backend"))
from config import Config  # noqa: E402

DEFAULT_DUMP = PROJECT_DIR / "database" / "backups" / "krushi_samruddhi_odisha_cloud.sql.gz"
BATCH_SIZE = 250


def _sql_literal(conn, val) -> str:
    if val is None:
        return "NULL"
    if isinstance(val, bool):
        return "1" if val else "0"
    if isinstance(val, (int, float, Decimal)):
        return str(val)
    if isinstance(val, (datetime, date)):
        return f"'{val.isoformat(sep=' ') if isinstance(val, datetime) else val.isoformat()}'"
    if isinstance(val, (bytes, bytearray)):
        return "0x" + val.hex()
    return conn.escape(str(val))


def export_local_db(output_path: Path):
    output_path.parent.mkdir(parents=True, exist_ok=True)
    conn = pymysql.connect(
        host=Config.MYSQL_HOST,
        port=Config.MYSQL_PORT,
        user=Config.MYSQL_USER,
        password=Config.MYSQL_PASSWORD,
        database=Config.MYSQL_DATABASE,
        charset="utf8mb4",
    )
    total_rows = 0
    try:
        with conn.cursor() as cur, gzip.open(output_path, "wt", encoding="utf-8") as gz:
            gz.write("-- Krushi Samruddhi Odisha AI Cloud MySQL 8.0 Dump (utf8mb4)\n")
            gz.write("SET NAMES utf8mb4;\n")
            gz.write("SET FOREIGN_KEY_CHECKS = 0;\n")
            gz.write("SET SQL_MODE = 'NO_AUTO_VALUE_ON_ZERO';\n\n")

            cur.execute("SHOW TABLES")
            tables = [r[0] for r in cur.fetchall()]
            print(f"[INFO] Exporting {len(tables)} tables from '{Config.MYSQL_DATABASE}'...")

            for tbl in tables:
                cur.execute(f"SHOW CREATE TABLE `{tbl}`")
                create_ddl = cur.fetchone()[1]
                gz.write(f"DROP TABLE IF EXISTS `{tbl}`;\n")
                gz.write(create_ddl + ";\n\n")

                cur.execute(f"SELECT * FROM `{tbl}`")
                col_names = [desc[0] for desc in cur.description]
                cols_sql = ", ".join(f"`{c}`" for c in col_names)
                tbl_rows = 0
                while True:
                    rows = cur.fetchmany(BATCH_SIZE)
                    if not rows:
                        break
                    values_chunks = [
                        "(" + ", ".join(_sql_literal(conn, v) for v in row) + ")"
                        for row in rows
                    ]
                    gz.write(f"INSERT INTO `{tbl}` ({cols_sql}) VALUES\n")
                    gz.write(",\n".join(values_chunks) + ";\n")
                    tbl_rows += len(rows)
                gz.write("\n")
                total_rows += tbl_rows
                print(f"  - {tbl:24s}: {tbl_rows:6d} rows")

            gz.write("SET FOREIGN_KEY_CHECKS = 1;\n")
    finally:
        conn.close()

    size_mb = output_path.stat().st_size / (1024 * 1024)
    print(f"\n[PASS] Exported {len(tables)} tables ({total_rows:,} rows) -> {output_path} ({size_mb:.2f} MB)")


def import_cloud_db(dump_path: Path, host: str, port: int, user: str, password: str, database: str, use_ssl: bool):
    if not dump_path.exists():
        raise FileNotFoundError(f"Dump file not found: {dump_path}")

    ssl_ctx = None
    if use_ssl:
        ssl_ctx = ssl.create_default_context()
        ssl_ctx.check_hostname = False
        ssl_ctx.verify_mode = ssl.CERT_NONE

    print(f"[INFO] Connecting to cloud MySQL {host}:{port}/{database} (TLS={use_ssl})...")
    conn = pymysql.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        database=database,
        charset="utf8mb4",
        ssl=ssl_ctx,
        autocommit=False,
    )
    executed = 0
    try:
        with conn.cursor() as cur, gzip.open(dump_path, "rt", encoding="utf-8") as gz:
            stmt_lines = []
            for raw_line in gz:
                stripped = raw_line.strip()
                if not stripped or stripped.startswith("--"):
                    continue
                stmt_lines.append(raw_line)
                if stripped.endswith(";"):
                    sql_stmt = "".join(stmt_lines).strip()
                    stmt_lines = []
                    cur.execute(sql_stmt)
                    executed += 1
                    if executed % 50 == 0:
                        conn.commit()
                        print(f"  ... executed {executed} SQL batches")
            conn.commit()
            cur.execute("SHOW TABLES")
            tables = [r[0] for r in cur.fetchall()]
            cur.execute("SELECT COUNT(*) FROM villages")
            v_cnt = cur.fetchone()[0]
            print(f"\n[PASS] Cloud import complete! {len(tables)} tables created, {v_cnt:,} Odisha villages verified.")
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="Export local MySQL or import into free cloud MySQL (Aiven/TiDB).")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_exp = sub.add_parser("export", help="Export local MySQL DB to compressed utf8mb4 SQL dump")
    p_exp.add_argument("--output", type=Path, default=DEFAULT_DUMP)

    p_imp = sub.add_parser("import", help="Import compressed dump into cloud MySQL over TLS")
    p_imp.add_argument("--input", type=Path, default=DEFAULT_DUMP)
    p_imp.add_argument("--host", required=True)
    p_imp.add_argument("--port", type=int, required=True)
    p_imp.add_argument("--user", required=True)
    p_imp.add_argument("--password", required=True)
    p_imp.add_argument("--database", required=True)
    p_imp.add_argument("--no-ssl", action="store_true")

    args = parser.parse_args()
    if args.cmd == "export":
        export_local_db(args.output)
    else:
        import_cloud_db(args.input, args.host, args.port, args.user, args.password, args.database, not args.no_ssl)


if __name__ == "__main__":
    main()
