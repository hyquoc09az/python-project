"""M06: Thành phần đăng nhập / đăng ký và quản lý phiên người dùng trên Streamlit."""

from __future__ import annotations

from typing import Any

import streamlit as st
from sqlalchemy import Engine

from src.services.auth import (
    _secret_demo_password,
    authenticate_user,
    create_user,
    ensure_demo_users,
    get_user_by_id,
)


def render_auth_gate(engine: Engine) -> dict[str, Any] | None:
    """
    Hiển thị màn hình đăng nhập nếu người dùng chưa xác thực.
    Khi đã đăng nhập, trả về dict thông tin người dùng (kèm user_id trong PostgreSQL).
    """
    ensure_demo_users(engine)

    user_id = st.session_state.get("auth_user_id")
    if user_id is not None:
        user = get_user_by_id(engine, int(user_id))
        if user is not None:
            return user
        st.session_state.pop("auth_user_id", None)

    st.markdown("### 🔐 Đăng nhập Sài Gòn – Di Chuyển Xanh")
    st.caption(
        "Mỗi tài khoản chỉ xem và cập nhật được hành trình, nhật ký chuyến và thống kê của riêng mình."
    )

    tab_login, tab_register = st.tabs(["Đăng nhập", "Tạo tài khoản mới"])

    with tab_login:
        with st.form("login_form", clear_on_submit=False):
            username = st.text_input("Tên đăng nhập", placeholder="huy hoặc hoang")
            password = st.text_input("Mật khẩu", type="password", placeholder="Nhập mật khẩu")
            submitted = st.form_submit_button("Đăng nhập", type="primary", width="stretch")
            if submitted:
                user = authenticate_user(engine, username, password)
                if user is None:
                    st.error("Sai tên đăng nhập hoặc mật khẩu.")
                else:
                    st.session_state["auth_user_id"] = user["id"]
                    st.success(f"Xin chào {user['display_name']}!")
                    st.rerun()

        huy_pw = _secret_demo_password("huy_password", "DEMO_HUY_PASSWORD", "huy123")
        hoang_pw = _secret_demo_password("hoang_password", "DEMO_HOANG_PASSWORD", "hoang123")
        if huy_pw == "huy123" and hoang_pw == "hoang123":
            st.info(
                "Tài khoản thử nghiệm mặc định: `huy` / `huy123` và `hoang` / `hoang123`."
            )
        else:
            st.info(
                "Tài khoản thử nghiệm: `huy` và `hoang` (mật khẩu đang dùng theo cấu hình `.env` / `secrets.toml`)."
            )

    with tab_register:
        with st.form("register_form", clear_on_submit=True):
            new_user = st.text_input("Tên đăng nhập mới", placeholder="vd: sinhvien01")
            new_name = st.text_input("Tên hiển thị", placeholder="vd: Nguyễn Văn A")
            new_pw = st.text_input("Mật khẩu (tối thiểu 4 ký tự)", type="password")
            reg_btn = st.form_submit_button("Đăng ký tài khoản", width="stretch")
            if reg_btn:
                try:
                    created = create_user(engine, new_user, new_name, new_pw)
                    st.session_state["auth_user_id"] = created["id"]
                    st.success(f"Đã tạo tài khoản {created['display_name']} và tự động đăng nhập.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

    return None
