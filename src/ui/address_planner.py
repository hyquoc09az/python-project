"""Chọn địa điểm, so sánh nhiều phương án tối ưu (Nhanh / Rẻ / Ít chuyển / Ít đi bộ) và lập hành trình liên tuyến."""
from __future__ import annotations

from datetime import timedelta
import hashlib
import math
from html import escape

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
from src.services.service_hours import check_legs
from src.services.trip_manager import create_planned_trip, format_fare_display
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
from src.ui.itinerary import render_journey, render_ml_coaching_card
from src.ui.map_view import city_map
from src.ui.theme import get_theme_mode


def _choose(query, label, online, role):
    results, notice = places(query, online)
    if notice:
        st.caption(notice)
    if not results:
        st.warning(f"Không tìm thấy {label.lower()}. Thử nhập số nhà, tên đường và phường hoặc tọa độ.")
        return None
    return st.selectbox(label, results, format_func=lambda r: r[0],
                        key=f"place_{role}_{hashlib.sha1(query.encode()).hexdigest()[:12]}")


def _label(item):
    suffix = " đường thẳng" if item["approximate"] else " đi bộ"
    return f'{item["name"]} · {item["meters"]} m{suffix} · {", ".join(item["routes"])}'


def render_address(engine, user, moment, backwards, clock_mode, now):
    left, right = st.columns([4, 6], gap="medium")
    with left:
        _address_form(engine, user, backwards)
    with right:
        _address_result(engine, user, moment, backwards, clock_mode, now)


def _swap_addresses():
    a = st.session_state.get("addr_start", "")
    b = st.session_state.get("addr_end", "")
    st.session_state["addr_start"] = b
    st.session_state["addr_end"] = a
    if "address_query" in st.session_state:
        _, _, online = st.session_state["address_query"]
        if b.strip():
            st.session_state["address_query"] = (b.strip(), a.strip(), online)
            st.session_state.pop("address_result", None)


def _apply_history(origin_q: str, dest_q: str | None):
    st.session_state["addr_start"] = origin_q
    st.session_state["addr_end"] = dest_q or ""
    online = bool(st.session_state.get("addr_online", True))
    st.session_state["address_query"] = (origin_q.strip(), (dest_q or "").strip(), online)
    st.session_state.pop("address_result", None)


