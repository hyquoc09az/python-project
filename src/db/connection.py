"""M02: Quản lý kết nối PostgreSQL (SQLAlchemy Core + Psycopg 3) và quy ước múi giờ."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import Engine, create_engine, event, text

from .schema import metadata


def _ensure_windows_libpq() -> None:
    """Trên Windows có sẵn PostgreSQL, bổ sung thư mục bin chứa libpq.dll để Psycopg 3 hoạt động ổn định."""
    if os.name != "nt":
        return
    pg_root = Path(r"C:\Program Files\PostgreSQL")
    if not pg_root.is_dir():
        return
    versions = sorted(pg_root.iterdir(), reverse=True)
    for ver in versions:
        bin_dir = ver / "bin"
        if (bin_dir / "libpq.dll").is_file():
            bin_str = str(bin_dir)
            if bin_str not in os.environ.get("PATH", ""):
                os.environ["PATH"] = bin_str + os.pathsep + os.environ.get("PATH", "")
            if hasattr(os, "add_dll_directory"):
                try:
                    os.add_dll_directory(bin_str)
                except OSError:
                    pass
            os.environ.setdefault("PSYCOPG_IMPL", "python")
            break


_ensure_windows_libpq()

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None  # type: ignore[assignment]

ROOT_DIR = Path(__file__).resolve().parent.parent.parent

try:
    DEFAULT_TZ: timezone | ZoneInfo = ZoneInfo("Asia/Ho_Chi_Minh")
except Exception:  # pragma: no cover
    DEFAULT_TZ = timezone(timedelta(hours=7))


def now_vn() -> datetime:
    """Trả về thời điểm hiện tại có múi giờ Asia/Ho_Chi_Minh (+07:00)."""
    return datetime.now(DEFAULT_TZ)


def to_vn_tz(dt: datetime | None) -> datetime | None:
    """Chuẩn hóa datetime sang có múi giờ Asia/Ho_Chi_Minh (+07:00), bỏ qua NaT."""
    if dt is None or str(dt) == "NaT":
        return None
    if hasattr(dt, "to_pydatetime"):
        dt = dt.to_pydatetime()
    if dt.tzinfo is None:
        return dt.replace(tzinfo=DEFAULT_TZ)
    return dt.astimezone(DEFAULT_TZ)


def first_valid_vn_dt(row: Any, *cols: str) -> datetime | None:
    """Lấy mốc thời gian hợp lệ đầu tiên trong row (an toàn với None, NaN, pd.NaT và chuỗi ISO)."""
    for col in cols:
        val = row.get(col)
        if val is None or (isinstance(val, float) and val != val) or str(val) == "NaT":
            continue
        if isinstance(val, str):
            val = datetime.fromisoformat(val)
        if isinstance(val, datetime):
            parsed = to_vn_tz(val)
            if parsed is not None:
                return parsed
    return None


def normalize_database_url(url: str) -> str:
    """Chuẩn hóa URL kết nối để ưu tiên driver Psycopg 3 cho PostgreSQL."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://") and "+psycopg" not in cleaned:
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


def _read_streamlit_secret_db_url() -> str | None:
    try:
        import streamlit as st

        if hasattr(st, "secrets") and "DATABASE_URL" in st.secrets:
            return str(st.secrets["DATABASE_URL"])
        if hasattr(st, "secrets") and "database" in st.secrets and "url" in st.secrets["database"]:
            return str(st.secrets["database"]["url"])
    except Exception:
        return None
    return None


def get_database_url(explicit_url: str | None = None) -> str:
    """Lấy URL cơ sở dữ liệu theo thứ tự: tham số -> biến môi trường -> .env -> st.secrets -> mặc định cục bộ."""
    if explicit_url:
        return normalize_database_url(explicit_url)

    if load_dotenv is not None:
        env_file = ROOT_DIR / ".env"
        if env_file.exists():
            load_dotenv(env_file, override=False)

    env_url = os.environ.get("DATABASE_URL")
    if env_url:
        return normalize_database_url(env_url)

    secret_url = _read_streamlit_secret_db_url()
    if secret_url:
        return normalize_database_url(secret_url)

    # Fallback cục bộ (chỉ dùng khi chưa cấu hình PostgreSQL DATABASE_URL)
    default_sqlite = ROOT_DIR / "data" / "local_demo.db"
    default_sqlite.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{default_sqlite.as_posix()}"


def get_engine(database_url: str | None = None, echo: bool = False) -> Engine:
    """Tạo SQLAlchemy Engine với Psycopg 3 cho PostgreSQL hoặc SQLite (bật FK) cho kiểm thử."""
    url = get_database_url(database_url)
    kwargs: dict[str, Any] = {"echo": echo, "future": True, "pool_pre_ping": True}

    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    engine = create_engine(url, **kwargs)

    if engine.dialect.name == "sqlite":
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    elif engine.dialect.name == "postgresql":
        @event.listens_for(engine, "connect")
        def _set_pg_timezone(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("SET TIME ZONE 'Asia/Ho_Chi_Minh'")
            cursor.close()

    return engine


def init_db(engine: Engine) -> None:
    """Tạo toàn bộ bảng và ràng buộc từ metadata."""
    metadata.create_all(engine)


def check_connection(engine: Engine) -> dict[str, Any]:
    """Kiểm tra kết nối nhanh và trả về thông tin dialect."""
    with engine.connect() as conn:
        val = conn.execute(text("SELECT 1")).scalar_one()
    return {"ok": val == 1, "dialect": engine.dialect.name}
