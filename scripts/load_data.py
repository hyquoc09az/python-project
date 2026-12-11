"""CLI nhập dữ liệu mạng lưới từ snapshot Project-CK vào PostgreSQL / SQLite (M03)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.data_catalog import SAMPLE_DIR
from src.db import get_engine
from src.etl import load_snapshot_to_db


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="M03: Làm sạch và nhập dữ liệu mạng lưới giao thông")
    parser.add_argument("--database-url", help="URL kết nối DB (mặc định đọc từ DATABASE_URL)")
    parser.add_argument("--sample-dir", type=Path, default=SAMPLE_DIR, help="Thư mục chứa snapshot dữ liệu")
    args = parser.parse_args()

    engine = get_engine(args.database_url)
    report = load_snapshot_to_db(engine, sample_dir=args.sample_dir)
    print(f"Đã nhập dữ liệu vào dialect={engine.dialect.name}:")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