def _address_form(engine, user, backwards: bool):
    user_id = int(user["id"])
    prev = st.session_state.get("address_query", ("", "", True))
    st.session_state.setdefault("addr_start", prev[0])
    st.session_state.setdefault("addr_end", prev[1])
    st.session_state.setdefault("addr_online", prev[2])
    st.session_state.setdefault("addr_payment", "cashless")
    st.session_state.setdefault("addr_travel_mode", "normal")

    st.markdown("#### Bạn muốn đi đâu?")
    st.caption("Để trống điểm đến nếu chỉ muốn đi bộ ra trạm gần nhất.")
    with st.form("find_places"):
        start = st.text_input("Điểm đi", key="addr_start", placeholder="Ví dụ 280 An Dương Vương, Quận 5", max_chars=180)
        end = st.text_input("Điểm đến (tuỳ chọn)", key="addr_end", placeholder="Ví dụ Chợ Bến Thành", max_chars=180)
        online = st.checkbox("Tìm địa chỉ và đường đi bộ trực tuyến", key="addr_online")
        st.caption("Khi bật, địa chỉ được gửi tới Photon và tọa độ tới OSRM FOSSGIS. "
                   "Tắt để chỉ tra trạm và tọa độ trong máy.")
        submitted = st.form_submit_button("Tìm trạm và lộ trình", type="primary", width="stretch")

    if submitted:
        st.session_state["address_query"] = (start.strip(), end.strip(), online)
        st.session_state.pop("address_result", None)
        if start.strip():
            record_search_history(engine, user_id, start.strip(), end.strip() or None)

    act1, act2 = st.columns(2)
    with act1:
        st.button("⇅ Đảo chiều", on_click=_swap_addresses, width="stretch")
    with act2:
        if "address_query" in st.session_state or submitted:
            st.button("🗺️ Chọn lại trên bản đồ", on_click=_clear_query, width="stretch")
        else:
            st.button("🧹 Xóa ô nhập", on_click=_clear_inputs, width="stretch")

    # Địa điểm yêu thích (Nhà, Trường, Công ty)
    fav_places = list_favorite_places(engine, user_id)
    if fav_places:
        st.markdown("**⭐ Địa điểm đã lưu**")
        for place in fav_places:
            icon = PLACE_CATEGORY_ICONS.get(place["category"], "📍")
            c_name, c_from, c_to, c_del = st.columns([3.5, 1.5, 1.5, 0.8])
            with c_name:
                st.caption(f"{icon} **{place['label']}**  \n{place['address_text'][:42]}")
            with c_from:
                st.button(
                    "Đi",
                    key=f"fp_from_{place['id']}",
                    on_click=_pin_location,
                    args=("addr_start", place["address_text"]),
                    help=f"Đặt {place['label']} làm điểm đi",
                    width="stretch",
                )
            with c_to:
                st.button(
                    "Đến",
                    key=f"fp_to_{place['id']}",
                    on_click=_pin_location,
                    args=("addr_end", place["address_text"]),
                    help=f"Đặt {place['label']} làm điểm đến",
                    width="stretch",
                )
            with c_del:
                if st.button("✕", key=f"fp_del_{place['id']}", help="Xóa địa điểm này"):
                    delete_favorite_place(engine, user_id, place["id"])
                    st.rerun()

    with st.expander("➕ Lưu nhanh Nhà / Trường / Công ty"):
        p_cat = st.selectbox(
            "Loại địa điểm",
            options=["home", "school", "work", "other"],
            format_func=lambda c: {"home": "🏠 Nhà", "school": "🎓 Trường", "work": "🏢 Công ty", "other": "📍 Khác"}[c],
            key="new_fp_cat",
        )
        default_lbl = {"home": "Nhà", "school": "Trường", "work": "Công ty", "other": "Điểm quen"}[p_cat]
        p_label = st.text_input("Tên gọi", value=default_lbl, key="new_fp_label")
        p_addr = st.text_input(
            "Địa chỉ hoặc tọa độ",
            value=st.session_state.get("addr_start", ""),
            placeholder="Ví dụ: 280 An Dương Vương, Quận 5",
            key="new_fp_addr",
        )
        if st.button("💾 Lưu địa điểm", key="btn_save_fp", width="stretch"):
            try:
                save_favorite_place(engine, user_id, p_label, p_addr, category=p_cat)
                st.success(f"Đã lưu '{p_label}'!")
                st.rerun()
            except ValueError as exc:
                st.warning(str(exc))

    # Lịch sử tìm kiếm gần đây
    history = list_search_history(engine, user_id, limit=5)
    if history:
        with st.expander(f"🕒 Tìm kiếm gần đây ({len(history)})"):
            for item in history:
                label = item["origin_query"] + (f" → {item['dest_query']}" if item.get("dest_query") else " (ra trạm gần)")
                st.button(
                    f"🔁 {label[:65]}",
                    key=f"hist_{item['id']}",
                    on_click=_apply_history,
                    args=(item["origin_query"], item.get("dest_query")),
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
                format_func=lambda m: "Ngày thường (Trung vị)" if m == "normal" else "Hôm nay đi thi (P90)",
                horizontal=True,
                key="addr_travel_mode",
            )

    st.caption("[© OpenStreetMap](https://www.openstreetmap.org/copyright) · "
               "[OSRM](https://routing.openstreetmap.de/about.html) · [Sửa bản đồ](https://www.openstreetmap.org/)")


def _clear_query():
    for key in ("address_query", "address_result", "near_key"):
        st.session_state.pop(key, None)


def _clear_inputs():
    st.session_state["addr_start"] = ""
    st.session_state["addr_end"] = ""


def _pin_location(field, location):
    st.session_state[field] = location


