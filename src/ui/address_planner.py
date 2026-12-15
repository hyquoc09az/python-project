"""Chọn địa điểm, so sánh nhiều phương án tối ưu (Nhanh / Rẻ / Ít chuyển / Ít đi bộ) và lập hành trình liên tuyến."""
from __future__ import annotations

from datetime import timedelta
import hashlib
import json
import math

import streamlit as st
from streamlit_folium import st_folium

from src.services.city_planner import (
    active_routes,
    nearby,
    next_opening_hint,
    plan_options,
    walk_leg,
)
from src.services.departure_advisor import advise_departure_from_db, classify_day_type
from src.services.route_planner import list_routable_stops
from src.services.service_hours import check_legs
from src.services.trip_manager import (
    create_planned_trip,
    format_fare_display,
    get_trip,
    list_saved_routes,
    parse_saved_route_addr_meta,
    save_favorite_route,
)
from src.services.user_places import (
    PLACE_CATEGORY_ICONS,
    delete_favorite_place,
    list_favorite_places,
    list_search_history,
    record_search_history,
    save_favorite_place,
)
from src.services.walking import distance, places
from src.ui.explain_chart import build_departure_explanation_figure
from src.ui.itinerary import render_journey, render_map_pin_bar, render_ml_coaching_card
from src.ui.map_view import city_map
from src.ui.place_search import address_search_box, place_picker_box
from src.ui.theme import get_theme_mode, push_action_popup, show_action_popup_now


def _choose(query, label, online, role):
    results, notice = places(query, online)
    if notice:
        st.caption(notice)
    if not results:
        role_label = "điểm đi" if role == "from" else "điểm đến"
        st.warning(
            f"Chưa tìm thấy {role_label} phù hợp cho '{query}'. "
            "Thử nhập tên đường, quận, tên ga Metro hoặc chạm chọn trên bản đồ."
        )
        return None, []
    return results[0], results[1:5]


def _resolve_point(query_text: str, place_dict: dict | None, label: str, online: bool, role: str):
    """Dùng ngay tọa độ đã chọn từ thanh tìm kiếm gợi ý nếu khớp văn bản, ngược lại mới dò lại."""
    if (
        isinstance(place_dict, dict)
        and place_dict.get("label") == query_text
        and place_dict.get("lat") is not None
        and place_dict.get("lon") is not None
    ):
        return (str(place_dict["label"]), (float(place_dict["lat"]), float(place_dict["lon"]))), []
    return _choose(query_text, label, online, role)


def _label(item):
    suffix = " đường thẳng" if item["approximate"] else " đi bộ"
    return f'{item["name"]} · {item["meters"]} m{suffix} · {", ".join(item["routes"])}'


def render_address(engine, user, moment, backwards, clock_mode, now):
    left, right = st.columns([4.8, 5.2], gap="medium")
    with left:
        _address_form(engine, user, backwards)
    with right:
        _address_result(engine, user, moment, backwards, clock_mode, now)


def _bump_sync() -> None:
    st.session_state["addr_sync_seq"] = int(st.session_state.get("addr_sync_seq", 0)) + 1


def _bump_fp_sync() -> None:
    st.session_state["fp_sync_seq"] = int(st.session_state.get("fp_sync_seq", 0)) + 1


def _clear_saved_trip_banners() -> None:
    for k in (
        "addr_save_planned_trip_saved_id",
        "addr_save_walk_close_saved_id",
        "addr_save_walk_night_saved_id",
    ):
        st.session_state.pop(k, None)


def _apply_history(origin_q: str, dest_q: str | None):
    st.session_state["addr_start"] = origin_q
    st.session_state["addr_end"] = dest_q or ""
    st.session_state["addr_start_place"] = None
    st.session_state["addr_end_place"] = None
    _bump_sync()
    online = bool(st.session_state.get("addr_online", True))
    st.session_state["address_query"] = (origin_q.strip(), (dest_q or "").strip(), online)
    st.session_state.pop("address_result", None)
    st.session_state.pop("last_recorded_resolved_pair", None)
    _clear_saved_trip_banners()


