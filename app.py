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
from src.ui.theme import (
    THEME_MODE_LABELS,
    get_theme_mode,
    render_theme_css,
    render_theme_switcher,
    wayfinding_strip_html,
)

st.set_page_config(
    page_title="Sài Gòn – Di Chuyển Xanh",
    page_icon="🚇",
    layout="wide",
    initial_sidebar_state="collapsed",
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
    active_mode = get_theme_mode()
    render_theme_css(active_mode)

    mode_badge = THEME_MODE_LABELS.get(active_mode, "☀️ Sáng Tiêu chuẩn")
    st.markdown(
        f"""
        <div class="sg-brand-bar">
            <span class="sg-brand-mark">SG</span>
            <div style="flex:1;min-width:0">
                <div class="sg-brand-title">Sài Gòn · Di Chuyển Xanh</div>
                <div class="sg-brand-sub">Chỉ dẫn Xe buýt &amp; Metro TP.HCM · Chế độ: <b>{mode_badge}</b></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    current_user = render_auth_gate(engine)
    if current_user is None:
        return

    # Thanh tài khoản + nút đăng xuất, ngay dưới là thanh chuyển 3 chế độ rộng rãi không bị cắt chữ
    active_trip = get_active_trip(engine, int(current_user["id"]))
    u_col, out_col = st.columns([8.2, 1.8], vertical_alignment="center")
    with u_col:
        st.caption(f"👤 **{current_user['display_name']}** (@{current_user['username']})")
    with out_col:
        if st.button("Đăng xuất", type="tertiary", width="stretch"):
            saved_theme = st.session_state.get("ui_theme_mode", "daylightStandard")
            st.session_state.clear()
            st.session_state["ui_theme_mode"] = saved_theme
            st.rerun()

    render_theme_switcher()

    if active_trip is not None:
        st.markdown(
            wayfinding_strip_html(
                "🚌",
                f"Đang di chuyển · Chuyến #{active_trip['id']}: {active_trip['route_label']}",
                "Mở mục 'Chuyến của tôi' để xem tiến trình chặng và bấm 'Đã đến nơi' khi tới trạm xuống.",
                active_mode,
            ),
            unsafe_allow_html=True,
        )

    # Điều hướng chính một chạm — vùng chạm lớn 48px / 60px, tiếng Việt thuần 100%
    page = st.radio(
        "Điều hướng",
        options=["planner", "my_trips", "dashboard", "lookup"],
        format_func=lambda p: {
            "planner": "🧭 Tìm đường",
            "my_trips": "🚌 Chuyến của tôi",
            "dashboard": "📊 Thống kê",
            "lookup": "🔎 Tra cứu tuyến",
        }[p],
        horizontal=True,
        label_visibility="collapsed",
    )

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
