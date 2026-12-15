"""Ứng dụng web Streamlit ưu tiên điện thoại: Sài Gòn – Di Chuyển Xanh (M12)."""

from __future__ import annotations

import streamlit as st
from sqlalchemy import func, select

from src.db import get_engine, init_db, stops
from src.etl import load_snapshot_to_db
from src.services.trip_manager import get_active_trip
from src.ui.auth_widget import render_auth_forms, restore_authenticated_user
from src.ui.page_dashboard import render_dashboard_page
from src.ui.page_lookup import render_lookup_page
from src.ui.page_my_trips import render_my_trips_page
from src.ui.page_planner import render_planner_page
from src.ui.theme import (
    get_theme_mode,
    push_action_popup,
    render_action_popup_if_needed,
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

NAV_OPTIONS: list[str] = ["planner", "my_trips", "dashboard", "lookup"]
NAV_LABELS: dict[str, str] = {
    "planner": "🧭 Tìm đường",
    "my_trips": "🚌 Chuyến của tôi",
    "dashboard": "📊 Thống kê",
    "lookup": "🔎 Tra cứu tuyến",
}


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


def _set_nav_page(target: str) -> None:
    if target in NAV_OPTIONS:
        st.session_state["nav_page"] = target


def _toggle_easy_view() -> None:
    current = get_theme_mode()
    if current == "easyViewHighContrast":
        st.session_state["ui_theme_mode"] = st.session_state.get("_prev_theme_mode", "daylightStandard")
    else:
        st.session_state["_prev_theme_mode"] = current
        st.session_state["ui_theme_mode"] = "easyViewHighContrast"


def main() -> None:
    engine = _bootstrap_engine()
    active_mode = get_theme_mode()
    render_theme_css(active_mode)

    current_user = restore_authenticated_user(engine)

    # Đồng bộ trạng thái trang với st.sidebar (ẩn trên giao diện để chỉ hiển thị 1 thanh điều hướng phẳng)
    if current_user is not None:
        st.session_state.setdefault("nav_page", "planner")
        with st.sidebar:
            page = st.radio(
                "Điều hướng",
                options=NAV_OPTIONS,
                format_func=lambda p: NAV_LABELS[p],
                key="nav_page",
                label_visibility="collapsed",
            )
    else:
        page = "planner"

    is_easy = active_mode == "easyViewHighContrast"

    # Thanh điều hướng đỉnh trang gọn 2 dải liền khối (thay thế hoàn toàn thanh trống mặc định của Streamlit)
    with st.container(key="sg_top_header", border=True):
        with st.container(key="sg_nav_top"):
            if current_user is not None:
                brand_col, u_col, big_col, mode_col, out_col = st.columns(
                    [3.5, 2.0, 1.5, 1.8, 1.2], vertical_alignment="center"
                )
                with brand_col:
                    st.markdown(
                        """
                        <div class="sg-brand-bar">
                            <span class="sg-brand-mark">SG</span>
                            <div style="flex:1;min-width:0">
                                <div class="sg-brand-title">Sài Gòn · Di Chuyển Xanh</div>
                                <div class="sg-brand-sub">Xe buýt &amp; Metro số 1 TP.HCM</div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with u_col:
                    st.caption(f"👤 **{current_user['display_name']}** (@{current_user['username']})")
                with big_col:
                    st.button(
                        "✓ Đang bật Chữ to" if is_easy else "Aa Chữ to & Rõ",
                        key="btn_quick_easy_view",
                        type="primary" if is_easy else "secondary",
                        on_click=_toggle_easy_view,
                        help="Bật hoặc tắt nhanh chế độ chữ to, tương phản cao dễ đọc",
                        width="stretch",
                    )
                with mode_col:
                    render_theme_switcher()
                with out_col:
                    if st.button("Đăng xuất", type="tertiary", width="stretch"):
                        saved_theme = st.session_state.get("ui_theme_mode", "daylightStandard")
                        st.session_state.clear()
                        st.session_state["ui_theme_mode"] = saved_theme
                        st.session_state["auth_logged_out"] = True
                        push_action_popup("info", "Bạn đã đăng xuất khỏi tài khoản.", title="👋 Đã đăng xuất")
                        st.rerun()
            else:
                brand_col, big_col, mode_col = st.columns([5.3, 2.1, 2.6], vertical_alignment="center")
                with brand_col:
                    st.markdown(
                        """
                        <div class="sg-brand-bar">
                            <span class="sg-brand-mark">SG</span>
                            <div style="flex:1;min-width:0">
                                <div class="sg-brand-title">Sài Gòn · Di Chuyển Xanh</div>
                                <div class="sg-brand-sub">Chỉ dẫn Xe buýt &amp; Metro số 1 TP.HCM</div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with big_col:
                    st.button(
                        "✓ Đang bật Chữ to" if is_easy else "Aa Chữ to & Rõ",
                        key="btn_quick_easy_view",
                        type="primary" if is_easy else "secondary",
                        on_click=_toggle_easy_view,
                        help="Bật hoặc tắt nhanh chế độ chữ to, tương phản cao dễ đọc",
                        width="stretch",
                    )
                with mode_col:
                    render_theme_switcher()

        if current_user is not None:
            with st.container(key="sg_flat_nav"):
                nav_cols = st.columns(4)
                for col, nav_key in zip(nav_cols, NAV_OPTIONS):
                    is_active = page == nav_key
                    lbl = f"✓ {NAV_LABELS[nav_key]}" if is_active else NAV_LABELS[nav_key]
                    with col:
                        st.button(
                            lbl,
                            key=f"flat_nav_{nav_key}",
                            type="primary" if is_active else "secondary",
                            on_click=_set_nav_page,
                            args=(nav_key,),
                            width="stretch",
                        )

    render_action_popup_if_needed()

    if current_user is None:
        render_auth_forms(engine)
        return

    active_trip = get_active_trip(engine, int(current_user["id"]))

    if active_trip is not None:
        st.markdown(
            wayfinding_strip_html(
                "🚌",
                f"Đang di chuyển · Chuyến #{active_trip['id']}: {active_trip['route_label']}",
                "Bấm 'Mở Chuyến của tôi' để xem tiến trình chặng hoặc bấm 'Đã đến nơi' khi tới trạm xuống.",
                active_mode,
            ),
            unsafe_allow_html=True,
        )
        if page != "my_trips":
            st.button(
                "🚌 Mở Chuyến của tôi ngay",
                key="banner_open_my_trips",
                type="primary",
                on_click=_set_nav_page,
                args=("my_trips",),
                width="stretch",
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
