"""M08: Trang Chuyến của tôi — hành trình đã lưu, chuyến đang đi và CRUD nhật ký trên điện thoại."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

import streamlit as st
import streamlit.components.v1 as components
from sqlalchemy import Engine
from streamlit_folium import st_folium

from src.db import DEFAULT_TZ, now_vn, to_vn_tz
from src.services.city_planner import all_city_route_codes, network as city_network
from src.services.dashboard_stats import list_user_route_codes, load_user_trips_df
from src.services.route_planner import list_routable_stops, lookup_network_routes
from src.ui.map_view import build_route_map
from src.ui.searchable_select import searchable_select
from src.ui.theme import (
    get_theme_mode,
    get_tokens,
    render_voice_and_share_bar,
    transit_badge_html,
    wayfinding_strip_html,
)
from src.services.trip_manager import (
    STATUS_LABELS,
    clone_trip_as_planned,
    complete_trip,
    create_manual_trip,
    delete_saved_route,
    delete_trip,
    format_fare_display,
    get_active_trip,
    is_planned_trip_overdue,
    list_saved_routes,
    list_trips,
    split_planned_trips,
    start_trip,
    update_trip,
)


def _fmt_dt(dt: datetime | None) -> str:
    local = to_vn_tz(dt)
    return local.strftime("%d/%m/%Y %H:%M") if local else "—"


def _parse_geo_code(code: str | None) -> tuple[float, float] | None:
    """Giải mã tọa độ được nhúng dạng GEO:lat,lon trong mã điểm của chặng đi bộ tự do."""
    if not code or not code.startswith("GEO:"):
        return None
    try:
        lat_s, lon_s = code[4:].split(",", 1)
        lat, lon = float(lat_s), float(lon_s)
        if -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0:
            return lat, lon
    except (TypeError, ValueError):
        return None
    return None


def _build_trip_map_option(engine: Engine, trip: dict[str, Any]) -> tuple[dict[str, Any], dict[str, dict[str, Any]]] | None:
    """Khôi phục bản đồ hành trình cho một chuyến đã lưu từ trip_legs và tọa độ mạng lưới."""
    stops_list = list_routable_stops(engine)
    stop_map: dict[str, dict[str, Any]] = {
        s["stop_code"]: {"id": s["stop_code"], "name": s["stop_name"], "lat": s["lat"], "lon": s["lon"]}
        for s in stops_list
        if s.get("lat") is not None and s.get("lon") is not None
    }
    try:
        city_points, city_names, *_ = city_network()
    except Exception:
        city_points, city_names = {}, {}

    def _pt(code: str | None) -> tuple[float, float] | None:
        if not code:
            return None
        geo = _parse_geo_code(code)
        if geo is not None:
            return geo
        if code in stop_map:
            return float(stop_map[code]["lat"]), float(stop_map[code]["lon"])
        if code in city_points:
            return float(city_points[code][0]), float(city_points[code][1])
        return None

    map_legs = []
    path_codes: list[str] = []
    for l in trip.get("legs", []):
        u = l.get("from_stop_code")
        v = l.get("to_stop_code")
        p_u, p_v = _pt(u), _pt(v)
        coords = [p for p in (p_u, p_v) if p is not None]
        if len(coords) < 2:
            continue
        u_code = u or f"S{l['leg_order']}"
        v_code = v or f"E{l['leg_order']}"
        if not path_codes:
            path_codes.append(u_code)
        path_codes.append(v_code)
        map_legs.append(
            {
                "mode": l["mode"],
                "route_code": l.get("route_code"),
                "bus_ref": (l.get("route_code") or "").split("_")[0] if l["mode"] == "bus" else None,
                "from_stop_code": u_code,
                "to_stop_code": v_code,
                "from_stop_name": l["from_stop_name"],
                "to_stop_name": l["to_stop_name"],
                "stop_codes": [u_code, v_code],
                "stop_names": [l["from_stop_name"], l["to_stop_name"]],
                "coordinates": coords,
                "planned_minutes": float(l.get("planned_minutes") or 0.0),
            }
        )

    if not map_legs:
        p_o = _pt(trip.get("origin_stop_code"))
        p_d = _pt(trip.get("dest_stop_code"))
        if p_o and p_d:
            o_code = trip.get("origin_stop_code") or "A"
            d_code = trip.get("dest_stop_code") or "B"
            mode = "metro" if (trip.get("primary_route_code") == "M1") else "bus"
            map_legs.append(
                {
                    "mode": mode,
                    "route_code": trip.get("primary_route_code"),
                    "bus_ref": (trip.get("primary_route_code") or "").split("_")[0] if mode == "bus" else None,
                    "from_stop_code": o_code,
                    "to_stop_code": d_code,
                    "from_stop_name": trip["origin_name"],
                    "to_stop_name": trip["dest_name"],
                    "stop_codes": [o_code, d_code],
                    "stop_names": [trip["origin_name"], trip["dest_name"]],
                    "coordinates": [p_o, p_d],
                    "planned_minutes": float(trip.get("planned_minutes") or 0.0),
                }
            )
            path_codes = [o_code, d_code]
        else:
            return None

    return {"legs": map_legs, "path": path_codes}, stop_map


def _set_flash(level: str, message: str) -> None:
    seq = int(st.session_state.get("my_trips_flash_seq", 0)) + 1
    st.session_state["my_trips_flash_seq"] = seq
    st.session_state["my_trips_flash"] = (level, message, seq)


def _scroll_to_top(seq: int) -> None:
    """Cuộn mượt về đầu trang sau khi rerun để người dùng thấy ngay thông báo."""
    scroll_html = f"""
        <script>
        // scroll-seq-{seq}
        (function () {{
            function scrollTopNow() {{
                try {{
                    var p = window.parent;
                    var doc = p.document;
                    var selectors = [
                        '[data-testid="stAppViewContainer"]',
                        '[data-testid="stMain"]',
                        'section.main'
                    ];
                    selectors.forEach(function (sel) {{
                        var el = doc.querySelector(sel);
                        if (!el) return;
                        if (typeof el.scrollTo === "function") {{
                            el.scrollTo({{ top: 0, behavior: "smooth" }});
                        }} else {{
                            el.scrollTop = 0;
                        }}
                    }});
                    if (typeof p.scrollTo === "function") {{
                        p.scrollTo({{ top: 0, behavior: "smooth" }});
                    }}
                    if (doc.documentElement) {{
                        doc.documentElement.scrollTop = 0;
                    }}
                }} catch (e) {{}}
            }}
            setTimeout(scrollTopNow, 60);
        }})();
        </script>
        """
    if hasattr(st, "iframe"):
        st.iframe(scroll_html, height=1)
    else:
        components.html(scroll_html, height=0)


def _render_flash() -> None:
    flash = st.session_state.pop("my_trips_flash", None)
    if not flash:
        return
    level, message, seq = flash
    if level == "success":
        st.success(message)
    elif level == "warning":
        st.warning(message)
    else:
        st.info(message)
    _scroll_to_top(seq)


def render_my_trips_page(engine: Engine, current_user: dict[str, Any]) -> None:
    """Trang Chuyến của tôi — đặt Bắt đầu chuyến / Đã đến nơi ngay đầu màn hình."""
    user_id = int(current_user["id"])
    st.subheader("🚌 Chuyến của tôi")
    _render_flash()

    # 1. KHỐI HÀNH ĐỘNG NHANH Ở ĐẦU MÀN HÌNH (mobile-first · Vàng Chỉ Dẫn & Đồng hành hành trình)
    theme_mode = get_theme_mode()
    c_tok = get_tokens(theme_mode)["colors"]
    active_trip = get_active_trip(engine, user_id)
    all_planned_trips = list_trips(engine, user_id, status="planned", include_legs=False, limit=50)
    upcoming_trips, overdue_trips = split_planned_trips(all_planned_trips)

    if active_trip is not None:
        started_local = to_vn_tz(active_trip["started_at"])
        elapsed_min = (
            max(0.0, (now_vn() - started_local).total_seconds() / 60.0)
            if started_local
            else 0.0
        )
        st.markdown(
            wayfinding_strip_html(
                "🟢",
                f"CHUYẾN ĐANG ĐI (#{active_trip['id']}) · {active_trip['route_label']}",
                f"Bắt đầu lúc {_fmt_dt(active_trip['started_at'])} · Đã di chuyển ~{elapsed_min:.1f} phút · Chuẩn bị xuống đúng trạm!",
                theme_mode,
            ),
            unsafe_allow_html=True,
        )
        # Đồng hành hành trình (Active Journey Companion): chuỗi chặng trực quan + Đọc giọng nói / Gửi người thân
        if active_trip.get("legs"):
            step_chips = [
                transit_badge_html(
                    l["mode"],
                    l.get("route_code"),
                    text=(
                        f"Đi bộ → {l['to_stop_name']}"
                        if l["mode"] == "walk"
                        else f"{'Metro 1' if l['mode'] == 'metro' else 'Buýt ' + str(l.get('route_code') or '').split('_')[0]} → {l['to_stop_name']}"
                    ),
                    theme_mode=theme_mode,
                )
                for l in active_trip["legs"]
            ]
            st.markdown(
                '<div class="sg-stepper">'
                + ' <span style="font-weight:800;opacity:0.7">›</span> '.join(step_chips)
                + "</div>",
                unsafe_allow_html=True,
            )
        active_speech = (
            f"Bạn đang đi chuyến {active_trip['route_label']}, bắt đầu lúc {_fmt_dt(active_trip['started_at'])}, "
            f"đã đi khoảng {elapsed_min:.0f} phút. Điểm đến là {active_trip['dest_name']}."
        )
        active_share = (
            f"🟢 Mình đang trên chuyến {active_trip['route_label']} (Sài Gòn – Di Chuyển Xanh)\n"
            f"⏰ Bắt đầu: {_fmt_dt(active_trip['started_at'])} (đã đi ~{elapsed_min:.0f} phút)\n"
            f"📍 Điểm đi: {active_trip['origin_name']}\n"
            f"🎯 Điểm đến: {active_trip['dest_name']}"
        )
        render_voice_and_share_bar(active_speech, active_share, key_suffix=f"active_{active_trip['id']}", theme_mode=theme_mode)

        with st.container(border=True):
            c1, c2 = st.columns(2)
            with c1:
                has_planned_fare = active_trip["planned_fare_vnd"] is not None
                has_fare = st.checkbox(
                    "Ghi tiền thực trả",
                    value=has_planned_fare,
                    key=f"active_has_fare_{active_trip['id']}",
                )
                fare_input = st.number_input(
                    "Tiền thực trả (VNĐ, 0 = vé 0 đồng)",
                    min_value=0,
                    step=1000,
                    value=int(active_trip["planned_fare_vnd"] or 0),
                    disabled=not has_fare,
                    key=f"active_fare_{active_trip['id']}",
                )
            with c2:
                has_wait = st.checkbox(
                    "Ghi phút chờ xe",
                    value=False,
                    key=f"active_has_wait_{active_trip['id']}",
                )
                wait_input = st.number_input(
                    "Phút chờ xe (0 = lên xe ngay)",
                    min_value=0.0,
                    step=1.0,
                    value=0.0,
                    disabled=not has_wait,
                    key=f"active_wait_{active_trip['id']}",
                )
            note_input = st.text_input(
                "Ghi chú chuyến đi",
                value=active_trip.get("notes") or "",
                key=f"active_note_{active_trip['id']}",
            )
            done_clicked = st.button(
                "✅ Đã đến nơi",
                key=f"active_done_btn_{active_trip['id']}",
                type="primary",
                width="stretch",
            )
            if done_clicked:
                fare_val = int(fare_input) if has_fare else None
                wait_val = float(wait_input) if has_wait else None
                updated, changed = complete_trip(
                    engine,
                    user_id,
                    active_trip["id"],
                    actual_fare_vnd=fare_val,
                    wait_minutes=wait_val,
                    notes=note_input,
                )
                if changed:
                    _set_flash(
                        "success",
                        f"Đã hoàn tất chuyến #{updated['id']}! Thời lượng thực tế: {updated['actual_minutes']:.1f} phút.",
                    )
                else:
                    _set_flash("info", "Chuyến đã được chốt trước đó — mốc kết thúc được giữ nguyên.")
                st.rerun()

    elif upcoming_trips:
        next_trip = upcoming_trips[0]
        sched_str = _fmt_dt(next_trip.get("target_arrival_at") or next_trip.get("recommended_departure_at"))
        st.markdown(
            f"""
            <div class="sg-trip-banner" style="background:{c_tok['bgSurface']};border-left:5px solid {c_tok['brandPrimary']};color:{c_tok['textPrimary']};">
                <div style="font-size:13px;font-weight:700;color:{c_tok['brandPrimary']};">📌 CHUYẾN DỰ KIẾN SẮP TỚI (#{next_trip['id']}) · {sched_str}</div>
                <div style="font-size:1.2rem;font-weight:800;margin-top:4px;">{next_trip['route_label']}</div>
                <div style="font-size:14px;color:{c_tok['textSecondary']};margin-top:4px;">
                    Dự kiến: <b>{next_trip['planned_minutes'] or 0:.1f} phút</b> ·
                    Vé dự kiến: <b>{format_fare_display(next_trip['planned_fare_vnd'])}</b>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("▶️ Bắt đầu chuyến ngay", type="primary", width="stretch"):
            try:
                started, changed = start_trip(engine, user_id, next_trip["id"])
                if changed:
                    _set_flash("success", f"Đã ghi nhận bắt đầu chuyến #{started['id']} lúc {_fmt_dt(started['started_at'])}!")
                else:
                    _set_flash("info", "Chuyến này đã đang đi — mốc bắt đầu được giữ nguyên.")
            except ValueError as exc:
                _set_flash("warning", str(exc))
            st.rerun()
        if overdue_trips:
            st.caption(f"⏰ Bạn còn **{len(overdue_trips)}** chuyến dự kiến đã quá hạn — xem ở mục lọc `Đã quá hạn` bên dưới.")

    elif overdue_trips:
        late_trip = overdue_trips[0]
        sched_str = _fmt_dt(late_trip.get("target_arrival_at") or late_trip.get("recommended_departure_at"))
        st.markdown(
            f"""
            <div class="sg-trip-banner" style="background:{c_tok['semanticWarningBg']};border-left:5px solid {c_tok['semanticWarningText']};color:{c_tok['semanticWarningText']};">
                <div style="font-size:13px;font-weight:700;">⏰ CHUYẾN DỰ KIẾN ĐÃ QUÁ HẠN (#{late_trip['id']}) · {sched_str}</div>
                <div style="font-size:1.2rem;font-weight:800;margin-top:4px;">{late_trip['route_label']}</div>
                <div style="font-size:14px;margin-top:4px;">
                    Chuyến này đã qua giờ dự kiến (còn {len(overdue_trips)} chuyến quá hạn). Bạn vẫn có thể bắt đầu ngay hoặc xóa ở nhật ký.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("▶️ Bắt đầu chuyến ngay", type="primary", width="stretch"):
            try:
                started, changed = start_trip(engine, user_id, late_trip["id"])
                if changed:
                    _set_flash("success", f"Đã ghi nhận bắt đầu chuyến #{started['id']} lúc {_fmt_dt(started['started_at'])}!")
                else:
                    _set_flash("info", "Chuyến này đã đang đi — mốc bắt đầu được giữ nguyên.")
            except ValueError as exc:
                _set_flash("warning", str(exc))
            st.rerun()

    # 2. CÁC TAB: LỊCH SỬ & LỌC | THÊM THỦ CÔNG | HÀNH TRÌNH ĐÃ LƯU
    tab_history, tab_manual, tab_saved = st.tabs(
        ["📜 Nhật ký chuyến", "➕ Thêm chuyến thủ công", "⭐ Hành trình đã lưu"]
    )

    with tab_history:
        # Đồng bộ bộ lọc với toàn bộ mạng lưới tuyến (mẫu + thành phố + các tuyến trong nhật ký user)
        all_routes = lookup_network_routes(engine)
        df_user_routes = load_user_trips_df(engine, user_id)
        merged_route_codes = sorted(
            {r["route_code"] for r in all_routes}
            | set(list_user_route_codes(df_user_routes))
            | set(all_city_route_codes())
        )
        route_codes = ["all"] + merged_route_codes

        # Tóm tắt nhanh 4 nhóm trạng thái: Sắp tới | Quá hạn | Đang đi | Đã hoàn thành
        if not df_user_routes.empty:
            c_up = len(upcoming_trips)
            c_over = len(overdue_trips)
            c_run = int((df_user_routes["status"] == "in_progress").sum())
            c_done = int((df_user_routes["status"] == "completed").sum())
            s1, s2, s3, s4 = st.columns(4)
            s1.metric("📌 Sắp tới", c_up)
            s2.metric("⏰ Quá hạn", c_over)
            s3.metric("🟢 Đang đi", c_run)
            s4.metric("✅ Đã hoàn thành", c_done)

        f1, f2 = st.columns(2)
        with f1:
            status_filter = st.selectbox(
                "Trạng thái",
                ["all", "planned", "overdue", "in_progress", "completed"],
                format_func=lambda s: {
                    "all": "Tất cả trạng thái",
                    "planned": "📌 Sắp tới (còn hạn · theo giờ dự kiến)",
                    "overdue": "⏰ Đã quá hạn",
                    "in_progress": "🟢 Đang đi",
                    "completed": "✅ Đã hoàn thành",
                }[s],
            )
        with f2:
            route_filter = st.selectbox(
                "Lọc theo tuyến",
                route_codes,
                format_func=lambda r: "Tất cả tuyến" if r == "all" else r,
            )

        d1, d2 = st.columns(2)
        with d1:
            use_date_filter = st.checkbox("Lọc theo khoảng ngày", value=False)
            date_from = st.date_input("Từ ngày", value=now_vn().date() - timedelta(days=30), disabled=not use_date_filter)
        with d2:
            date_to = st.date_input("Đến ngày", value=now_vn().date(), disabled=not use_date_filter)
        keyword = st.text_input("Tìm kiếm hành trình / ghi chú", placeholder="Nhập tên trạm, tuyến hoặc ghi chú...")

        query_status = "planned" if status_filter == "overdue" else status_filter
        trip_list = list_trips(
            engine=engine,
            user_id=user_id,
            status=query_status,
            route_code=route_filter,
            date_from=date_from if use_date_filter else None,
            date_to=date_to if use_date_filter else None,
            keyword=keyword or None,
        )
        if status_filter == "planned":
            trip_list = [t for t in trip_list if not is_planned_trip_overdue(t)]
        elif status_filter == "overdue":
            trip_list = [t for t in trip_list if is_planned_trip_overdue(t)]

        st.caption(f"Tìm thấy **{len(trip_list)}** chuyến đi.")
        if not trip_list:
            st.info("Chưa có chuyến đi nào khớp bộ lọc.")

        for t in trip_list:
            overdue_flag = bool(t.get("is_overdue"))
            badge = "⏰" if overdue_flag else {"planned": "🕒", "in_progress": "🟢", "completed": "✅"}.get(t["status"], "•")
            status_text = "Quá hạn" if overdue_flag else t["status_label"]
            src_tag = " · [Minh họa]" if t.get("data_source") == "demo_sample" else ""
            time_tag = ""
            if t["status"] == "planned":
                sched = to_vn_tz(t.get("target_arrival_at") or t.get("recommended_departure_at"))
                if sched:
                    time_tag = f" · {sched:%d/%m %H:%M}"
            header = f"{badge} #{t['id']} · {t['route_label']} ({status_text}){time_tag}{src_tag}"
            with st.expander(header, expanded=(t["status"] == "in_progress")):
                c_info1, c_info2 = st.columns(2)
                with c_info1:
                    st.write(f"**Điểm đi:** {t['origin_name']}")
                    st.write(f"**Điểm đến:** {t['dest_name']}")
                    st.write(f"**Tuyến chính:** `{t['primary_route_code'] or '—'}`")
                    if t["status"] == "planned":
                        st.write(f"**Giờ dự kiến:** {_fmt_dt(t.get('target_arrival_at') or t.get('recommended_departure_at'))}")
                    else:
                        st.write(f"**Bắt đầu:** {_fmt_dt(t['started_at'])}")
                        st.write(f"**Kết thúc:** {_fmt_dt(t['ended_at'])}")
                with c_info2:
                    p_min = f"{t['planned_minutes']:.1f} phút" if t["planned_minutes"] is not None else "—"
                    a_min = f"{t['actual_minutes']:.1f} phút" if t["actual_minutes"] is not None else "—"
                    w_min = f"{t['wait_minutes']:.1f} phút" if t["wait_minutes"] is not None else "—"
                    st.write(f"**Thời lượng dự kiến:** {p_min}")
                    st.write(f"**Thời lượng thực tế:** {a_min}")
                    st.write(f"**Phút chờ xe:** {w_min}")
                    st.write(f"**Vé dự kiến:** {format_fare_display(t['planned_fare_vnd'])}")
                    st.write(f"**Tiền thực trả:** **{format_fare_display(t['actual_fare_vnd'])}**")

                if t.get("legs"):
                    st.caption(
                        "Các chặng: "
                        + " → ".join(
                            f"{l['mode'].upper()}" + (f"({l['route_code']})" if l.get("route_code") else "")
                            for l in t["legs"]
                        )
                    )

                # Xem bản đồ hành trình đã lưu (tải theo yêu cầu để nhẹ trang)
                if st.checkbox("🗺️ Hiển thị bản đồ hành trình", value=False, key=f"show_map_{t['id']}"):
                    map_payload = _build_trip_map_option(engine, t)
                    if map_payload is not None:
                        m_opt, m_stops = map_payload
                        st_folium(
                            build_route_map(m_opt, m_stops, theme_mode=theme_mode),
                            width=None,
                            height=300,
                            returned_objects=[],
                            key=f"saved_trip_map_{t['id']}_{theme_mode}",
                        )
                    else:
                        st.caption("Chuyến nhập thủ công chưa có tọa độ trạm để vẽ bản đồ.")

                # Nút hành động nhanh: Bắt đầu / Hoàn tất + Đi lại chuyến này
                act1, act2 = st.columns(2)
                if t["status"] == "planned":
                    with act1:
                        if st.button("▶️ Bắt đầu chuyến", key=f"start_{t['id']}", width="stretch"):
                            try:
                                started, changed = start_trip(engine, user_id, t["id"])
                                if changed:
                                    _set_flash("success", f"Đã bắt đầu chuyến #{started['id']}!")
                                else:
                                    _set_flash("info", "Chuyến này đã đang đi — mốc bắt đầu được giữ nguyên.")
                            except ValueError as exc:
                                _set_flash("warning", str(exc))
                            st.rerun()
                elif t["status"] == "in_progress":
                    with act1:
                        if st.button("✅ Đã đến nơi", key=f"done_{t['id']}", type="primary", width="stretch"):
                            updated, changed = complete_trip(engine, user_id, t["id"])
                            if changed:
                                _set_flash(
                                    "success",
                                    f"Đã hoàn tất chuyến #{updated['id']} ({updated['actual_minutes']:.1f} phút).",
                                )
                            else:
                                _set_flash("info", "Chuyến đã được chốt trước đó — mốc kết thúc được giữ nguyên.")
                            st.rerun()
                with act2:
                    if st.button("🔁 Đi lại chuyến này", key=f"replay_{t['id']}", width="stretch"):
                        cloned = clone_trip_as_planned(engine, user_id, t["id"])
                        _set_flash(
                            "success",
                            f"Đã tạo chuyến dự kiến #{cloned['id']} ({cloned['route_label']}) — bấm Bắt đầu ngay ở đầu trang!",
                        )
                        st.rerun()

                # Form chỉnh sửa (khóa nhập tiền thực trả / phút chờ thực tế khi chuyến chưa thực hiện)
                is_planned = t["status"] == "planned"
                with st.form(f"edit_trip_{t['id']}"):
                    if is_planned:
                        st.caption("ℹ️ Chuyến dự kiến chưa thực hiện — chỉ ghi tiền thực trả và thời lượng sau khi bắt đầu/hoàn tất.")
                    e1, e2 = st.columns(2)
                    with e1:
                        fare_mode = st.radio(
                            "Trạng thái tiền vé thực trả",
                            options=["recorded", "unset"],
                            index=0 if (not is_planned and t["actual_fare_vnd"] is not None) else 1,
                            format_func=lambda x: "Đã ghi tiền (gồm 0 đ)" if x == "recorded" else "Chưa ghi tiền",
                            horizontal=True,
                            disabled=is_planned,
                            key=f"fmode_{t['id']}",
                        )
                        new_fare = st.number_input(
                            "Tiền thực trả (VNĐ)",
                            min_value=0,
                            step=1000,
                            value=int(t["actual_fare_vnd"] or 0),
                            disabled=is_planned,
                            key=f"fare_{t['id']}",
                        )
                    with e2:
                        wait_mode = st.radio(
                            "Trạng thái phút chờ xe",
                            options=["recorded", "unset"],
                            index=0 if (not is_planned and t["wait_minutes"] is not None) else 1,
                            format_func=lambda x: "Đã ghi (gồm 0p)" if x == "recorded" else "Chưa ghi",
                            horizontal=True,
                            disabled=is_planned,
                            key=f"wmode_{t['id']}",
                        )
                        new_wait = st.number_input(
                            "Phút chờ xe",
                            min_value=0.0,
                            step=1.0,
                            value=float(t["wait_minutes"] or 0.0),
                            disabled=is_planned,
                            key=f"wait_{t['id']}",
                        )
                        new_actual = st.number_input(
                            "Thời lượng thực tế (phút)",
                            min_value=0.0,
                            step=1.0,
                            value=float(t["actual_minutes"] or 0.0),
                            disabled=(t["status"] != "completed"),
                            key=f"amin_{t['id']}",
                        )
                    new_note = st.text_input("Ghi chú", value=t.get("notes") or "", key=f"note_{t['id']}")
                    confirm_del = st.checkbox(
                        "Xác nhận xóa chuyến đi này",
                        value=False,
                        key=f"confirm_del_{t['id']}",
                    )
                    s_col, d_col = st.columns(2)
                    with s_col:
                        save_btn = st.form_submit_button("💾 Cập nhật", width="stretch")
                    with d_col:
                        del_btn = st.form_submit_button("🗑️ Xóa chuyến", width="stretch")

                    if save_btn:
                        try:
                            if is_planned:
                                update_trip(engine, user_id, t["id"], notes=new_note)
                            else:
                                update_trip(
                                    engine,
                                    user_id,
                                    t["id"],
                                    actual_fare_vnd=int(new_fare) if fare_mode == "recorded" else None,
                                    wait_minutes=float(new_wait) if wait_mode == "recorded" else None,
                                    actual_minutes=float(new_actual) if t["status"] == "completed" else t["actual_minutes"],
                                    notes=new_note,
                                )
                            _set_flash("success", f"Đã cập nhật chuyến #{t['id']}.")
                        except ValueError as exc:
                            _set_flash("warning", str(exc))
                        st.rerun()
                    if del_btn:
                        if not confirm_del:
                            st.warning("Hãy tick 'Xác nhận xóa chuyến đi này' trước khi bấm Xóa.")
                        else:
                            delete_trip(engine, user_id, t["id"])
                            _set_flash("warning", f"Đã xóa chuyến #{t['id']} cùng các chặng liên quan.")
                            st.rerun()

    with tab_manual:
        st.markdown("#### Ghi nhận chuyến đi thủ công")
        stops_list = list_routable_stops(engine)
        stop_opts = {"(Nhập tên tự do)": None}
        for s in stops_list:
            stop_opts[f"{s['stop_name']} ({s['stop_code']})"] = s

        manual_form_gen = int(st.session_state.get("manual_form_gen", 0))
        manual_status = st.radio(
            "Trạng thái chuyến",
            options=["completed", "planned"],
            format_func=lambda s: (
                "✅ Đã đến (nhập bù nhật ký đã đi)"
                if s == "completed"
                else "🕒 Dự kiến (tạo trước để bấm Bắt đầu sau)"
            ),
            horizontal=True,
            key="manual_status_radio",
        )
        with st.form("manual_trip_form", clear_on_submit=True):
            label = st.text_input("Tên hành trình", value="Nhà → Trường")
            c1, c2 = st.columns(2)
            with c1:
                pick_origin = searchable_select(
                    "Chọn điểm đi (tuỳ chọn)",
                    list(stop_opts.keys()),
                    key=f"manual_origin_{manual_form_gen}",
                )
                origin_free = st.text_input("Hoặc nhập điểm đi tự do", placeholder="vd: KTX Khu A")
            with c2:
                pick_dest = searchable_select(
                    "Chọn điểm đến (tuỳ chọn)",
                    list(stop_opts.keys()),
                    key=f"manual_dest_{manual_form_gen}",
                )
                dest_free = st.text_input("Hoặc nhập điểm đến tự do", placeholder="vd: Đại học Sư phạm")

            c3, c4 = st.columns(2)
            with c3:
                trip_date = st.date_input(
                    "Ngày thực hiện" if manual_status == "completed" else "Ngày dự kiến",
                    value=now_vn().date(),
                )
                start_t = st.time_input(
                    "Giờ bắt đầu" if manual_status == "completed" else "Giờ dự kiến đến / đi",
                    value=time(6, 55),
                )
            with c4:
                if manual_status == "completed":
                    actual_min = st.number_input("Thời lượng thực tế (phút)", min_value=1.0, value=34.0, step=1.0)
                    manual_wait_mode = st.radio(
                        "Trạng thái phút chờ",
                        ["recorded", "unset"],
                        format_func=lambda x: "Ghi phút chờ (0 = lên ngay)" if x == "recorded" else "Chưa ghi chờ",
                        horizontal=True,
                    )
                    wait_min = st.number_input("Số phút chờ xe", min_value=0.0, value=5.0, step=1.0)
                else:
                    actual_min = 0.0
                    manual_wait_mode = "unset"
                    wait_min = 0.0
                    st.info("Chuyến dự kiến sẽ hiện nút **Bắt đầu chuyến ngay** ở đầu trang.")

            c5, c6 = st.columns(2)
            with c5:
                primary_route = st.text_input("Mã tuyến chính (vd: 153_DI, M1, 154)", value="153_DI")
                planned_min = st.number_input("Thời lượng dự kiến (phút, 0 nếu không rõ)", min_value=0.0, value=33.5, step=0.5)
            with c6:
                fare_title = "Tiền vé thực trả" if manual_status == "completed" else "Tiền vé dự kiến"
                manual_fare_mode = st.radio(
                    fare_title,
                    ["recorded", "unset"],
                    format_func=lambda x: "Nhập số tiền (0 đ = miễn phí)" if x == "recorded" else "Chưa ghi tiền (để trống)",
                    horizontal=True,
                )
                manual_fare = st.number_input("Số tiền (VNĐ)", min_value=0, value=11000, step=1000)

            notes = st.text_area("Ghi chú", placeholder="vd: Trời mưa nhẹ, chờ xe 153 hơi lâu...")
            submitted = st.form_submit_button("💾 Lưu chuyến thủ công", type="primary", width="stretch")

            if submitted:
                o_obj = stop_opts[pick_origin]
                d_obj = stop_opts[pick_dest]
                o_code = o_obj["stop_code"] if o_obj else None
                d_code = d_obj["stop_code"] if d_obj else None
                o_name = (o_obj["stop_name"] if o_obj else origin_free.strip()) or "Điểm đi"
                d_name = (d_obj["stop_name"] if d_obj else dest_free.strip()) or "Điểm đến"

                s_dt = datetime.combine(trip_date, start_t, tzinfo=DEFAULT_TZ)
                day_type = "weekend" if s_dt.weekday() >= 5 else "weekday"
                fare_entered = int(manual_fare) if manual_fare_mode == "recorded" else None
                common_kwargs: dict[str, Any] = {
                    "engine": engine,
                    "user_id": user_id,
                    "route_label": label,
                    "origin_name": o_name,
                    "dest_name": d_name,
                    "primary_route_code": primary_route.strip().upper() or None,
                    "origin_stop_code": o_code,
                    "dest_stop_code": d_code,
                    "status": manual_status,
                    "day_type": day_type,
                    "planned_minutes": float(planned_min) if planned_min > 0 else None,
                    "notes": notes.strip() or None,
                    "data_source": "real",
                }
                if manual_status == "planned":
                    created = create_manual_trip(
                        **common_kwargs,
                        target_arrival_at=s_dt,
                        planned_fare_vnd=fare_entered,
                    )
                    _set_flash(
                        "success",
                        f"Đã tạo chuyến dự kiến #{created['id']} ({created['route_label']})! "
                        "Bạn có thể bấm 'Bắt đầu chuyến ngay' ở đầu trang khi xuất phát.",
                    )
                else:
                    created = create_manual_trip(
                        **common_kwargs,
                        started_at=s_dt,
                        ended_at=s_dt + timedelta(minutes=float(actual_min)),
                        actual_minutes=float(actual_min),
                        wait_minutes=float(wait_min) if manual_wait_mode == "recorded" else None,
                        actual_fare_vnd=fare_entered,
                    )
                    _set_flash(
                        "success",
                        f"Đã lưu chuyến thủ công #{created['id']} ({format_fare_display(created['actual_fare_vnd'])})!",
                    )
                st.session_state["manual_form_gen"] = manual_form_gen + 1
                st.rerun()

    with tab_saved:
        st.markdown("#### Hành trình quen thuộc đã lưu")
        saved_list = list_saved_routes(engine, user_id)
        if not saved_list:
            st.info("Chưa có hành trình quen thuộc nào. Bạn có thể lưu ngay từ trang Lập hành trình.")
        for sr in saved_list:
            c_left, c_right = st.columns([4, 1])
            with c_left:
                st.markdown(
                    f"**⭐ {sr['label']}**  \n"
                    f"{sr['origin_name']} → {sr['dest_name']}  \n"
                    f"Giờ mặc định: `{sr['default_arrival_time'] or '—'}` · Thanh toán: `{sr['payment_method']}`"
                )
            with c_right:
                if st.button("🗑️", key=f"del_sr_{sr['id']}", help="Xóa hành trình quen thuộc"):
                    delete_saved_route(engine, user_id, sr["id"])
                    _set_flash("warning", f"Đã xóa hành trình quen thuộc '{sr['label']}'.")
                    st.rerun()
            st.divider()
