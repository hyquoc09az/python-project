"""M08: Trang Chuyến của tôi — hành trình đã lưu, chuyến đang đi và CRUD nhật ký trên điện thoại."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from html import escape
from typing import Any

import streamlit as st
import streamlit.components.v1 as components
from sqlalchemy import Engine
from streamlit_folium import st_folium

from src.db import DEFAULT_TZ, now_vn, to_vn_tz
from src.services.city_planner import all_city_route_codes, network as city_network
from src.services.dashboard_stats import list_user_route_codes, load_user_trips_df
from src.services.route_planner import list_routable_stops, lookup_network_routes
from src.services.walking import distance, navigation_url
from src.ui.map_view import build_route_map
from src.ui.searchable_select import searchable_select
from src.ui.theme import (
    get_theme_mode,
    get_tokens,
    push_action_popup,
    render_voice_and_share_bar,
    show_action_popup_now,
    transit_badge_html,
    transit_style,
    wayfinding_strip_html,
)
from src.services.trip_manager import (
    STATUS_LABELS,
    cancel_active_trip,
    clone_trip_as_planned,
    complete_trip,
    create_manual_trip,
    delete_saved_route,
    delete_trip,
    format_fare_display,
    get_active_trip,
    get_trip,
    is_planned_trip_overdue,
    list_saved_routes,
    list_trips,
    parse_saved_route_addr_meta,
    split_planned_trips,
    start_trip,
    update_trip,
)


def _short_place_part(text: str, max_len: int = 28) -> str:
    """Rút gọn tên địa chỉ dài trên tiêu đề danh sách để đọc nhanh 1 dòng."""
    clean = str(text or "").split(" · ")[0].split(",")[0].strip()
    if len(clean) <= max_len:
        return clean
    return clean[: max_len - 1].rstrip() + "…"


def _format_trip_summary_header(t: dict[str, Any]) -> str:
    """Tạo tiêu đề 1 dòng gọn, giàu thông tin (tuyến, thời lượng, giá vé, thời điểm) cho mỗi chuyến."""
    overdue_flag = bool(t.get("is_overdue"))
    badge = "⏰" if overdue_flag else {"planned": "🕒", "in_progress": "🟢", "completed": "✅"}.get(t["status"], "•")
    status_text = "Quá hạn" if overdue_flag else t["status_label"]

    label_raw = str(t.get("route_label") or "").strip()
    if "→" in label_raw:
        left, right = [p.strip() for p in label_raw.split("→", 1)]
        short_route = f"{_short_place_part(left)} → {_short_place_part(right)}"
    else:
        short_route = _short_place_part(label_raw, max_len=48)

    chips: list[str] = []
    if t.get("primary_route_code"):
        chips.append(f"Tuyến {str(t['primary_route_code']).split('_')[0]}")
    mins = t.get("actual_minutes") if t["status"] == "completed" else t.get("planned_minutes")
    if mins is not None:
        prefix = "" if t["status"] == "completed" else "~"
        chips.append(f"{prefix}{round(float(mins))} phút")
    fare = t.get("actual_fare_vnd") if t["status"] == "completed" else t.get("planned_fare_vnd")
    if fare is not None:
        chips.append("0 đ" if int(fare) == 0 else f"{int(fare):,} đ".replace(",", "."))

    ref_dt = (
        to_vn_tz(t.get("target_arrival_at") or t.get("recommended_departure_at"))
        if t["status"] == "planned"
        else to_vn_tz(t.get("started_at") or t.get("ended_at") or t.get("created_at"))
    )
    if ref_dt:
        chips.append(f"{ref_dt:%d/%m %H:%M}")

    src_tag = " · [Mẫu]" if t.get("data_source") == "demo_sample" else ""
    chip_str = (" · " + " · ".join(chips)) if chips else ""
    return f"{badge} #{t['id']} · {short_route} · {status_text}{chip_str}{src_tag}"


def _leg_label_vi(leg: dict[str, Any]) -> str:
    mode = leg.get("mode")
    if mode == "walk":
        return "🚶 Đi bộ"
    if mode == "metro":
        return "🚇 Metro số 1"
    code = str(leg.get("route_code") or "").split("_")[0].strip()
    return f"🚌 Xe buýt {code}" if code else "🚌 Xe buýt"


def _use_saved_route_in_planner(saved_route: dict[str, Any]) -> None:
    st.session_state["nav_page"] = "planner"
    addr_meta = parse_saved_route_addr_meta(saved_route.get("notes"))
    if addr_meta is not None:
        o_lbl = str(addr_meta["start"])
        d_lbl = str(addr_meta["end"])
        st.session_state["planner_source_override"] = "Địa chỉ"
        st.session_state["addr_start"] = o_lbl
        st.session_state["addr_end"] = d_lbl
        st.session_state["addr_start_place"] = (
            {"label": o_lbl, "lat": float(addr_meta["start_lat"]), "lon": float(addr_meta["start_lon"])}
            if addr_meta.get("start_lat") is not None and addr_meta.get("start_lon") is not None
            else None
        )
        st.session_state["addr_end_place"] = (
            {"label": d_lbl, "lat": float(addr_meta["end_lat"]), "lon": float(addr_meta["end_lon"])}
            if addr_meta.get("end_lat") is not None and addr_meta.get("end_lon") is not None
            else None
        )
        st.session_state["address_query"] = (o_lbl, d_lbl, bool(st.session_state.get("addr_online", True)))
        st.session_state.pop("address_result", None)
        st.session_state["addr_sync_seq"] = int(st.session_state.get("addr_sync_seq", 0)) + 1
    else:
        st.session_state["planner_source_override"] = "Ga và trạm quen thuộc"
        st.session_state["planner_quick_saved_id"] = int(saved_route["id"])


def _render_trip_detailed_guide(
    engine: Engine,
    user_id: int,
    trip: dict[str, Any],
    theme_mode: str,
    key_prefix: str,
) -> None:
    """Cho phép xem lại ngay hướng dẫn chi tiết từng chặng và bản đồ ngay tại Chuyến của tôi."""
    with st.expander("🧭 Mở hướng dẫn chi tiết từng chặng & bản đồ", expanded=False):
        full_trip = trip if trip.get("legs") else (get_trip(engine, user_id, int(trip["id"])) or trip)
        legs = full_trip.get("legs") or []
        map_payload = _build_trip_map_option(engine, full_trip)
        map_legs = map_payload[0].get("legs", []) if map_payload else []

        if not legs:
            st.info(
                f"Chuyến #{full_trip['id']}: **{full_trip['origin_name']}** → **{full_trip['dest_name']}** "
                "(chuyến nhập thủ công chưa có chi tiết từng chặng)."
            )
        else:
            st.caption("Hướng dẫn từng bước để bạn đối chiếu ngay trên đường mà không cần quay lại trang Tìm đường.")
            for idx, leg in enumerate(legs, start=1):
                mode = leg["mode"]
                code = leg.get("route_code")
                ts = transit_style(mode, code, theme_mode)
                color = ts["fill"]
                p_min = round(float(leg.get("planned_minutes") or 0))
                leg_coords = None
                for ml in map_legs:
                    if (
                        ml.get("mode") == mode
                        and ml.get("from_stop_name") == leg.get("from_stop_name")
                        and ml.get("to_stop_name") == leg.get("to_stop_name")
                        and len(ml.get("coordinates") or []) >= 2
                    ):
                        leg_coords = ml["coordinates"]
                        break

                if mode == "walk":
                    dist_txt = ""
                    if leg_coords:
                        dist_txt = f" · ~{round(distance(leg_coords[0], leg_coords[-1]))} m"
                    badge_html = transit_badge_html("walk", None, text=f"Chặng {idx}: Đi bộ", theme_mode=theme_mode)
                    title = f"{p_min} phút{dist_txt}" if p_min > 0 else f"Đi bộ{dist_txt}"
                elif mode == "metro":
                    badge_html = transit_badge_html("metro", "M1", text=f"Chặng {idx}: Metro 1", theme_mode=theme_mode)
                    title = f"{p_min} phút" if p_min > 0 else "Metro số 1"
                else:
                    ref = str(code or "").split("_")[0]
                    badge_html = transit_badge_html("bus", code, text=f"Chặng {idx}: {ts['label']} {ref}", theme_mode=theme_mode)
                    title = f"{p_min} phút" if p_min > 0 else f"{ts['label']} {ref}"

                extra_bits: list[str] = []
                if leg.get("wait_minutes") is not None:
                    extra_bits.append(f"Chờ dự kiến ~{round(float(leg['wait_minutes']))} phút")
                if leg.get("planned_fare_vnd") is not None:
                    extra_bits.append(f"Vé ~{int(leg['planned_fare_vnd']):,} đ".replace(",", "."))
                extra_html = (
                    f"<div style='font-size:13px;opacity:0.85;margin-top:4px'>{' · '.join(extra_bits)}</div>"
                    if extra_bits
                    else ""
                )
                transfer_html = (
                    "<div style='font-size:13px;font-weight:600;margin-top:4px'>🔄 Sau khi tới điểm này, chuyển sang chặng kế tiếp.</div>"
                    if idx < len(legs)
                    else ""
                )

                st.markdown(
                    f"""
                    <div class="sg-leg-card" style="border-left:5px solid {color}">
                        <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px">
                            <div>{badge_html}</div>
                            <div style="font-weight:700;font-variant-numeric:tabular-nums">{escape(title)}</div>
                        </div>
                        <div style="margin-top:8px"><b>Từ:</b> {escape(leg["from_stop_name"])}</div>
                        <div style="margin-top:3px"><b>Đến:</b> {escape(leg["to_stop_name"])}</div>
                        {extra_html}
                        {transfer_html}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                if mode == "walk" and leg_coords and distance(leg_coords[0], leg_coords[-1]) >= 5:
                    st.link_button(
                        f"Mở chỉ đường đi bộ Chặng {idx} trên Google Maps ↗",
                        navigation_url(leg_coords[0], leg_coords[-1]),
                        key=f"{key_prefix}_gmap_{full_trip['id']}_{idx}",
                    )

        if map_payload is not None:
            if st.checkbox("🗺️ Hiện bản đồ lộ trình", value=False, key=f"{key_prefix}_detail_map_{full_trip['id']}"):
                m_opt, m_stops = map_payload
                st_folium(
                    build_route_map(m_opt, m_stops, theme_mode=theme_mode),
                    width=None,
                    height=340,
                    returned_objects=[],
                    key=f"{key_prefix}_detail_map_view_{full_trip['id']}_{theme_mode}",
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
    st.session_state["my_trips_scroll_seq"] = seq
    push_action_popup(level, message)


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


def _rerun_app() -> None:
    try:
        st.rerun(scope="app")
    except TypeError:
        st.rerun()


def _reset_planner_after_trip_change() -> None:
    """Làm mới trạng thái trang Tìm đường (xóa nút 'Mở Chuyến của tôi để bấm Bắt đầu' & kết quả cũ) sau khi hoàn tất/hủy chuyến."""
    for k in (
        "planner_last_saved_id",
        "addr_save_planned_trip_saved_id",
        "addr_save_walk_close_saved_id",
        "addr_save_walk_night_saved_id",
        "address_query",
        "address_result",
        "address_result_key",
        "near_key",
        "near_stops",
        "last_recorded_resolved_pair",
        "addr_start",
        "addr_end",
        "addr_start_place",
        "addr_end_place",
    ):
        st.session_state.pop(k, None)
    st.session_state["addr_sync_seq"] = int(st.session_state.get("addr_sync_seq", 0)) + 1
    st.session_state["fp_sync_seq"] = int(st.session_state.get("fp_sync_seq", 0)) + 1


def _render_flash() -> None:
    seq = st.session_state.pop("my_trips_scroll_seq", None)
    if seq is not None:
        _scroll_to_top(int(seq))


if hasattr(st, "dialog"):
    @st.dialog("⚠️ Xác nhận kết thúc chuyến sớm")
    def _confirm_short_done_dialog(
        engine: Engine,
        user_id: int,
        trip_id: int,
        fare_val: int | None,
        wait_val: float | None,
        note_input: str,
    ) -> None:
        st.warning(
            "⚠️ Chuyến đi mới bắt đầu chưa tới 2 phút (có thể bạn lỡ tay bấm nhầm). "
            "Bạn muốn hủy chuyến đang đi hay vẫn lưu kết quả?"
        )
        cf1, cf2 = st.columns(2)
        with cf1:
            if st.button(
                "✅ Đúng, vẫn xác nhận đã đến nơi",
                key=f"active_force_done_{trip_id}",
                type="primary",
                width="stretch",
            ):
                updated, changed = complete_trip(
                    engine,
                    user_id,
                    trip_id,
                    actual_fare_vnd=fare_val,
                    wait_minutes=wait_val,
                    notes=note_input,
                )
                _reset_planner_after_trip_change()
                if changed:
                    _set_flash(
                        "success",
                        f"Đã hoàn tất chuyến #{updated['id']}! Thời lượng thực tế: {round(updated['actual_minutes'])} phút.",
                    )
                else:
                    _set_flash("info", "Chuyến đã được chốt trước đó — mốc kết thúc được giữ nguyên.")
                _rerun_app()
        with cf2:
            if st.button(
                "❌ Hủy chuyến đang đi",
                key=f"active_confirm_cancel_{trip_id}",
                width="stretch",
            ):
                cancel_active_trip(engine, user_id, trip_id)
                _reset_planner_after_trip_change()
                _set_flash("info", f"Đã hủy chuyến đang đi #{trip_id} và đưa lại về mục Dự kiến.")
                _rerun_app()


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
                f"Bắt đầu lúc {_fmt_dt(active_trip['started_at'])} · Đã di chuyển ~{round(elapsed_min)} phút · Chuẩn bị xuống đúng trạm!",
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
        leg_speech_parts = []
        for idx, l in enumerate(active_trip.get("legs") or [], start=1):
            if l["mode"] == "walk":
                leg_speech_parts.append(f"Chặng {idx}: đi bộ từ {l['from_stop_name']} đến {l['to_stop_name']}.")
            elif l["mode"] == "metro":
                leg_speech_parts.append(f"Chặng {idx}: đi Metro số 1 từ {l['from_stop_name']} đến {l['to_stop_name']}.")
            else:
                ref = str(l.get("route_code") or "").split("_")[0]
                leg_speech_parts.append(f"Chặng {idx}: đi xe buýt tuyến {ref} từ {l['from_stop_name']} đến {l['to_stop_name']}.")
        active_speech = (
            f"Bạn đang đi chuyến {active_trip['route_label']}, bắt đầu lúc {_fmt_dt(active_trip['started_at'])}, "
            f"đã đi khoảng {round(elapsed_min)} phút. "
            + (" ".join(leg_speech_parts) if leg_speech_parts else f"Điểm đến là {active_trip['dest_name']}.")
        )
        active_share = (
            f"🟢 Mình đang trên chuyến {active_trip['route_label']} (Sài Gòn – Di Chuyển Xanh)\n"
            f"⏰ Bắt đầu: {_fmt_dt(active_trip['started_at'])} (đã đi ~{round(elapsed_min)} phút)\n"
            f"📍 Điểm đi: {active_trip['origin_name']}\n"
            f"🎯 Điểm đến: {active_trip['dest_name']}"
        )
        render_voice_and_share_bar(active_speech, active_share, key_suffix=f"active_{active_trip['id']}", theme_mode=theme_mode)
        _render_trip_detailed_guide(engine, user_id, active_trip, theme_mode, key_prefix="active")

        with st.container(border=True):
            with st.expander("📝 Ghi thêm tiền vé, phút chờ hoặc ghi chú (không bắt buộc)", expanded=False):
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
                        min_value=0,
                        step=1,
                        value=0,
                        disabled=not has_wait,
                        key=f"active_wait_{active_trip['id']}",
                    )
                note_input = st.text_input(
                    "Ghi chú chuyến đi",
                    value=active_trip.get("notes") or "",
                    key=f"active_note_{active_trip['id']}",
                )

            act_done_col, act_cancel_col = st.columns([1.4, 1.0])
            with act_done_col:
                done_clicked = st.button(
                    "✅ Đã đến nơi",
                    key=f"active_done_btn_{active_trip['id']}",
                    type="primary",
                    width="stretch",
                )
            with act_cancel_col:
                cancel_clicked = st.button(
                    "❌ Hủy chuyến đang đi",
                    key=f"active_cancel_btn_{active_trip['id']}",
                    type="secondary",
                    width="stretch",
                )

            confirm_key = f"confirm_short_done_{active_trip['id']}"
            if cancel_clicked:
                cancel_active_trip(engine, user_id, active_trip["id"])
                st.session_state.pop(confirm_key, None)
                _reset_planner_after_trip_change()
                _set_flash("info", f"Đã hủy chuyến đang đi #{active_trip['id']} và đưa lại về mục Dự kiến.")
                st.rerun()

            if done_clicked:
                fare_val = int(fare_input) if has_fare else None
                wait_val = float(wait_input) if has_wait else None
                if elapsed_min < 2.0 and hasattr(st, "dialog"):
                    _confirm_short_done_dialog(
                        engine,
                        user_id,
                        active_trip["id"],
                        fare_val,
                        wait_val,
                        note_input,
                    )
                elif elapsed_min < 2.0:
                    st.session_state[confirm_key] = True
                else:
                    updated, changed = complete_trip(
                        engine,
                        user_id,
                        active_trip["id"],
                        actual_fare_vnd=fare_val,
                        wait_minutes=wait_val,
                        notes=note_input,
                    )
                    st.session_state.pop(confirm_key, None)
                    _reset_planner_after_trip_change()
                    if changed:
                        _set_flash(
                            "success",
                            f"Đã hoàn tất chuyến #{updated['id']}! Thời lượng thực tế: {round(updated['actual_minutes'])} phút.",
                        )
                    else:
                        _set_flash("info", "Chuyến đã được chốt trước đó — mốc kết thúc được giữ nguyên.")
                    st.rerun()

            if st.session_state.get(confirm_key):
                st.warning(
                    "⚠️ Chuyến đi mới bắt đầu chưa tới 2 phút (có thể bạn lỡ tay bấm nhầm). "
                    "Bạn muốn hủy chuyến đang đi hay vẫn lưu kết quả?"
                )
                cf1, cf2 = st.columns(2)
                with cf1:
                    if st.button(
                        "✅ Đúng, vẫn xác nhận đã đến nơi",
                        key=f"active_force_done_{active_trip['id']}",
                        type="primary",
                        width="stretch",
                    ):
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
                        st.session_state.pop(confirm_key, None)
                        _reset_planner_after_trip_change()
                        if changed:
                            _set_flash(
                                "success",
                                f"Đã hoàn tất chuyến #{updated['id']}! Thời lượng thực tế: {round(updated['actual_minutes'])} phút.",
                            )
                        else:
                            _set_flash("info", "Chuyến đã được chốt trước đó — mốc kết thúc được giữ nguyên.")
                        st.rerun()
                with cf2:
                    if st.button(
                        "❌ Hủy chuyến đang đi",
                        key=f"active_confirm_cancel_{active_trip['id']}",
                        width="stretch",
                    ):
                        cancel_active_trip(engine, user_id, active_trip["id"])
                        st.session_state.pop(confirm_key, None)
                        _reset_planner_after_trip_change()
                        _set_flash("info", f"Đã hủy chuyến đang đi #{active_trip['id']} và đưa lại về mục Dự kiến.")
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
                    Dự kiến: <b>{round(next_trip['planned_minutes'] or 0)} phút</b> ·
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
        _render_trip_detailed_guide(engine, user_id, next_trip, theme_mode, key_prefix="upcoming")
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

        has_real_trips = not df_user_routes.empty and (df_user_routes["data_source"] == "real").any()
        has_demo_trips = not df_user_routes.empty and (df_user_routes["data_source"] == "demo_sample").any()

        # Thanh lọc nhanh gọn 1 hàng: Tìm kiếm + Trạng thái + Hiện mẫu (nếu có)
        if has_demo_trips:
            q_col, st_col, demo_col = st.columns([2.2, 1.5, 1.3], vertical_alignment="bottom")
        else:
            q_col, st_col = st.columns([2.4, 1.6], vertical_alignment="bottom")
            demo_col = None

        with q_col:
            keyword = st.text_input(
                "Tìm chuyến đi",
                placeholder="🔍 Nhập tên nơi đi/đến, tuyến hoặc ghi chú...",
            )
        with st_col:
            status_filter = st.selectbox(
                "Trạng thái",
                ["all", "planned", "overdue", "in_progress", "completed"],
                format_func=lambda s: {
                    "all": "Tất cả trạng thái",
                    "planned": "📌 Sắp tới (còn hạn)",
                    "overdue": "⏰ Đã quá hạn",
                    "in_progress": "🟢 Đang đi",
                    "completed": "✅ Đã hoàn thành",
                }[s],
            )
        if demo_col is not None:
            with demo_col:
                include_demo = st.checkbox(
                    "Hiện chuyến mẫu",
                    value=not has_real_trips,
                    key="history_include_demo",
                    help="Bật nếu muốn xem thêm các chuyến dữ liệu mẫu minh họa",
                )
        else:
            include_demo = True

        with st.expander("🎛️ Lọc nâng cao (theo tuyến & khoảng ngày)", expanded=False):
            adv1, adv2, adv3 = st.columns([1.4, 1.1, 1.1])
            with adv1:
                route_filter = st.selectbox(
                    "Lọc theo tuyến",
                    route_codes,
                    format_func=lambda r: "Tất cả tuyến" if r == "all" else r,
                )
            with adv2:
                use_date_filter = st.checkbox("Lọc theo khoảng ngày", value=False)
                date_from = st.date_input("Từ ngày", value=now_vn().date() - timedelta(days=30), disabled=not use_date_filter)
            with adv3:
                date_to = st.date_input("Đến ngày", value=now_vn().date(), disabled=not use_date_filter)

        # Tóm tắt nhanh 4 nhóm trạng thái (đồng bộ theo chế độ ẩn/hiện mẫu)
        if not df_user_routes.empty:
            df_summary = df_user_routes if include_demo else df_user_routes[df_user_routes["data_source"] == "real"]
            if not df_summary.empty:
                planned_summary = [
                    t for t in (upcoming_trips + overdue_trips)
                    if include_demo or t.get("data_source") != "demo_sample"
                ]
                c_up = sum(1 for t in planned_summary if not is_planned_trip_overdue(t))
                c_over = sum(1 for t in planned_summary if is_planned_trip_overdue(t))
                c_run = int((df_summary["status"] == "in_progress").sum())
                c_done = int((df_summary["status"] == "completed").sum())
                s1, s2, s3, s4 = st.columns(4)
                s1.metric("📌 Sắp tới", c_up)
                s2.metric("⏰ Quá hạn", c_over)
                s3.metric("🟢 Đang đi", c_run)
                s4.metric("✅ Hoàn thành", c_done)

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
        if not include_demo:
            trip_list = [t for t in trip_list if t.get("data_source") != "demo_sample"]
        if status_filter == "planned":
            trip_list = [t for t in trip_list if not is_planned_trip_overdue(t)]
        elif status_filter == "overdue":
            trip_list = [t for t in trip_list if is_planned_trip_overdue(t)]

        # Đưa chuyến đang đi lên đầu danh sách để dễ thao tác
        trip_list.sort(key=lambda item: (0 if item["status"] == "in_progress" else 1))

        page_size = 6
        total_trips = len(trip_list)
        total_pages = max(1, (total_trips + page_size - 1) // page_size)
        if total_pages > 1:
            cap_col, pg_col = st.columns([3.0, 1.2], vertical_alignment="center")
            with pg_col:
                hist_page = st.selectbox(
                    "Trang",
                    list(range(1, total_pages + 1)),
                    format_func=lambda p: f"Trang {p}/{total_pages}",
                    key="history_page_num",
                    label_visibility="collapsed",
                )
            start_idx = (hist_page - 1) * page_size
            visible_trips = trip_list[start_idx : start_idx + page_size]
            with cap_col:
                st.caption(
                    f"Hiển thị **{start_idx + 1}–{min(start_idx + page_size, total_trips)}** "
                    f"trong **{total_trips}** chuyến đi."
                )
        else:
            visible_trips = trip_list
            st.caption(f"Tìm thấy **{total_trips}** chuyến đi.")

        if not visible_trips:
            if not include_demo and has_demo_trips:
                st.info("Chưa có chuyến đi thực tế nào khớp bộ lọc. Tick **Hiện chuyến mẫu** ở trên nếu muốn xem dữ liệu minh họa.")
            else:
                st.info("Chưa có chuyến đi nào khớp bộ lọc.")

        for t in visible_trips:
            header = _format_trip_summary_header(t)
            with st.expander(header, expanded=(t["status"] == "in_progress")):
                c_info1, c_info2 = st.columns(2)
                with c_info1:
                    st.markdown(f"**📍 Từ:** {escape(t['origin_name'])}  \n**🎯 Đến:** {escape(t['dest_name'])}")
                    if t["status"] == "planned":
                        st.caption(
                            f"Tuyến: `{t['primary_route_code'] or '—'}` · "
                            f"Giờ dự kiến: {_fmt_dt(t.get('target_arrival_at') or t.get('recommended_departure_at'))}"
                        )
                    else:
                        st.caption(
                            f"Tuyến: `{t['primary_route_code'] or '—'}` · "
                            f"{_fmt_dt(t['started_at'])} → {_fmt_dt(t['ended_at'])}"
                        )
                with c_info2:
                    p_min = f"{round(t['planned_minutes'])} phút" if t["planned_minutes"] is not None else "—"
                    a_min = f"{round(t['actual_minutes'])} phút" if t["actual_minutes"] is not None else "—"
                    w_min = f"{round(t['wait_minutes'])} phút" if t["wait_minutes"] is not None else "—"
                    st.markdown(
                        f"**⏱️ Thời lượng:** Thực tế **{a_min}** · Dự kiến {p_min} · Chờ {w_min}  \n"
                        f"**💵 Chi phí:** Thực trả **{format_fare_display(t['actual_fare_vnd'])}** · Dự kiến {format_fare_display(t['planned_fare_vnd'])}"
                    )
                    if t.get("notes") and not str(t["notes"]).startswith("ADDR:"):
                        st.caption(f"📝 Ghi chú: {t['notes']}")

                if t.get("legs"):
                    st.caption("Các chặng: " + " → ".join(_leg_label_vi(l) for l in t["legs"]))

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

                # Nút hành động nhanh: Bắt đầu / Hoàn tất / Hủy + Đi lại + Mở form sửa khi cần
                act1, act2, act3 = st.columns([1.2, 1.2, 0.9])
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
                        if st.button("❌ Hủy chuyến đang đi", key=f"cancel_list_{t['id']}", width="stretch"):
                            cancel_active_trip(engine, user_id, t["id"])
                            _reset_planner_after_trip_change()
                            _set_flash("info", f"Đã hủy chuyến đang đi #{t['id']} và đưa lại về Dự kiến.")
                            st.rerun()
                with act2:
                    if st.button("🔁 Đi lại chuyến này", key=f"replay_{t['id']}", width="stretch"):
                        cloned = clone_trip_as_planned(engine, user_id, t["id"])
                        _set_flash(
                            "success",
                            f"Đã tạo chuyến dự kiến #{cloned['id']} ({cloned['route_label']}) — bấm Bắt đầu ngay ở đầu trang!",
                        )
                        st.rerun()
                edit_toggle_key = f"editing_trip_{t['id']}"
                with act3:
                    is_editing = bool(st.session_state.get(edit_toggle_key, False))
                    if st.button(
                        "✖️ Đóng sửa" if is_editing else "✏️ Sửa / Xóa",
                        key=f"toggle_edit_{t['id']}",
                        width="stretch",
                    ):
                        st.session_state[edit_toggle_key] = not is_editing
                        st.rerun()

                # Chỉ dựng form sửa/xóa khi người dùng chủ động bấm '✏️ Sửa / Xóa'
                is_planned = t["status"] == "planned"
                if st.session_state.get(edit_toggle_key):
                    with st.form(f"edit_trip_{t['id']}"):
                        if is_planned:
                            st.caption("Chuyến dự kiến chưa thực hiện — chỉ sửa ghi chú hoặc xóa nếu không đi nữa.")
                            fare_mode, new_fare, wait_mode, new_wait, new_actual = "unset", 0, "unset", 0.0, 0.0
                        else:
                            e1, e2 = st.columns(2)
                            with e1:
                                fare_mode = st.radio(
                                    "Trạng thái tiền vé thực trả",
                                    options=["recorded", "unset"],
                                    index=0 if t["actual_fare_vnd"] is not None else 1,
                                    format_func=lambda x: "Đã ghi tiền (gồm 0 đ)" if x == "recorded" else "Chưa ghi tiền",
                                    horizontal=True,
                                    key=f"fmode_{t['id']}",
                                )
                                new_fare = st.number_input(
                                    "Tiền thực trả (VNĐ)",
                                    min_value=0,
                                    step=1000,
                                    value=int(t["actual_fare_vnd"] or 0),
                                    key=f"fare_{t['id']}",
                                )
                            with e2:
                                wait_mode = st.radio(
                                    "Trạng thái phút chờ xe",
                                    options=["recorded", "unset"],
                                    index=0 if t["wait_minutes"] is not None else 1,
                                    format_func=lambda x: "Đã ghi (gồm 0 phút)" if x == "recorded" else "Chưa ghi",
                                    horizontal=True,
                                    key=f"wmode_{t['id']}",
                                )
                                new_wait = st.number_input(
                                    "Phút chờ xe",
                                    min_value=0,
                                    step=1,
                                    value=round(float(t["wait_minutes"] or 0)),
                                    key=f"wait_{t['id']}",
                                )
                                new_actual = st.number_input(
                                    "Thời lượng thực tế (phút)",
                                    min_value=0,
                                    step=1,
                                    value=round(float(t["actual_minutes"] or 0)),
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
                                st.session_state[edit_toggle_key] = False
                                _set_flash("success", f"Đã cập nhật chuyến #{t['id']}.")
                            except ValueError as exc:
                                _set_flash("warning", str(exc))
                            st.rerun()
                        if del_btn:
                            if not confirm_del:
                                show_action_popup_now(
                                    "warning",
                                    "Hãy tick 'Xác nhận xóa chuyến đi này' trước khi bấm Xóa.",
                                    title="⚠️ Chưa xác nhận xóa",
                                )
                            else:
                                delete_trip(engine, user_id, t["id"])
                                st.session_state.pop(edit_toggle_key, None)
                                _reset_planner_after_trip_change()
                                _set_flash("warning", f"Đã xóa chuyến #{t['id']} cùng các chặng liên quan.")
                                st.rerun()

    with tab_manual:
        st.markdown("#### Ghi nhận chuyến đi thủ công")
        stops_list = list_routable_stops(engine)
        stop_opts = {"(Tự nhập tên địa điểm)": None}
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
            label = st.text_input(
                "Tên hành trình (không bắt buộc)",
                value="",
                placeholder="Ví dụ: Đi chợ Bến Thành, Khám bệnh... (để trống sẽ tự đặt)",
            )
            c1, c2 = st.columns(2)
            with c1:
                pick_origin = searchable_select(
                    "Chọn trạm đi (hoặc tự nhập bên dưới)",
                    list(stop_opts.keys()),
                    key=f"manual_origin_{manual_form_gen}",
                )
                origin_free = st.text_input("Tên nơi đi", placeholder="Ví dụ: Nhà, Bệnh viện Chợ Rẫy...")
            with c2:
                pick_dest = searchable_select(
                    "Chọn trạm đến (hoặc tự nhập bên dưới)",
                    list(stop_opts.keys()),
                    key=f"manual_dest_{manual_form_gen}",
                )
                dest_free = st.text_input("Tên nơi đến", placeholder="Ví dụ: Chợ Bến Thành, Công viên...")

            c3, c4 = st.columns(2)
            with c3:
                trip_date = st.date_input(
                    "Ngày thực hiện" if manual_status == "completed" else "Ngày dự kiến",
                    value=now_vn().date(),
                )
                start_t = st.time_input(
                    "Giờ bắt đầu" if manual_status == "completed" else "Giờ dự kiến đến / đi",
                    value=time(7, 30),
                )
            with c4:
                if manual_status == "completed":
                    actual_min = st.number_input("Thời lượng thực tế (phút)", min_value=1, value=30, step=1)
                    manual_wait_mode = st.radio(
                        "Trạng thái phút chờ",
                        ["recorded", "unset"],
                        format_func=lambda x: "Ghi phút chờ (0 = lên ngay)" if x == "recorded" else "Chưa ghi chờ",
                        horizontal=True,
                    )
                    wait_min = st.number_input("Số phút chờ xe", min_value=0, value=0, step=1)
                else:
                    actual_min = 0
                    manual_wait_mode = "unset"
                    wait_min = 0
                    st.info("Chuyến dự kiến sẽ hiện nút **Bắt đầu chuyến ngay** ở đầu trang.")

            c5, c6 = st.columns(2)
            with c5:
                primary_route = st.text_input("Mã tuyến xe (không bắt buộc)", value="", placeholder="Ví dụ: 153, M1, 01")
                planned_min = st.number_input("Thời lượng dự kiến (phút, 0 nếu không rõ)", min_value=0, value=0, step=1)
            with c6:
                fare_title = "Tiền vé thực trả" if manual_status == "completed" else "Tiền vé dự kiến"
                manual_fare_mode = st.radio(
                    fare_title,
                    ["recorded", "unset"],
                    format_func=lambda x: "Nhập số tiền (0 đ = miễn phí)" if x == "recorded" else "Chưa ghi tiền (để trống)",
                    horizontal=True,
                )
                manual_fare = st.number_input("Số tiền (VNĐ)", min_value=0, value=0, step=1000)

            notes = st.text_area("Ghi chú", placeholder="Ví dụ: Trời mưa nhẹ, đi cùng người thân...")
            submitted = st.form_submit_button("💾 Lưu chuyến thủ công", type="primary", width="stretch")

            if submitted:
                o_obj = stop_opts[pick_origin]
                d_obj = stop_opts[pick_dest]
                o_code = o_obj["stop_code"] if o_obj else None
                d_code = d_obj["stop_code"] if d_obj else None
                o_name = (o_obj["stop_name"] if o_obj else origin_free.strip()) or "Điểm đi"
                d_name = (d_obj["stop_name"] if d_obj else dest_free.strip()) or "Điểm đến"
                final_label = label.strip() or f"{o_name} → {d_name}"

                s_dt = datetime.combine(trip_date, start_t, tzinfo=DEFAULT_TZ)
                day_type = "weekend" if s_dt.weekday() >= 5 else "weekday"
                fare_entered = int(manual_fare) if manual_fare_mode == "recorded" else None
                common_kwargs: dict[str, Any] = {
                    "engine": engine,
                    "user_id": user_id,
                    "route_label": final_label,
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
            pay_vi = "Không tiền mặt" if sr["payment_method"] == "cashless" else "Tiền mặt"
            addr_meta = parse_saved_route_addr_meta(sr.get("notes"))
            o_disp = addr_meta["start"] if addr_meta else sr["origin_name"]
            d_disp = addr_meta["end"] if addr_meta else sr["dest_name"]
            c_left, c_go, c_right = st.columns([3.2, 1.3, 0.7], vertical_alignment="center")
            with c_left:
                st.markdown(
                    f"**⭐ {sr['label']}**  \n"
                    f"{o_disp} → {d_disp}  \n"
                    f"Giờ mặc định: {sr['default_arrival_time'] or '—'} · Thanh toán: {pay_vi}"
                )
            with c_go:
                st.button(
                    "🔍 Tìm đường ngay",
                    key=f"use_sr_{sr['id']}",
                    type="primary",
                    on_click=_use_saved_route_in_planner,
                    args=(sr,),
                    width="stretch",
                )
            with c_right:
                if st.button("🗑️", key=f"del_sr_{sr['id']}", help="Xóa hành trình quen thuộc", width="stretch"):
                    delete_saved_route(engine, user_id, sr["id"])
                    _set_flash("warning", f"Đã xóa hành trình quen thuộc '{sr['label']}'.")
                    st.rerun()
            st.divider()