def _render_add_favorite_panel(engine, user_id: int, fav_places: list[dict[str, Any]]) -> None:
    """Khối thêm và quản lý địa điểm quen thuộc (mở khi bấm 'Thêm địa điểm quen thuộc')."""
    with st.container(border=True):
        h_left, h_right = st.columns([5, 1.2], vertical_alignment="center")
        with h_left:
            st.markdown("**📍 Thêm địa điểm quen thuộc**")
        with h_right:
            if st.button("✕", key="btn_close_fav_panel", help="Đóng", width="stretch"):
                st.session_state["addr_show_fav_form"] = False
                st.rerun()

        p_cat = st.radio(
            "Loại địa điểm",
            options=["home", "school", "work", "other"],
            format_func=lambda c: {"home": "🏠 Nhà", "school": "🎓 Trường", "work": "🏢 Công ty", "other": "📍 Khác"}[c],
            horizontal=True,
            key="new_fp_cat",
        )
        if st.session_state.get("_fp_prev_cat") != p_cat:
            st.session_state["_fp_prev_cat"] = p_cat
            _bump_fp_sync()

        default_lbl = {"home": "Nhà", "school": "Trường", "work": "Công ty", "other": ""}[p_cat]
        fp_submit = place_picker_box(
            label="Địa chỉ hoặc tên đường",
            value=str(st.session_state.get("addr_start", "")),
            online=bool(st.session_state.get("addr_online", True)),
            sync_seq=int(st.session_state.get("fp_sync_seq", 0)),
            favorites=fav_places,
            category_icons=PLACE_CATEGORY_ICONS,
            name_value=default_lbl,
        )
        if fp_submit is not None and fp_submit.get("seq") != st.session_state.get("_fp_last_submit_seq"):
            st.session_state["_fp_last_submit_seq"] = fp_submit.get("seq")
            p_label = str(fp_submit.get("name") if fp_submit.get("name") is not None else default_lbl).strip()
            p_addr = str(fp_submit.get("text") or "").strip()
            picked = fp_submit.get("place") if isinstance(fp_submit.get("place"), dict) else None
            lat_val = float(picked["lat"]) if picked and picked.get("lat") is not None else None
            lon_val = float(picked["lon"]) if picked and picked.get("lon") is not None else None
            try:
                save_favorite_place(
                    engine,
                    user_id,
                    p_label,
                    p_addr,
                    category=p_cat,
                    lat=lat_val,
                    lon=lon_val,
                )
                st.session_state["addr_show_fav_form"] = False
                push_action_popup("success", f"Đã lưu địa điểm quen thuộc '{p_label}'!", title="📍 Đã lưu địa điểm")
                st.rerun()
            except ValueError as exc:
                show_action_popup_now("warning", str(exc), title="⚠️ Không thể lưu địa điểm")

        if fav_places:
            st.divider()
            st.caption("Địa điểm đã lưu")
            for place in fav_places:
                icon = PLACE_CATEGORY_ICONS.get(place["category"], "📍")
                c_name, c_del = st.columns([5, 1.2], vertical_alignment="center")
                with c_name:
                    st.caption(f"{icon} **{place['label']}**  \n{place['address_text']}")
                with c_del:
                    if st.button("🗑️", key=f"fp_del_{place['id']}", help=f"Xóa {place['label']}", width="stretch"):
                        delete_favorite_place(engine, user_id, place["id"])
                        push_action_popup("info", f"Đã xóa địa điểm '{place['label']}'.", title="🗑️ Đã xóa địa điểm")
                        st.rerun()


def _apply_clear_field_payload(clear_payload: dict | None) -> bool:
    """Khi xóa 1 trong 2 ô địa điểm, đồng bộ ô nhập và làm mới xóa kế hoạch chuyến + bản đồ cũ."""
    if not isinstance(clear_payload, dict):
        return False
    seq = clear_payload.get("seq")
    if seq is None or seq == st.session_state.get("_addr_last_clear_seq"):
        return False
    st.session_state["_addr_last_clear_seq"] = seq
    if "start" in clear_payload:
        st.session_state["addr_start"] = str(clear_payload.get("start") or "")
    if "end" in clear_payload:
        st.session_state["addr_end"] = str(clear_payload.get("end") or "")
    if "start_place" in clear_payload:
        st.session_state["addr_start_place"] = clear_payload.get("start_place")
    if "end_place" in clear_payload:
        st.session_state["addr_end_place"] = clear_payload.get("end_place")
    had_query = "address_query" in st.session_state
    for key in (
        "address_query",
        "address_result",
        "address_result_key",
        "near_key",
        "near_stops",
        "last_recorded_resolved_pair",
    ):
        st.session_state.pop(key, None)
    _clear_saved_trip_banners()
    _bump_fp_sync()
    return had_query


def _apply_submit_payload(submit_payload: dict | None) -> bool:
    """Xử lý gửi tìm kiếm trước khi render component để đồng bộ ngay trạng thái has_query và addr_map_pick."""
    if not isinstance(submit_payload, dict):
        return False
    seq = submit_payload.get("seq")
    if seq is None or seq == st.session_state.get("_addr_last_submit_seq"):
        return False
    st.session_state["_addr_last_submit_seq"] = seq
    start_val = str(submit_payload.get("start") or "").strip()
    end_val = str(submit_payload.get("end") or "").strip()
    online_val = bool(submit_payload.get("online", st.session_state.get("addr_online", True)))
    start_place = submit_payload.get("start_place")
    end_place = submit_payload.get("end_place")

    st.session_state["addr_start"] = start_val
    st.session_state["addr_end"] = end_val
    st.session_state["addr_online"] = online_val
    st.session_state["addr_start_place"] = start_place
    st.session_state["addr_end_place"] = end_place
    st.session_state["address_query"] = (start_val, end_val, online_val)
    st.session_state.pop("address_result", None)
    st.session_state.pop("last_recorded_resolved_pair", None)
    _clear_saved_trip_banners()
    _bump_fp_sync()
    return True


