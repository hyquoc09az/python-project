"""Tra cứu mạng lưới OpenStreetMap và các tuyến trong cơ sở dữ liệu."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from sqlalchemy import Engine
from streamlit_folium import st_folium

from src.etl.clean_and_load import clean_metro_stations
from src.services.osm_network import OSM_LICENSE_URL, load_osm_routes
from src.db import now_vn
from src.services.service_hours import hours
from src.services.route_planner import lookup_network_routes, lookup_route_stop_sequence
from src.ui.map_view import build_network_map
from src.ui.searchable_select import searchable_select
from src.ui.theme import get_theme_mode


def render_lookup_page(engine: Engine) -> None:
    st.subheader("🔎 Tra cứu tuyến & thứ tự trạm")
    _render_osm_lookup()
    with st.expander("Dữ liệu đang nạp trong cơ sở dữ liệu"):
        _render_database_lookup(engine)


def _render_osm_lookup() -> None:
    bus_routes = load_osm_routes("bus")
    route_codes = {route["ref"] for route in bus_routes if route["ref"]}
    st.markdown("#### Bản đồ tuyến xe buýt & Metro TP.HCM")
    st.caption(
        f"Hiện có {len(route_codes)} mã tuyến xe buýt và tuyến Metro số 1. "
        "Chọn mã tuyến bên dưới để xem lộ trình và danh sách các trạm đi qua."
    )
    mode_label = st.radio("Phương tiện", ["Xe buýt", "Metro số 1"], horizontal=True, key="osm_mode")
    mode = "bus" if mode_label == "Xe buýt" else "metro"
    routes = bus_routes if mode == "bus" else load_osm_routes("metro")
    if mode == "bus":
        ordered_codes = sorted(route_codes)
        default_index = ordered_codes.index("153") if "153" in route_codes else 0
        code = searchable_select(
            "Mã tuyến buýt",
            ordered_codes,
            index=default_index,
            key="lookup_osm_bus_code",
            search_placeholder="Tìm nhanh mã tuyến (vd: 153, 01, 52)...",
        )
        variants = [route for route in routes if route["ref"] == code]
    else:
        variants = routes
    selected = st.selectbox("Chiều hoặc biến thể", range(len(variants)), format_func=lambda i: variants[i]["n"])
    route = variants[selected]
    if mode == "metro":
        stations, _ = clean_metro_stations()
        stations = stations.sort_values("station_sequence", ascending=route["fr"] == "Bến Thành")
        route = {**route, "s": list(stations[["lon", "lat", "stop_name"]].itertuples(index=False, name=None))}
        st.caption("14 ga Metro số 1 từ Bến Thành đến Bến xe Suối Tiên.")
    if mode == "metro":
        window = hours("M1", now_vn().date())
        if window:
            st.info(f"Giờ chạy Metro số 1 hôm nay: {window[0]} – {window[1]}")
    elif route.get("oh"):
        code = route["ref"]
        if code in ("153", "154", "155", "156V"):
            refs = [code + "_DI", code + "_VE"] if code in ("153", "154") else [code + "_VONG"]
            spans = ["–".join(hours(r, now_vn().date())) for r in refs]
            st.caption("Giờ hoạt động tham khảo: " + ("Lượt đi " + spans[0] + " · Lượt về " + spans[1]
                                                       if len(spans) == 2 else spans[0]))
        else:
            st.caption(f"Giờ hoạt động tham khảo: {route['oh']}")
    theme_mode = get_theme_mode()
    overview = mode == "bus" and st.checkbox("Xem nhiều tuyến buýt cùng lúc (chia nhóm để máy chạy mượt)")
    if overview:
        page_size = 25
        total_pages = max(1, (len(bus_routes) + page_size - 1) // page_size)
        page_num = st.selectbox(
            "Chọn nhóm tuyến hiển thị",
            list(range(1, total_pages + 1)),
            format_func=lambda p: f"Nhóm {p}/{total_pages} (tuyến {(p - 1) * page_size + 1}–{min(p * page_size, len(bus_routes))})",
            key="lookup_bus_overview_page",
        )
        subset = bus_routes[(page_num - 1) * page_size : page_num * page_size]
        fmap = build_network_map(subset, mode, show_stops=False, theme_mode=theme_mode)
    else:
        fmap = build_network_map([route], mode, show_stops=True, theme_mode=theme_mode)
    st_folium(
        fmap,
        width=None,
        height=420,
        returned_objects=[],
        key=f"osm-{mode}-{route.get('id', selected)}-{overview}-{theme_mode}",
    )
    if overview:
        return
    if route.get("s"):
        st.markdown("**Danh sách trạm đi qua**")
        st.dataframe(
            pd.DataFrame(
                [(i, name or "Chưa có tên") for i, (_, _, name) in enumerate(route["s"], 1)],
                columns=["Thứ tự", "Tên trạm"],
            ),
            width="stretch", hide_index=True,
        )
    with st.expander("ℹ️ Thông tin kỹ thuật (OpenStreetMap & tọa độ)", expanded=False):
        st.caption(
            f"Nguồn bản đồ: {len(bus_routes)} lộ trình buýt từ dữ liệu tổng hợp ngày 10/10/2026 · "
            f"[© OpenStreetMap contributors · ODbL]({OSM_LICENSE_URL})"
        )
        if mode == "bus":
            st.caption(f"Mã đối chiếu bản đồ: {route.get('id', '—')}")
        if route.get("s"):
            st.dataframe(
                pd.DataFrame(
                    [(i, name or "Chưa có tên", lat, lon) for i, (lon, lat, name) in enumerate(route["s"], 1)],
                    columns=["Thứ tự", "Trạm", "Vĩ độ", "Kinh độ"],
                ),
                width="stretch", hide_index=True,
            )


def _render_database_lookup(engine: Engine) -> None:
    st.caption(
        "Danh sách các tuyến và thứ tự trạm dùng để tìm đường và gợi ý giờ đi trong ứng dụng."
    )

    routes_list = lookup_network_routes(engine)
    if routes_list:
        df_routes = pd.DataFrame(routes_list)
        df_routes["Phạm vi"] = df_routes["is_routable"].map(
            {True: "✅ Hỗ trợ tìm đường", False: "📖 Chỉ tra cứu trạm"}
        )
        st.markdown("#### Danh mục tuyến chính")
        st.dataframe(
            df_routes[["route_code", "route_name", "mode", "direction", "wait_min", "Phạm vi"]].rename(
                columns={
                    "route_code": "Mã tuyến",
                    "route_name": "Tên tuyến",
                    "mode": "Loại",
                    "direction": "Chiều",
                    "wait_min": "Chờ TB (phút)",
                }
            ),
            width="stretch",
            hide_index=True,
        )

    st.markdown("#### Thứ tự trạm theo tuyến và chiều")
    all_seq_rows = lookup_route_stop_sequence(engine=engine)
    db_seq_codes = sorted({r["route_code"] for r in all_seq_rows})
    if "M1" in db_seq_codes:
        db_seq_codes.remove("M1")
        db_seq_codes.insert(0, "M1")
    seq_routes = ["Tất cả"] + db_seq_codes
    c1, c2 = st.columns(2)
    with c1:
        selected_route = st.selectbox("Chọn tuyến", seq_routes)
    with c2:
        keyword = st.text_input("Tìm tên trạm", placeholder="vd: An Phú, Bến Thành, Thảo Điền...")

    rows = lookup_route_stop_sequence(
        engine=engine,
        route_code=None if selected_route == "Tất cả" else selected_route,
        keyword=keyword or None,
    )
    st.caption(f"Tìm thấy **{len(rows)}** trạm dừng.")
    if rows:
        df_seq = pd.DataFrame(rows)
        st.dataframe(
            df_seq[["route_code", "direction", "sequence", "stop_name"]].rename(
                columns={
                    "route_code": "Tuyến",
                    "direction": "Chiều",
                    "sequence": "Thứ tự",
                    "stop_name": "Tên trạm",
                }
            ),
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("Không tìm thấy trạm nào khớp từ khóa.")