def _render_option_cards(options: list[dict], selected_idx: int) -> None:
    cols = st.columns(min(len(options), 3))
    for i, opt in enumerate(options[:3]):
        cls = "sg-opt-card active" if i == selected_idx else "sg-opt-card"
        fare_val = opt.get("fare_vnd")
        fare_txt = "Miễn phí (0 đ)" if fare_val == 0 else (
            format_fare_display(fare_val) if fare_val is not None else "Tham khảo"
        )
        walk_m = opt.get("walk_meters", 0)
        with cols[i]:
            st.markdown(
                f"""
                <div class="{cls}">
                    <div style="font-size:13px;font-weight:700">{escape(opt['merged_label'])}</div>
                    <div style="font-size:1.35rem;font-weight:800;margin-top:3px">{math.ceil(opt['minutes'])} phút</div>
                    <div style="font-size:13.5px;margin-top:3px;opacity:0.9">
                        {escape(fare_txt)} · {opt['transfers']} chuyển · 🚶 {walk_m} m
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def _address_result(engine, user, moment, backwards, clock_mode, now):
    theme_mode = get_theme_mode()
    if "address_query" not in st.session_state:
        st.caption("Chạm bản đồ để chọn vị trí · Chạm nút 🎯 góc dưới phải để bật GPS theo dõi trực tiếp.")
        state = st_folium(
            city_map(theme_mode=theme_mode),
            width=None,
            height=500,
            returned_objects=["last_clicked"],
            key=f"city_start_{theme_mode}",
        )
        pin = (state or {}).get("last_clicked")
        if pin:
            location = f'{pin["lat"]:.6f}, {pin["lng"]:.6f}'
            st.caption("📍 Vị trí đã chấm trên bản đồ · " + location)
            with st.container(horizontal=True):
                st.button("Đặt làm điểm đi", on_click=_pin_location, args=("addr_start", location))
                st.button("Đặt làm điểm đến", on_click=_pin_location, args=("addr_end", location))
        return

    start, end, online = st.session_state["address_query"]
    payment_method = st.session_state.get("addr_payment", "cashless")
    travel_mode_choice = st.session_state.get("addr_travel_mode", "normal")

    origin = _choose(start, "Chọn điểm đi", online, "from")
    destination = _choose(end, "Chọn điểm đến", online, "to") if end else None
    if not origin or (end and not destination):
        return
    if destination and distance(origin[1], destination[1]) < 5:
        st.info("Hai điểm gần như trùng nhau. Hãy chọn địa điểm khác.")
        return

    straight_m = distance(origin[1], destination[1]) if destination else None

    # Nếu 2 điểm rất gần nhau (<= 450m): đi bộ thẳng ngay, không ép chọn trạm xe buýt/Metro
    if destination and straight_m is not None and straight_m <= 450:
        options, error = plan_options(
            origin, destination, [], [], moment, backwards=backwards, online=online, payment_method=payment_method
        )
        if error or not options:
            st.warning(error or "Không tạo được lộ trình đi bộ.")
            return
        st.success(f"🚶 Hai địa điểm chỉ cách nhau khoảng **{round(straight_m)} m** — đi bộ thẳng nhanh hơn và tiết kiệm 0 đ!")
        render_journey(options[0])
        return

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
                    return
                extra = f" · Tuyến công cộng gần nhất: {hint}." if hint else ""
                st.info(
                    f"🌙 Phương tiện công cộng quanh đây đang ngoài khung hoạt động — "
                    f"gợi ý **đi bộ thẳng** ({w_opt['walk_meters']} m · ~{math.ceil(w_opt['minutes'])} phút){extra}"
                )
                render_journey(w_opt)
                return
        extra = f" Gợi ý: **{hint}**." if hint else ""
        st.warning(
            "Chưa có trạm đang khai thác phù hợp với giờ đã chọn trong bán kính 1,5 km. "
            f"Thử giờ khác hoặc kiểm tra lại vị trí.{extra}"
        )
        return

    if not destination:
        starts = [dict(s, routes=routes) for s in starts
                  if (routes := active_routes(s["code"], moment if backwards else moment + timedelta(minutes=s["minutes"])))]
        if not starts:
            hint = next_opening_hint(origin[1], moment)
            extra = f" ({hint})" if hint else ""
            st.warning(f"Các tuyến gần đây đã hết giờ khi bạn đi bộ đến trạm. Hãy chọn khung giờ khác.{extra}")
            return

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
        return

    # So sánh nhiều phương án dưới dạng thẻ + radio chọn
    if len(options) > 1:
        opt_idx = st.radio(
            "So sánh các phương án tối ưu",
            options=list(range(len(options))),
            horizontal=True,
            key=f"addr_opt_{hashlib.sha1(repr(selection).encode()).hexdigest()[:10]}",
            format_func=lambda i: (
                f"{options[i]['merged_label']} — {math.ceil(options[i]['minutes'])}p | "
                f"{format_fare_display(options[i].get('fare_vnd'))} | {options[i]['transfers']} chuyển"
            ),
        )
        _render_option_cards(options, opt_idx)
        option = options[opt_idx]
    else:
        option = options[0]

    if option["legs"][0]["start_at"] < now:
        st.warning("Bạn cần xuất phát sớm hơn giờ hiện tại. Vui lòng chọn giờ đến muộn hơn.")
        return

    if not destination:
        routes = active_routes(chosen["code"], option["legs"][0]["end_at"])
        if not routes:
            st.warning("Không còn tuyến trong giờ hoạt động khi bạn tới trạm. Hãy chọn trạm hoặc giờ khác.")
            return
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

    render_journey({**option, "nearby": starts})

    if destination:
        st.caption("Giá vé ước tính theo bảng giá Metro 1 (QĐ 5327) và bảng vé buýt công cộng (`route_info.csv`).")
        if st.button("💾 Lưu chuyến dự kiến", width="stretch", type="primary"):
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
            if saved.get("already_existed"):
                st.info(f"Chuyến dự kiến #{saved['id']} đã có trong Chuyến của tôi.")
            else:
                st.success(f"Chuyến #{saved['id']} đã có trong Chuyến của tôi.")

        if advice is not None:
            with st.expander("🎯 Vì sao chọn giờ xuất phát này?"):
                st.caption(advice["basis_label"])
                st.plotly_chart(
                    build_departure_explanation_figure(advice),
                    width="stretch",
                    config={"displayModeBar": False},
                )