def _address_form(engine, user, backwards: bool):
    user_id = int(user["id"])
    prev = st.session_state.get("address_query", ("", "", True))
    st.session_state.setdefault("addr_start", prev[0])
    st.session_state.setdefault("addr_end", prev[1])
    st.session_state.setdefault("addr_online", prev[2])
    st.session_state.setdefault("addr_payment", "cashless")
    st.session_state.setdefault("addr_travel_mode", "normal")
    st.session_state.setdefault("addr_sync_seq", 0)
    st.session_state.setdefault("fp_sync_seq", 0)
    st.session_state.setdefault("addr_show_fav_form", False)

    raw_box = st.session_state.get("addr_search_box")
    pre_clear = raw_box.get("clear_field") if isinstance(raw_box, dict) else getattr(raw_box, "clear_field", None)
    pre_submit = raw_box.get("submit") if isinstance(raw_box, dict) else getattr(raw_box, "submit", None)
    _apply_clear_field_payload(pre_clear)
    _apply_submit_payload(pre_submit)

    fav_places = list_favorite_places(engine, user_id)

    st.markdown("#### Bạn muốn đi đâu?")
    st.caption("Để trống điểm đến nếu chỉ muốn đi bộ ra trạm gần nhất.")

    submit_payload, draft_payload, swap_payload, toggle_fav_payload, clear_field_payload = address_search_box(
        start_value=str(st.session_state.get("addr_start", "")),
        end_value=str(st.session_state.get("addr_end", "")),
        online=bool(st.session_state.get("addr_online", True)),
        sync_seq=int(st.session_state.get("addr_sync_seq", 0)),
        favorites=fav_places,
        category_icons=PLACE_CATEGORY_ICONS,
        start_place=st.session_state.get("addr_start_place"),
        end_place=st.session_state.get("addr_end_place"),
        has_query=("address_query" in st.session_state),
    )

    if draft_payload is not None and draft_payload != st.session_state.get("_addr_last_draft"):
        st.session_state["_addr_last_draft"] = draft_payload
        if "start" in draft_payload:
            st.session_state["addr_start"] = str(draft_payload.get("start") or "")
        if "end" in draft_payload:
            st.session_state["addr_end"] = str(draft_payload.get("end") or "")
        if "start_place" in draft_payload:
            st.session_state["addr_start_place"] = draft_payload.get("start_place")
        if "end_place" in draft_payload:
            st.session_state["addr_end_place"] = draft_payload.get("end_place")
        _bump_fp_sync()

    if swap_payload is not None and swap_payload.get("seq") != st.session_state.get("_addr_last_swap_seq"):
        st.session_state["_addr_last_swap_seq"] = swap_payload.get("seq")
        new_start = str(swap_payload.get("start") or "")
        new_end = str(swap_payload.get("end") or "")
        st.session_state["addr_start"] = new_start
        st.session_state["addr_end"] = new_end
        st.session_state["addr_start_place"] = swap_payload.get("start_place")
        st.session_state["addr_end_place"] = swap_payload.get("end_place")
        _bump_fp_sync()
        if "address_query" in st.session_state and new_start.strip():
            _, _, q_online = st.session_state["address_query"]
            st.session_state["address_query"] = (new_start.strip(), new_end.strip(), q_online)
            st.session_state.pop("address_result", None)
            st.session_state.pop("last_recorded_resolved_pair", None)
            st.rerun()

    if toggle_fav_payload is not None and toggle_fav_payload.get("seq") != st.session_state.get("_addr_last_fav_seq"):
        st.session_state["_addr_last_fav_seq"] = toggle_fav_payload.get("seq")
        if toggle_fav_payload.get("start") is not None:
            st.session_state["addr_start"] = str(toggle_fav_payload.get("start") or "")
            _bump_fp_sync()
        st.session_state["addr_show_fav_form"] = not bool(st.session_state.get("addr_show_fav_form", False))
        st.rerun()

    if _apply_clear_field_payload(clear_field_payload):
        st.rerun()

    _apply_submit_payload(submit_payload)

    if st.session_state.get("addr_show_fav_form"):
        _render_add_favorite_panel(engine, user_id, fav_places)

    # Hành trình quen thuộc đã lưu (cả từ Địa chỉ và Ga/trạm quen thuộc)
    saved_routes_list = list_saved_routes(engine, user_id)
    if saved_routes_list:
        stop_coords = {
            s["stop_code"]: (s["stop_name"], s["lat"], s["lon"])
            for s in list_routable_stops(engine)
            if s.get("lat") is not None and s.get("lon") is not None
        }
        with st.expander(f"⭐ Hành trình quen thuộc đã lưu ({len(saved_routes_list)})"):
            for sr in saved_routes_list:
                addr_meta = parse_saved_route_addr_meta(sr.get("notes"))
                if addr_meta is not None:
                    o_lbl = str(addr_meta["start"])
                    d_lbl = str(addr_meta["end"])
                    o_place = (
                        {"label": o_lbl, "lat": float(addr_meta["start_lat"]), "lon": float(addr_meta["start_lon"])}
                        if addr_meta.get("start_lat") is not None and addr_meta.get("start_lon") is not None
                        else None
                    )
                    d_place = (
                        {"label": d_lbl, "lat": float(addr_meta["end_lat"]), "lon": float(addr_meta["end_lon"])}
                        if addr_meta.get("end_lat") is not None and addr_meta.get("end_lon") is not None
                        else None
                    )
                    btn_text = f"⭐ {sr['label']}"
                else:
                    o_info = stop_coords.get(sr["origin_stop_code"])
                    d_info = stop_coords.get(sr["dest_stop_code"])
                    if not o_info or not d_info:
                        continue
                    o_lbl, d_lbl = o_info[0], d_info[0]
                    o_place = {"label": o_info[0], "lat": float(o_info[1]), "lon": float(o_info[2])}
                    d_place = {"label": d_info[0], "lat": float(d_info[1]), "lon": float(d_info[2])}
                    btn_text = f"⭐ {sr['label']} ({sr['origin_name']} → {sr['dest_name']})"
                if st.button(
                    btn_text,
                    key=f"addr_sr_{sr['id']}",
                    width="stretch",
                ):
                    st.session_state["addr_start"] = o_lbl
                    st.session_state["addr_end"] = d_lbl
                    st.session_state["addr_start_place"] = o_place
                    st.session_state["addr_end_place"] = d_place
                    online_now = bool(st.session_state.get("addr_online", True))
                    st.session_state["address_query"] = (o_lbl, d_lbl, online_now)
                    st.session_state.pop("address_result", None)
                    st.session_state.pop("last_recorded_resolved_pair", None)
                    _clear_saved_trip_banners()
                    _bump_sync()
                    _bump_fp_sync()
                    st.rerun()

    # Lịch sử tìm kiếm gần đây (cắt ... gọn trong ô bằng CSS, luôn lưu tên vị trí thật)
    history = list_search_history(engine, user_id, limit=5)
    if history:
        with st.expander(f"🕒 Tìm kiếm gần đây ({len(history)})"):
            for item in history:
                label = item["origin_query"] + (f" → {item['dest_query']}" if item.get("dest_query") else " (ra trạm gần)")
                st.button(
                    f"🔁 {label}",
                    key=f"hist_{item['id']}",
                    on_click=_apply_history,
                    args=(item["origin_query"], item.get("dest_query")),
                    help=label,
                    width="stretch",
                )

    with st.expander("⚙️ Tuỳ chọn vé & gợi ý nâng cao"):
        st.radio(
            "Thanh toán vé Metro 1",
            options=["cashless", "cash"],
            format_func=lambda p: "Không tiền mặt (giảm 1.000đ)" if p == "cashless" else "Tiền mặt",
            horizontal=True,
            key="addr_payment",
        )
        if backwards:
            st.radio(
                "Chế độ gợi ý giờ xuất phát",
                options=["normal", "exam"],
                format_func=lambda m: "Ngày thường" if m == "normal" else "Đi sớm cho chắc (khám bệnh / hẹn quan trọng)",
                horizontal=True,
                key="addr_travel_mode",
            )

    st.caption("[© OpenStreetMap](https://www.openstreetmap.org/copyright) · "
               "[OSRM](https://routing.openstreetmap.de/about.html) · [Sửa bản đồ](https://www.openstreetmap.org/)")


