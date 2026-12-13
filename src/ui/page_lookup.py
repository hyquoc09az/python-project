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
    st.markdown("#### Bản đồ mạng lưới TP.HCM")
    st.caption(
        f"{len(route_codes)} mã buýt và {len(bus_routes)} quan hệ tuyến có dữ liệu trong snapshot "
        f"ngày 10/10/2026. Mỗi chiều hoặc biến thể có thể là một quan hệ tuyến. "
        f"[© OpenStreetMap contributors · ODbL]({OSM_LICENSE_URL})"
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
        st.caption("Đường ray từ OpenStreetMap · 14 ga từ dữ liệu Citylines trong dự án.")
    if mode == "metro":
        window = hours("M1", now_vn().date())
        if window:
            st.info(f"Metro 1 hôm nay · {window[0]}–{window[1]}")
    elif route.get("oh"):
        code = route["ref"]
        if code in ("153", "154", "155", "156V"):
            refs = [code + "_DI", code + "_VE"] if code in ("153", "154") else [code + "_VONG"]
            spans = ["–".join(hours(r, now_vn().date())) for r in refs]
            st.caption("Giờ tham khảo · " + ("Lượt đi " + spans[0] + " · Lượt về " + spans[1]
                                            if len(spans) == 2 else spans[0]))
        else:
            st.caption(f"Khung hoạt động theo OpenStreetMap · {route['oh']}")
    theme_mode = get_theme_mode()
    overview = mode == "bus" and st.checkbox("Hiện tất cả tuyến buýt trong snapshot")
    fmap = build_network_map(bus_routes if overview else [route], mode, show_stops=not overview, theme_mode=theme_mode)
    st_folium(
        fmap,
        width=None,
        height=420,
        returned_objects=[],
        key=f"osm-{mode}-{route.get('id', selected)}-{overview}-{theme_mode}",
    )
    if overview:
        return
    if mode == "bus":
        st.caption(f"Quan hệ OSM {route.get('id', '—')} · Dữ liệu tra cứu, đối chiếu lại lịch và điểm đón trước khi đi.")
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
        "Các tuyến được đánh dấu Tìm đường có cạnh định tuyến trong cơ sở dữ liệu. "
        "Mạng OpenStreetMap phía trên dùng cho tra cứu và hiển thị."
    )

    routes_list = lookup_network_routes(engine)
    if routes_list:
        df_routes = pd.DataFrame(routes_list)
        df_routes["Phạm vi"] = df_routes["is_routable"].map(
            {True: "✅ Tra cứu & Tìm đường", False: "📖 Chỉ tra cứu thứ tự trạm"}
        )
        st.markdown("#### Danh mục tuyến trong cơ sở dữ liệu")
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
    st.caption(f"Hiển thị **{len(rows)}** lượt trạm.")
    if rows:
        df_seq = pd.DataFrame(rows)
        st.dataframe(
            df_seq[["route_code", "direction", "sequence", "stop_occurrence_id", "stop_name"]].rename(
                columns={
                    "route_code": "Tuyến",
                    "direction": "Chiều",
                    "sequence": "Thứ tự",
                    "stop_occurrence_id": "Mã lượt trạm",
                    "stop_name": "Tên trạm",
                }
            ),
            width="stretch",
            hide_index=True,
        )
    else:
        st.info("Không tìm thấy trạm nào khớp từ khóa.")
