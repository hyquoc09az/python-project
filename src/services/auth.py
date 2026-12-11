"""M06: Xác thực tài khoản, ánh xạ user_id PostgreSQL và kiểm tra quyền sở hữu dữ liệu."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from typing import Any

from sqlalchemy import Engine, select

from src.db import now_vn, users

PBKDF2_ITERATIONS = 120_000


def hash_password(password: str) -> str:
    """Băm mật khẩu bằng PBKDF2-HMAC-SHA256 kèm salt ngẫu nhiên."""
    if not password or len(password) < 4:
        raise ValueError("Mật khẩu phải có ít nhất 4 ký tự.")
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Kiểm tra mật khẩu so với chuỗi băm lưu trong cơ sở dữ liệu."""
    try:
        algo, iter_str, salt, expected_hex = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
    except ValueError:
        return False

    actual_hex = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    ).hex()
    return hmac.compare_digest(actual_hex, expected_hex)


def _public_user_dict(row: Any) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "username": row["username"],
        "display_name": row["display_name"],
        "email": row["email"],
        "role": row["role"],
        "is_active": bool(row["is_active"]),
        "created_at": row["created_at"],
    }


def get_user_by_username(engine: Engine, username: str) -> dict[str, Any] | None:
    uname = username.strip().lower()
    with engine.connect() as conn:
        row = conn.execute(select(users).where(users.c.username == uname)).mappings().first()
    return _public_user_dict(row) if row else None


def get_user_by_id(engine: Engine, user_id: int) -> dict[str, Any] | None:
    with engine.connect() as conn:
        row = conn.execute(select(users).where(users.c.id == user_id)).mappings().first()
    return _public_user_dict(row) if row else None


def create_user(
    engine: Engine,
    username: str,
    display_name: str,
    password: str,
    email: str | None = None,
    role: str = "member",
) -> dict[str, Any]:
    """Tạo mới người dùng trong bảng users và trả về thông tin an toàn (không chứa hash)."""
    uname = username.strip().lower()
    if not uname or len(uname) < 2:
        raise ValueError("Tên đăng nhập phải có ít nhất 2 ký tự.")
    dname = display_name.strip() or uname
    pw_hash = hash_password(password)
    now = now_vn()

    with engine.begin() as conn:
        existing = conn.execute(select(users.c.id).where(users.c.username == uname)).first()
        if existing is not None:
            raise ValueError(f"Tên đăng nhập '{uname}' đã tồn tại.")

        result = conn.execute(
            users.insert().values(
                username=uname,
                display_name=dname,
                email=email.strip().lower() if email else None,
                password_hash=pw_hash,
                role=role,
                is_active=True,
                created_at=now,
            )
        )
        user_id = int(result.inserted_primary_key[0])
        row = conn.execute(select(users).where(users.c.id == user_id)).mappings().one()
    return _public_user_dict(row)


def authenticate_user(engine: Engine, username: str, password: str) -> dict[str, Any] | None:
    """Xác thực tài khoản và trả về ánh xạ user_id từ PostgreSQL nếu hợp lệ."""
    uname = username.strip().lower()
    if not uname or not password:
        return None
    with engine.connect() as conn:
        row = conn.execute(select(users).where(users.c.username == uname)).mappings().first()
    if not row or not row["is_active"]:
        return None
    if not verify_password(password, row["password_hash"]):
        return None
    return _public_user_dict(row)


def _secret_demo_password(key: str, env_var: str, default: str) -> str:
    if os.environ.get(env_var):
        return os.environ[env_var]
    try:
        import streamlit as st

        if hasattr(st, "secrets") and "demo_users" in st.secrets and key in st.secrets["demo_users"]:
            return str(st.secrets["demo_users"][key])
    except Exception:
        pass
    return default


def ensure_demo_users(engine: Engine) -> list[dict[str, Any]]:
    """Đảm bảo 2 tài khoản thử nghiệm của nhóm (huy, hoang) tồn tại trong cơ sở dữ liệu."""
    demo_specs = [
        (
            "huy",
            "Hồ Quốc Huy",
            _secret_demo_password("huy_password", "DEMO_HUY_PASSWORD", "huy123"),
            "huy@saigonxanh.local",
        ),
        (
            "hoang",
            "Võ Nguyễn Minh Hoàng",
            _secret_demo_password("hoang_password", "DEMO_HOANG_PASSWORD", "hoang123"),
            "hoang@saigonxanh.local",
        ),
    ]
    created_or_found: list[dict[str, Any]] = []
    for uname, dname, pwd, email in demo_specs:
        existing = get_user_by_username(engine, uname)
        if existing is not None:
            created_or_found.append(existing)
        else:
            created_or_found.append(create_user(engine, uname, dname, pwd, email=email))
    return created_or_found


def assert_user_owns_record(record_user_id: int, current_user_id: int) -> None:
    """Kiểm tra quyền sở hữu bản ghi theo user_id."""
    if int(record_user_id) != int(current_user_id):
        raise PermissionError("Bạn không có quyền truy cập hoặc thay đổi dữ liệu của người dùng khác.")