def _pin_location(field, location, place=None):
    st.session_state[field] = location
    st.session_state[f"{field}_place"] = place
    _bump_sync()
    _bump_fp_sync()


def _render_city_map_picker(theme_mode: str) -> None:
    """Hiển thị bản đồ TP.HCM cho phép chạm chọn tọa độ điểm đi / điểm đến."""
    st.caption("Chạm bản đồ để chọn vị trí · Chạm nút 🎯 góc dưới phải để bật GPS theo dõi trực tiếp.")
    state = st_folium(
        city_map(theme_mode=theme_mode),
        width=None,
        height=460,
        returned_objects=["last_clicked"],
        key=f"city_start_{theme_mode}",
    )
    render_map_pin_bar(state, "city", _pin_location)


def _is_slow_low_walk_option(opt: dict, min_minutes: float) -> bool:
    """Phát hiện phương án ít đi bộ nhưng chậm hoặc phải đổi xe nhiều bất thường so với phương án nhanh nhất."""
    extra_min = opt["minutes"] - min_minutes
    return (
        ("walk" in opt.get("criteria", []))
        and (
            (extra_min >= 15 and opt["minutes"] >= min_minutes * 1.55)
            or (opt["transfers"] >= 2 and extra_min >= 12)
        )
    )


def _render_clickable_option_cards(options: list[dict], opt_state_key: str) -> int:
    """Hiển thị các thẻ phương án tối ưu cho phép chạm chọn trực tiếp (không cần radio trùng lặp)."""
    st.markdown("**Chọn phương án tối ưu**")
    selected_idx = int(st.session_state.get(opt_state_key, 0))
    if selected_idx >= len(options):
        selected_idx = 0
    min_minutes = min(o["minutes"] for o in options)

    with st.container(key="sg_opt_cards"):
        cols = st.columns(min(len(options), 3))
        for i, opt in enumerate(options):
            fare_val = opt.get("fare_vnd")
            fare_txt = "Miễn phí (0 đ)" if fare_val == 0 else (
                format_fare_display(fare_val) if fare_val is not None else "Tham khảo"
            )
            walk_m = opt.get("walk_meters", 0)
            is_active = i == selected_idx
            status_line = "✓ Đang chọn · " if is_active else ""
            warn_line = ""
            if _is_slow_low_walk_option(opt, min_minutes):
                extra_m = max(1, round(opt["minutes"] - min_minutes))
                warn_line = f"  \n⚠️ Lâu hơn {extra_m} phút · {opt['transfers']} lần chuyển"
            card_label = (
                f"{status_line}**{opt['merged_label']}**  \n"
                f"**{math.ceil(opt['minutes'])} phút**  \n"
                f"{fare_txt} · {opt['transfers']} chuyển · 🚶 {walk_m} m{warn_line}"
            )
            with cols[i % 3]:
                if st.button(
                    card_label,
                    key=f"{opt_state_key}_card_{i}",
                    type="primary" if is_active else "secondary",
                    width="stretch",
                ):
                    st.session_state[opt_state_key] = i
                    st.rerun()

    chosen_opt = options[selected_idx]
    if _is_slow_low_walk_option(chosen_opt, min_minutes):
        fastest = min(options, key=lambda o: o["minutes"])
        st.warning(
            f"⚠️ Phương án **{chosen_opt['merged_label']}** mất **{math.ceil(chosen_opt['minutes'])} phút** "
            f"({chosen_opt['transfers']} lần chuyển xe), chậm hơn **{round(chosen_opt['minutes'] - fastest['minutes'])} phút** "
            f"so với phương án nhanh nhất (**{math.ceil(fastest['minutes'])} phút**). "
            "Nếu có thể đi bộ thêm một đoạn ngắn, hãy cân nhắc chọn phương án nhanh hoặc ít chuyển tuyến hơn."
        )
    return selected_idx


