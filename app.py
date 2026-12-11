"""Ứng dụng web Streamlit ưu tiên điện thoại: Sài Gòn – Di Chuyển Xanh (M12)."""

from __future__ import annotations

import streamlit as st
from sqlalchemy import func, select

from src.db import get_engine, init_db, stops
from src.etl import load_snapshot_to_db
from src.services.trip_manager import get_active_trip
from src.ui.auth_widget import render_auth_gate
from src.ui.page_dashboard import render_dashboard_page
from src.ui.page_lookup import render_lookup_page
from src.ui.page_my_trips import render_my_trips_page
from src.ui.page_planner import render_planner_page

st.set_page_config(
    page_title="Sài Gòn – Di Chuyển Xanh",
    page_icon="🚇",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# CSS tối ưu một cột và vùng chạm lớn trên màn hình điện thoại
st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.2rem;
        padding-bottom: 2.5rem;
        max-width: 760px;
    }
    div.stButton > button {
        min-height: 44px;
        font-weight: 600;
        border-radius: 8px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def _bootstrap_engine():
    engine = get_engine()
    init_db(engine)
    # Tự động nạp dữ liệu mạng lưới lần đầu nếu bảng stops đang trống
    with engine.connect() as conn:
        count_stops = conn.execute(select(func.count()).select_from(stops)).scalar_one()
    if count_stops == 0:
        load_snapshot_to_db(engine)
    return engine


def main() -> None:
    engine = _bootstrap_engine()

    st.title("🌿 Sài Gòn – Di Chuyển Xanh")
    st.caption("Tra cứu Metro & xe buýt TP.HCM · Gợi ý giờ xuất phát đi học đúng giờ")

    current_user = render_auth_gate(engine)
    if current_user is None:
        return

    # Thanh thông tin tài khoản + nút đăng xuất + cảnh báo chuyến đang đi
    active_trip = get_active_trip(engine, int(current_user["id"]))
    top1, top2 = st.columns([3, 1])
    with top1:
        st.caption(
            f"👤 Đang đăng nhập: **{current_user['display_name']}** (`{current_user['username']}`) · "
            f"DB: `{engine.dialect.name}`"
        )
    with top2:
        if st.button("Đăng xuất", width="stretch"):
            st.session_state.pop("auth_user_id", None)
            st.rerun()

    if active_trip is not None:
        st.warning(
            f"🟢 Bạn đang có chuyến **#{active_trip['id']} ({active_trip['route_label']})** đang đi! "
            "Mở tab **Chuyến của tôi** để bấm **Đã đến nơi**."
        )

    # Điều hướng chính một chạm trên điện thoại
    page = st.radio(
        "Điều hướng",
        options=["planner", "my_trips", "dashboard", "lookup"],
        format_func=lambda p: {
            "planner": "🧭 Lập hành trình",
            "my_trips": "🚌 Chuyến của tôi",
            "dashboard": "📊 Thống kê",
            "lookup": "🔎 Tra cứu tuyến",
        }[p],
        horizontal=True,
        label_visibility="collapsed",
    )
    st.divider()

    if page == "planner":
        render_planner_page(engine, current_user)
    elif page == "my_trips":
        render_my_trips_page(engine, current_user)
    elif page == "dashboard":
        render_dashboard_page(engine, current_user)
    else:
        render_lookup_page(engine)


if __name__ == "__main__":
    main()
