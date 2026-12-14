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

_SIDEBAR_AUTO_CLOSE_COMPONENT = (
    st.components.v2.component(
        "saigon_sidebar_autoclose",
        html='<div style="display:none" aria-hidden="true"></div>',
        css="",
        js="""
        export default function(component) {
            const { data } = component;

            function isSidebarOpen(sidebar) {
                if (!sidebar) return false;
                const toggleBtn = sidebar.querySelector(
                    '[data-testid="stSidebarCollapseButton"] button, [aria-controls="stSidebar"]'
                );
                if (toggleBtn && toggleBtn.hasAttribute("aria-expanded")) {
                    return toggleBtn.getAttribute("aria-expanded") === "true";
                }
                const rect = sidebar.getBoundingClientRect();
                return rect.width > 40 && rect.right > 20;
            }

            function closeSidebar() {
                const sidebar = document.querySelector('[data-testid="stSidebar"]');
                if (!isSidebarOpen(sidebar)) return;
                const btn = sidebar.querySelector(
                    '[data-testid="stSidebarCollapseButton"] button, [data-testid="stSidebarHeader"] button'
                );
                if (btn) btn.click();
            }

            const pageKey = String(data?.page || "");
            if (window.__SG_LAST_NAV_PAGE__ && window.__SG_LAST_NAV_PAGE__ !== pageKey) {
                setTimeout(closeSidebar, 60);
            }
            window.__SG_LAST_NAV_PAGE__ = pageKey;

            function onDocPointerDown(e) {
                const sidebar = document.querySelector('[data-testid="stSidebar"]');
                if (!isSidebarOpen(sidebar)) return;
                const target = e.target;
                if (!target) return;
                if (sidebar.contains(target)) return;
                if (target.closest && target.closest('[data-testid="stExpandSidebarButton"]')) return;
                closeSidebar();
            }

            function onWindowBlur() {
                setTimeout(() => {
                    const active = document.activeElement;
                    const sidebar = document.querySelector('[data-testid="stSidebar"]');
                    if (active && active.tagName === "IFRAME" && sidebar && !sidebar.contains(active)) {
                        closeSidebar();
                    }
                }, 20);
            }

            document.addEventListener("pointerdown", onDocPointerDown, true);
            window.addEventListener("blur", onWindowBlur);
            return () => {
                document.removeEventListener("pointerdown", onDocPointerDown, true);
                window.removeEventListener("blur", onWindowBlur);
            };
        }
        """,
    )
    if (hasattr(st, "components") and hasattr(st.components, "v2"))
    else None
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

    current_user = restore_authenticated_user(engine)

    with st.container(key="sg_top_header", border=True):
        brand_col, mode_col = st.columns([7.2, 2.8], vertical_alignment="center")
        with brand_col:
            st.markdown(
                """
                <div class="sg-brand-bar">
                    <span class="sg-brand-mark">SG</span>
                    <div style="flex:1;min-width:0">
                        <div class="sg-brand-title">Sài Gòn · Di Chuyển Xanh</div>
                        <div class="sg-brand-sub">Chỉ dẫn Xe buýt &amp; Metro TP.HCM</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with mode_col:
            render_theme_switcher()

        if current_user is not None:
            st.markdown('<div class="sg-header-divider"></div>', unsafe_allow_html=True)
            u_col, out_col = st.columns([8.2, 1.8], vertical_alignment="center")
            with u_col:
                st.caption(f"👤 **{current_user['display_name']}** (@{current_user['username']})")
            with out_col:
                if st.button("Đăng xuất", type="tertiary", width="stretch"):
                    saved_theme = st.session_state.get("ui_theme_mode", "daylightStandard")
                    st.session_state.clear()
                    st.session_state["ui_theme_mode"] = saved_theme
                    st.session_state["auth_logged_out"] = True
                    st.rerun()

    if current_user is None:
        render_auth_forms(engine)
        return

    active_trip = get_active_trip(engine, int(current_user["id"]))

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

    # Điều hướng chính đặt trong sidebar bên trái (dạng dòng text gọn, tự đóng khi chuyển trang/chạm ngoài)
    with st.sidebar:
        page = st.radio(
            "Điều hướng",
            options=["planner", "my_trips", "dashboard", "lookup"],
            format_func=lambda p: {
                "planner": "🧭 Tìm đường",
                "my_trips": "🚌 Chuyến của tôi",
                "dashboard": "📊 Thống kê",
                "lookup": "🔎 Tra cứu tuyến",
            }[p],
            key="nav_page",
            label_visibility="collapsed",
        )

    if _SIDEBAR_AUTO_CLOSE_COMPONENT is not None:
        _SIDEBAR_AUTO_CLOSE_COMPONENT(key="sidebar_autoclose", data={"page": page})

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