def _go_my_trips() -> None:
    st.session_state["nav_page"] = "my_trips"


def _nearest_db_stop_code(engine, point: tuple[float, float]) -> str | None:
    best_code = None
    best_dist = float("inf")
    for s in list_routable_stops(engine):
        if s.get("lat") is None or s.get("lon") is None:
            continue
        d = distance(point, (float(s["lat"]), float(s["lon"])))
        if d < best_dist:
            best_dist = d
            best_code = s["stop_code"]
    return best_code


def _short_place_name(label: str) -> str:
    return str(label).split(" · ")[0].split(",")[0].strip() or str(label).strip()


def _render_save_planned_trip_button(
    engine,
    user: dict,
    option: dict,
    origin: tuple,
    destination: tuple,
    travel_mode_choice: str,
    backwards: bool,
    advice: dict | None = None,
    key: str = "addr_save_planned_trip",
) -> None:
    """Hiển thị nút lưu chuyến dự kiến và nút lưu hành trình quen thuộc cho chế độ Địa chỉ."""
    btn_col1, btn_col2 = st.columns(2)
    with btn_col1:
        if st.button("💾 Lưu chuyến dự kiến", width="stretch", type="primary", key=key):
            arrival = option["legs"][-1]["end_at"]
            rec_dep = advice["recommended_departure_at"] if advice is not None else option["departure"]
            saved = create_planned_trip(
                engine,
                user["id"],
                option,
                None,
                origin[0][:110],
                None,
                destination[0][:110],
                travel_mode=travel_mode_choice if backwards else "normal",
                day_type=classify_day_type(arrival),
                target_arrival_at=arrival,
                recommended_departure_at=rec_dep,
                deduplicate=True,
            )
            existed = bool(saved.get("already_existed"))
            st.session_state[f"{key}_saved_id"] = (saved["id"], existed)
            if existed:
                push_action_popup(
                    "info",
                    f"Chuyến dự kiến #{saved['id']} đã có trong Chuyến của tôi.",
                    title="ℹ️ Chuyến đã lưu trước đó",
                    nav_page="my_trips",
                    nav_label="🚌 Mở Chuyến của tôi",
                )
            else:
                push_action_popup(
                    "success",
                    f"Chuyến #{saved['id']} đã có trong Chuyến của tôi! Bấm 'Mở Chuyến của tôi' để bắt đầu khi xuất phát.",
                    title="💾 Đã lưu chuyến dự kiến",
                    nav_page="my_trips",
                    nav_label="🚌 Mở Chuyến của tôi",
                )
            st.rerun()

    with btn_col2:
        with st.popover("⭐ Lưu hành trình quen thuộc", width="stretch"):
            default_fav_label = f"{_short_place_name(origin[0])} → {_short_place_name(destination[0])}"[:120]
            fav_label = st.text_input(
                "Đặt tên hành trình",
                value=default_fav_label,
                key=f"{key}_fav_label_input",
            )
            if st.button("Xác nhận lưu", key=f"{key}_fav_confirm", width="stretch"):
                o_stop = _nearest_db_stop_code(engine, origin[1])
                d_stop = _nearest_db_stop_code(engine, destination[1])
                if not o_stop or not d_stop:
                    show_action_popup_now("error", "Chưa có dữ liệu trạm để lưu hành trình quen thuộc.")
                else:
                    raw_crit = option["criteria"][0] if option.get("criteria") else "time"
                    pref_crit = raw_crit if raw_crit in ("time", "fare", "transfers") else "time"
                    arrival_dt = option["legs"][-1]["end_at"]
                    addr_notes = "ADDR:" + json.dumps(
                        {
                            "start": origin[0],
                            "start_lat": float(origin[1][0]),
                            "start_lon": float(origin[1][1]),
                            "end": destination[0],
                            "end_lat": float(destination[1][0]),
                            "end_lon": float(destination[1][1]),
                        },
                        ensure_ascii=False,
                    )
                    try:
                        saved_fav = save_favorite_route(
                            engine=engine,
                            user_id=int(user["id"]),
                            label=fav_label,
                            origin_stop_code=o_stop,
                            dest_stop_code=d_stop,
                            preferred_criterion=pref_crit,
                            payment_method=st.session_state.get("addr_payment", "cashless"),
                            default_arrival_time=arrival_dt.strftime("%H:%M"),
                            route_signature=option.get("route_signature"),
                            notes=addr_notes,
                            deduplicate=True,
                        )
                        existed_fav = bool(saved_fav.get("already_existed"))
                        push_action_popup(
                            "info" if existed_fav else "success",
                            (
                                f"Chuyến này (**{saved_fav['label']}**) đã được lưu trong Hành trình quen thuộc trước đó!"
                                if existed_fav
                                else f"Đã lưu hành trình quen thuộc **{saved_fav['label']}** thành công!"
                            ),
                            title="⭐ Thông báo lưu hành trình",
                        )
                        st.rerun()
                    except ValueError as exc:
                        show_action_popup_now("error", str(exc), title="⚠️ Không thể lưu hành trình")

    saved_info = st.session_state.get(f"{key}_saved_id")
    if saved_info:
        saved_id = saved_info[0] if isinstance(saved_info, (tuple, list)) else saved_info
        live_trip = get_trip(engine, int(user["id"]), int(saved_id)) if saved_id else None
        if live_trip is not None and live_trip.get("status") == "planned":
            st.button(
                "🚌 Mở Chuyến của tôi để bấm Bắt đầu",
                key=f"{key}_open_mytrips",
                on_click=_go_my_trips,
                width="stretch",
            )
        else:
            st.session_state.pop(f"{key}_saved_id", None)


def _address_result(engine, user, moment, backwards, clock_mode, now):
    theme_mode = get_theme_mode()
    if "address_query" not in st.session_state:
        _render_city_map_picker(theme_mode)
        return

    _render_address_route_result(engine, user, moment, backwards, clock_mode, now)


def _render_address_route_result(engine, user, moment, backwards, clock_mode, now) -> bool:
    start, end, online = st.session_state["address_query"]
    payment_method = st.session_state.get("addr_payment", "cashless")
    travel_mode_choice = st.session_state.get("addr_travel_mode", "normal")

    origin, origin_alts = _resolve_point(
        start,
        st.session_state.get("addr_start_place"),
        "Chọn điểm đi",
        online,
        "from",
    )
    if end:
        destination, dest_alts = _resolve_point(
            end,
            st.session_state.get("addr_end_place"),
            "Chọn điểm đến",
            online,
            "to",
        )
    else:
        destination, dest_alts = None, []
    if not origin or (end and not destination):
        return False

    if (
        not isinstance(st.session_state.get("addr_start_place"), dict)
        or st.session_state["addr_start_place"].get("label") != origin[0]
    ):
        st.session_state["addr_start_place"] = {"label": origin[0], "lat": origin[1][0], "lon": origin[1][1]}
    if destination and (
        not isinstance(st.session_state.get("addr_end_place"), dict)
        or st.session_state["addr_end_place"].get("label") != destination[0]
    ):
        st.session_state["addr_end_place"] = {"label": destination[0], "lat": destination[1][0], "lon": destination[1][1]}

    resolved_pair = (origin[0], destination[0] if destination else None)
    if st.session_state.get("last_recorded_resolved_pair") != resolved_pair:
        record_search_history(engine, int(user["id"]), origin[0], destination[0] if destination else None)
        st.session_state["last_recorded_resolved_pair"] = resolved_pair
        changed_names = False
        if start != origin[0]:
            st.session_state["addr_start"] = origin[0]
            changed_names = True
        if destination and end != destination[0]:
            st.session_state["addr_end"] = destination[0]
            changed_names = True
        if changed_names:
            st.session_state["address_query"] = (origin[0], destination[0] if destination else "", online)
            _bump_sync()
            _bump_fp_sync()
            st.rerun()

    if destination and distance(origin[1], destination[1]) < 5:
        st.info("Hai điểm gần như trùng nhau. Hãy chọn địa điểm khác.")
        return False

    straight_m = distance(origin[1], destination[1]) if destination else None

    # Nếu 2 điểm rất gần nhau (<= 450m): đi bộ thẳng ngay, không ép chọn trạm xe buýt/Metro
    if destination and straight_m is not None and straight_m <= 450:
        options, error = plan_options(
            origin, destination, [], [], moment, backwards=backwards, online=online, payment_method=payment_method
        )
        if error or not options:
            st.warning(error or "Không tạo được lộ trình đi bộ.")
            return False
        w_opt = options[0]
        if w_opt["legs"][0]["start_at"] < now:
            st.warning("Bạn cần xuất phát sớm hơn giờ hiện tại. Vui lòng chọn giờ đến muộn hơn.")
            return False
        st.success(f"🚶 Hai địa điểm chỉ cách nhau khoảng **{round(straight_m)} m** — đi bộ thẳng nhanh hơn và tiết kiệm 0 đ!")
        render_journey(w_opt, on_pick_location=_pin_location)
        _render_save_planned_trip_button(
            engine,
            user,
            w_opt,
            origin,
            destination,
            travel_mode_choice,
            backwards,
            key="addr_save_walk_close",
        )
        return True

    # Không gọi lại dịch vụ khi bấm lưu, chọn trạm hoặc mở chi tiết.
    key = (origin, destination, moment.replace(second=0, microsecond=0), clock_mode, online)
    if st.session_state.get("near_key") != key:
        with st.spinner("Đang tìm trạm đang khai thác quanh bạn…"):
            # Chiều đích (ends) luôn lọc theo ngày (by_date=True) để không loại oan chuyến lên xe trước giờ đóng
            # nhưng tới đích sau giờ đóng tuyến (vd: lên Metro 21:26, đến Suối Tiên 22:05).
            starts = nearby(origin[1], moment, online=online, by_date=backwards and bool(destination))
            ends = nearby(destination[1], moment, True, online, by_date=True) if destination else []
            st.session_state.update(near_key=key, near_stops=(starts, ends))
    starts, ends = st.session_state["near_stops"]

    if not starts or (destination and not ends):
        hint = next_opening_hint(origin[1], moment)
        # Cho phép đi bộ trực tiếp cả ban đêm (<= 2 km) bất kể xe buýt / Metro đã hết giờ hoạt động
        if destination and straight_m is not None and straight_m <= 2000:
            walk_opts, walk_err = plan_options(
                origin, destination, [], [], moment, backwards=backwards, online=online, payment_method=payment_method
            )
            if not walk_err and walk_opts:
                w_opt = walk_opts[0]
                if w_opt["legs"][0]["start_at"] < now:
                    st.warning("Bạn cần xuất phát sớm hơn giờ hiện tại. Vui lòng chọn giờ đến muộn hơn.")
                    return False
                extra = f" · Tuyến công cộng gần nhất: {hint}." if hint else ""
                st.info(
                    f"🌙 Phương tiện công cộng quanh đây đang ngoài khung hoạt động — "
                    f"gợi ý **đi bộ thẳng** ({w_opt['walk_meters']} m · ~{math.ceil(w_opt['minutes'])} phút){extra}"
                )
                render_journey(w_opt, on_pick_location=_pin_location)
                _render_save_planned_trip_button(
                    engine,
                    user,
                    w_opt,
                    origin,
                    destination,
                    travel_mode_choice,
                    backwards,
                    key="addr_save_walk_night",
                )
                return True
        extra = f" Gợi ý: **{hint}**." if hint else ""
        st.warning(
            "Chưa có trạm đang khai thác phù hợp với giờ đã chọn trong bán kính 1,5 km. "
            f"Thử giờ khác hoặc kiểm tra lại vị trí.{extra}"
        )
        return False

    if not destination:
        starts = [dict(s, routes=routes) for s in starts
                  if (routes := active_routes(s["code"], moment if backwards else moment + timedelta(minutes=s["minutes"])))]
        if not starts:
            hint = next_opening_hint(origin[1], moment)
            extra = f" ({hint})" if hint else ""
            st.warning(f"Các tuyến gần đây đã hết giờ khi bạn đi bộ đến trạm. Hãy chọn khung giờ khác.{extra}")
            return False

    if starts[0]["approximate"]:
        st.caption("Trạm đang khai thác được xếp theo khoảng cách thẳng. Chưa xác nhận đường đi bộ ngắn nhất.")
    else:
        st.caption("Đã so sánh đường đi bộ đến các trạm đang khai thác lân cận trong bán kính 1,5 km.")

    st.markdown("**Trạm gần điểm đi**")
    if destination:
        chosen = st.selectbox("Chọn trạm lên xe", [None, *starts],
                              format_func=lambda r: _label(r) if r else "Tự chọn trạm tối ưu theo từng phương án")
        st.caption("Gần nhất trong nhóm đã xét · " + _label(starts[0]))
    else:
        chosen = st.selectbox("Đi bộ tới", starts, format_func=_label)

    selection = (key, chosen["code"] if chosen else None, payment_method)
    if st.session_state.get("address_result_key") != selection or "address_result" not in st.session_state:
        with st.spinner("Đang tối ưu các phương án (Nhanh nhất / Tiết kiệm / Ít chuyển / Ít đi bộ)…"):
            if destination:
                preview = st.empty()

                def show_first_route(route):
                    if route["departure"] < now:
                        return
                    lines = " → ".join(
                        "Metro 1" if leg["mode"] == "metro" else f"Buýt {leg['bus_ref']}"
                        for leg in route["legs"] if leg["mode"] != "walk"
                    )
                    preview.info(
                        f"Đã tìm được **{lines}** · {math.ceil(route['minutes'])} phút · "
                        f"{format_fare_display(route['fare_vnd'])}. Đang so sánh các phương án còn lại…"
                    )

                options, error = plan_options(
                    origin,
                    destination,
                    [chosen] if chosen else starts,
                    ends,
                    moment,
                    backwards=backwards,
                    online=online,
                    payment_method=payment_method,
                    on_first_route=show_first_route,
                )
                preview.empty()
            else:
                leg = walk_leg((origin[0], "A", origin[1]), (chosen["name"], chosen["code"], chosen["point"]),
                               chosen["minutes"], online)
                departure = moment - timedelta(minutes=leg["planned_minutes"]) if backwards else moment
                check_legs([leg], departure)
                options = [dict(
                    legs=[leg],
                    path=leg["stop_codes"],
                    minutes=leg["planned_minutes"],
                    transfers=0,
                    walk_meters=int(leg.get("meters", 0)),
                    fare_vnd=0,
                    criteria=["time"],
                    labels=["🚶 Đi bộ ra trạm"],
                    merged_label="🚶 Đi bộ ra trạm",
                    departure=departure,
                )]
                error = None
            st.session_state.update(address_result=(options, error), address_result_key=selection)

    options, error = st.session_state["address_result"]
    if error or not options:
        st.warning(error or "Không tìm được lộ trình phù hợp.")
        return False

    # So sánh nhiều phương án bằng thẻ chữ nhật chạm chọn trực tiếp
    if len(options) > 1:
        opt_state_key = f"addr_opt_{hashlib.sha1(repr(selection).encode()).hexdigest()[:10]}"
        opt_idx = _render_clickable_option_cards(options, opt_state_key)
        option = options[opt_idx]
    else:
        option = options[0]

    if option["legs"][0]["start_at"] < now:
        st.warning("Bạn cần xuất phát sớm hơn giờ hiện tại. Vui lòng chọn giờ đến muộn hơn.")
        return False

    if not destination:
        routes = active_routes(chosen["code"], option["legs"][0]["end_at"])
        if not routes:
            st.warning("Không còn tuyến trong giờ hoạt động khi bạn tới trạm. Hãy chọn trạm hoặc giờ khác.")
            return False
        st.caption("Trong khung hoạt động lúc tới trạm · " + ", ".join(routes))

    if destination and not option.get("is_direct_walk") and option["legs"][0]["to_stop_code"] != starts[0]["code"]:
        st.info("Trạm lên xe khác trạm gần nhất để phù hợp với chiều chạy và điểm đến.")

    # Tích hợp M09 Gợi ý giờ xuất phát + Học máy ngay trong chế độ Tìm theo địa chỉ!
    advice = None
    if destination and backwards:
        advice = advise_departure_from_db(
            engine=engine,
            user_id=int(user["id"]),
            target_arrival=moment,
            graph_estimated_minutes=option["minutes"],
            travel_mode=travel_mode_choice,
            route_signature=option.get("route_signature"),
            include_demo_samples=True,
            relax_time_window_if_empty=True,
        )
        render_ml_coaching_card(
            engine, int(user["id"]), advice, moment, option.get("route_signature") or option.get("primary_route_code")
        )

    render_journey({**option, "nearby": starts}, on_pick_location=_pin_location)

    if origin_alts or dest_alts:
        with st.expander("🔎 Không đúng địa điểm? Chọn lại địa điểm khác cùng tên", expanded=False):
            if origin_alts:
                st.caption("Các địa điểm khác cho **Điểm đi**:")
                for idx, (alt_lbl, alt_pt) in enumerate(origin_alts):
                    if st.button(f"📍 Điểm đi: {alt_lbl}", key=f"alt_orig_{idx}", width="stretch"):
                        _pin_location("addr_start", alt_lbl, {"label": alt_lbl, "lat": alt_pt[0], "lon": alt_pt[1]})
                        st.session_state["address_query"] = (alt_lbl, destination[0] if destination else "", online)
                        st.session_state.pop("address_result", None)
                        st.rerun()
            if dest_alts:
                st.caption("Các địa điểm khác cho **Điểm đến**:")
                for idx, (alt_lbl, alt_pt) in enumerate(dest_alts):
                    if st.button(f"🎯 Điểm đến: {alt_lbl}", key=f"alt_dest_{idx}", width="stretch"):
                        _pin_location("addr_end", alt_lbl, {"label": alt_lbl, "lat": alt_pt[0], "lon": alt_pt[1]})
                        st.session_state["address_query"] = (origin[0], alt_lbl, online)
                        st.session_state.pop("address_result", None)
                        st.rerun()

    if destination:
        st.caption("Giá vé ước tính theo bảng giá Metro số 1 và xe buýt TP.HCM.")
        _render_save_planned_trip_button(
            engine,
            user,
            option,
            origin,
            destination,
            travel_mode_choice,
            backwards,
            advice=advice,
        )

        if advice is not None:
            with st.expander("🎯 Vì sao chọn giờ xuất phát này?"):
                st.caption(advice["basis_label"])
                st.plotly_chart(
                    build_departure_explanation_figure(advice),
                    width="stretch",
                    config={"displayModeBar": False},
                )
    return True
