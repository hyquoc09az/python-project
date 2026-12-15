"""Bản đồ, thẻ hành trình Mã hóa 3 lớp, Vàng Chỉ Dẫn và Đọc giọng nói dùng chung (Urban Eco-Wayfinding)."""
from __future__ import annotations

import hashlib
import math
from html import escape

import streamlit as st
from streamlit_folium import st_folium

from src.services.dashboard_stats import load_user_trips_df
from src.services.ml_predictor import predict_trip_duration
from src.services.walking import describe_point, distance, navigation_url
from src.ui.map_view import build_route_map
from src.ui.theme import (
    get_theme_mode,
    render_action_popup_if_needed,
    render_voice_and_share_bar,
    transit_badge_html,
    transit_style,
    wayfinding_strip_html,
)


def render_ml_coaching_card(
    engine,
    user_id: int,
    advice: dict,
    target_dt,
    route_key: str | None,
    include_demo_samples: bool | None = None,
) -> None:
    """Hiển thị thẻ gợi ý xuất phát thông minh kết hợp lịch sử (P50/P90) và Học máy (Ridge Regression)."""
    use_demo = (
        bool(advice.get("includes_demo_samples", True))
        if include_demo_samples is None
        else bool(include_demo_samples)
    )
    df_user = load_user_trips_df(
        engine,
        user_id,
        data_source=None if use_demo else "real",
    )
    ml_info = predict_trip_duration(df_user, route_key or "", advice.get("recommended_departure_at"))

    dep_str = advice["recommended_departure_str"]
    arr_str = target_dt.strftime("%H:%M")
    chosen_min = round(float(advice["chosen_minutes"]))
    mode_tag = (
        "⏰ Chế độ Đi sớm cho chắc (dự phòng thêm)"
        if advice["travel_mode"] == "exam"
        else "🧭 Chế độ Ngày thường"
    )

    bullets = [
        f"Cần có mặt lúc <b>{arr_str}</b> · Thời lượng dự tính: <b>{chosen_min} phút</b>."
    ]
    if ml_info["recent_total"] > 0:
        bullets.append(
            f"Trong <b>{ml_info['recent_total']}</b> chuyến {ml_info['recent_scope']} gần nhất, "
            f"có <b>{ml_info['recent_late_count']}</b> lần đến trễ."
        )
    if advice["travel_mode"] == "exam" and advice.get("buffer_minutes", 0) > 0:
        bullets.append(f"Đã cộng thêm <b>+{round(float(advice['buffer_minutes']))} phút</b> dự phòng so với ngày thường.")
    tech_notes = [f"Phương pháp tính giờ: {escape(advice['metric_name'])}"]
    if ml_info["ready"] and ml_info["predicted_minutes"] is not None:
        bullets.append(
            f"✨ Gợi ý thông minh dự đoán chuyến này khoảng <b>{round(float(ml_info['predicted_minutes']))} phút</b> "
            f"(học từ {ml_info['sample_count']} chuyến trước)."
        )
        tech_notes.append(
            f"Mô hình Hồi quy Ridge (scikit-learn): {ml_info['predicted_minutes']:.1f} phút ({ml_info['sample_count']} mẫu)."
        )

    tech_html = (
        "<details style='margin-top:6px;font-size:12.5px;opacity:0.8'>"
        "<summary style='cursor:pointer;font-weight:600'>Thông tin kỹ thuật</summary>"
        f"<div style='margin-top:3px'>{' · '.join(tech_notes)}</div></details>"
    )
    items_html = "".join(f"<div style='font-size:14px;margin-top:5px;line-height:1.48'>• {b}</div>" for b in bullets)
    exam_cls = " is-exam" if advice["travel_mode"] == "exam" else ""
    st.markdown(
        f"""
        <div class="sg-coach-card{exam_cls}">
            <div style="font-size:13px;font-weight:700;text-transform:uppercase;letter-spacing:0.02em">{mode_tag}</div>
            <div style="font-size:1.18rem;font-weight:800;margin-top:6px;line-height:1.4">
                Nên xuất phát lúc <span class="sg-coach-time">{dep_str}</span> để kịp đến trước {arr_str}
            </div>
            {items_html}
            {tech_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def _walk_step_icon(step: str) -> str:
    low = step.casefold()
    if "đến điểm cuối" in low or "sát điểm đến" in low:
        return "📍"
    if "quay lại" in low:
        return "↩"
    if "vòng xoay" in low:
        return "↻"
    if "phải" in low:
        return "→"
    if "trái" in low:
        return "←"
    return "↑"


def _build_next_step_and_speech(legs: list[dict], begin, end_label: str, total_min: int, fare: int | None) -> tuple[str, str, str, str]:
    """Tạo nội dung cho dải Vàng Chỉ Dẫn, kịch bản đọc giọng nói tiếng Việt và tin nhắn gửi người thân."""
    first_leg = legs[0]
    first_transit = next((l for l in legs if l["mode"] != "walk"), None)

    if first_leg["mode"] == "walk" and first_transit is not None:
        t_name = (
            "Metro số 1"
            if first_transit["mode"] == "metro"
            else f"xe buýt {first_transit.get('bus_ref') or first_transit['route_code']}"
        )
        m = first_leg.get("meters", round(distance(*first_leg["coordinates"])))
        wf_head = f"Bước tiếp theo: Đi bộ {m} m ra {first_leg['to_stop_name']}"
        wf_sub = f"Đón {t_name} dự kiến lúc {first_transit['board_at']:%H:%M} · hướng {first_transit.get('direction') or first_transit['to_stop_name']}."
    elif first_leg["mode"] == "walk":
        m = first_leg.get("meters", round(distance(*first_leg["coordinates"])))
        wf_head = f"Bước tiếp theo: Đi bộ thẳng {m} m đến {first_leg['to_stop_name']}"
        wf_sub = f"Thời gian ước tính {math.ceil(first_leg['planned_minutes'])} phút · Không cần đón xe."
    else:
        t_name = (
            "Metro số 1"
            if first_leg["mode"] == "metro"
            else f"xe buýt {first_leg.get('bus_ref') or first_leg['route_code']}"
        )
        wf_head = f"Bước tiếp theo: Đón {t_name} tại {first_leg['from_stop_name']} lúc {first_leg['board_at']:%H:%M}"
        wf_sub = f"Xuống tại {first_leg['to_stop_name']} · khoảng {len(first_leg['stop_codes']) - 1} điểm dừng."

    fare_spoken = "miễn phí 0 đồng" if fare == 0 else (f"vé ước tính {fare:,} đồng".replace(",", ".") if fare else "")
    leg_phrases = []
    for idx, l in enumerate(legs, start=1):
        if l["mode"] == "walk":
            m = l.get("meters", round(distance(*l["coordinates"])))
            leg_phrases.append(f"Chặng {idx}: đi bộ {m} mét từ {l['from_stop_name']} đến {l['to_stop_name']}.")
        elif l["mode"] == "metro":
            leg_phrases.append(
                f"Chặng {idx}: đi Metro số 1 từ {l['from_stop_name']} đến {l['to_stop_name']}, đón lúc {l['board_at']:%H:%M}."
            )
        else:
            ref = l.get("bus_ref") or l["route_code"]
            leg_phrases.append(
                f"Chặng {idx}: đi xe buýt tuyến {ref} từ {l['from_stop_name']} đến {l['to_stop_name']}, đón lúc {l['board_at']:%H:%M}."
            )

    speech_text = (
        f"Hành trình xuất phát lúc {begin:%H:%M}, dự kiến đến lúc {end_label}, tổng thời gian {total_min} phút"
        + (f", {fare_spoken}. " if fare_spoken else ". ")
        + " ".join(leg_phrases)
    )
    share_text = (
        f"🚌 Lộ trình Sài Gòn – Di Chuyển Xanh\n"
        f"⏰ {begin:%H:%M} → {end_label} ({total_min} phút)\n"
        f"📍 {legs[0]['from_stop_name']} → {legs[-1]['to_stop_name']}\n"
        + "\n".join(f"- {p}" for p in leg_phrases)
    )
    return wf_head, wf_sub, speech_text, share_text


def render_map_pin_bar(map_state: dict | None, key_prefix: str, on_pick_location) -> None:
    """Thanh tác vụ gọn một hàng dưới bản đồ để đặt vị trí vừa chấm làm Điểm đi hoặc Điểm đến."""
    if on_pick_location is None:
        return
    pin = (map_state or {}).get("last_clicked")
    if not pin:
        return
    lat_f = float(pin["lat"])
    lon_f = float(pin["lng"])
    friendly_label = describe_point(lat_f, lon_f)
    place_obj = {"label": friendly_label, "lat": lat_f, "lon": lon_f}
    with st.container(border=True):
        c_loc, c_start, c_end = st.columns([2.1, 1.35, 1.35], vertical_alignment="center")
        with c_loc:
            st.markdown(f"📍 **Đã chấm:** {friendly_label}")
        with c_start:
            st.button(
                "Đặt làm điểm đi",
                key=f"{key_prefix}_pin_start",
                on_click=on_pick_location,
                args=("addr_start", friendly_label, place_obj),
                width="stretch",
            )
        with c_end:
            st.button(
                "Đặt làm điểm đến",
                key=f"{key_prefix}_pin_end",
                on_click=on_pick_location,
                args=("addr_end", friendly_label, place_obj),
                width="stretch",
            )


def render_journey(option, stops=None, on_pick_location=None):
    legs = option["legs"]
    if not legs:
        st.info("Điểm đi và điểm đến trùng nhau.")
        return

    theme_mode = get_theme_mode()
    begin, end = legs[0]["start_at"], legs[-1]["end_at"]
    end_label = end.strftime("%H:%M" if begin.date() == end.date() else "%H:%M · %d/%m")
    total_min = math.ceil(option["minutes"])
    fare = option.get("fare_vnd")
    changes = option.get("transfers", 0)
    transit = any(l["mode"] != "walk" for l in legs)
    has_timetable_leg = any(l.get("scheduled_board_at") is not None for l in legs)

    change_label = (f"{changes} lần chuyển tuyến" if changes else "Đi thẳng") if transit else "Đi bộ thẳng"
    if fare == 0:
        fare_html = '<span class="sg-free-pill">✓ Miễn phí (0 đ)</span>'
    elif fare is not None:
        fare_html = f'<span class="sg-fare-hero">{fare:,} đ</span>'.replace(",", ".")
    else:
        fare_html = ""

    # Minh bạch nguồn dữ liệu giờ xe (theo spec trang 27)
    if transit:
        src_pill = (
            '<span class="sg-src-pill">📡 Giờ theo biểu đồ xuất bến</span>'
            if has_timetable_leg
            else '<span class="sg-src-pill est">🕒 Giờ ước tính theo khung chạy</span>'
        )
    else:
        src_pill = '<span class="sg-src-pill">🚶 Hoạt động 24/7</span>'

    chips = []
    for leg in legs:
        code = leg.get("bus_ref") or leg.get("route_code")
        if leg["mode"] == "walk":
            lbl = f'Đi bộ {math.ceil(leg["planned_minutes"])} phút'
        elif leg["mode"] == "metro":
            lbl = "Metro 1"
        else:
            ts = transit_style("bus", code, theme_mode)
            lbl = f"{ts['label']} {str(code).split('_')[0]}"
        chips.append(transit_badge_html(leg["mode"], code, text=lbl, theme_mode=theme_mode))

    st.markdown(
        f"""
        <div class="journey-head">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
                <div class="sg-eta-hero">{begin:%H:%M} → {end_label}</div>
                {src_pill}
            </div>
            <div class="sg-meta-row">
                <span><b>{total_min} phút</b></span>
                <span>·</span>
                <span>{escape(change_label)}</span>
                {('<span>·</span>' + fare_html) if fare_html else ''}
            </div>
            <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">{" <span style='font-weight:700;opacity:0.65'>›</span> ".join(chips)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Dải Vàng Chỉ Dẫn độc quyền cho bước hành động trọng tâm + thanh Đọc tiếng Việt & Gửi người thân
    wf_head, wf_sub, speech_text, share_text = _build_next_step_and_speech(legs, begin, end_label, total_min, fare)
    st.markdown(wayfinding_strip_html("⚡", wf_head, wf_sub, theme_mode), unsafe_allow_html=True)

    token = hashlib.sha1(repr([(l.get("shape"), l["coordinates"]) for l in legs]).encode()).hexdigest()[:12]
    render_voice_and_share_bar(speech_text, share_text, key_suffix=token, theme_mode=theme_mode)

    st.markdown("#### Bản đồ lộ trình")
    allow_pick = on_pick_location is not None
    map_state = st_folium(
        build_route_map(option, stops, theme_mode=theme_mode),
        width=None,
        height=435,
        returned_objects=["last_clicked"] if allow_pick else [],
        key=f"journey_{token}_{theme_mode}",
    )
    render_map_pin_bar(map_state, f"journey_{token}", on_pick_location)
    st.caption(
        "A Điểm đi · B Điểm đến · Nút vàng = điểm chuyển tuyến · "
        "Chạm nút 🎯 góc dưới phải bản đồ để bật GPS bám theo trực tiếp."
    )
    if any(l["mode"] == "walk" and not l.get("shape") and distance(*l["coordinates"]) >= 5 for l in legs):
        st.warning("Có đoạn chưa xác minh được lối đi bộ. Khoảng cách hiển thị theo đường thẳng, "
                   "thời gian chỉ ước tính. Mở chỉ đường Google Maps bên dưới để xem đường thực tế.")

    st.markdown("#### Hướng dẫn từng chặng")
    for leg in legs:
        mode = leg["mode"]
        code = leg.get("bus_ref") or leg.get("route_code")
        ts = transit_style(mode, code, theme_mode)
        color = ts["fill"]
        if mode == "walk":
            meters = leg.get("meters", round(distance(*leg["coordinates"])))
            title = f"Đi bộ · {meters} m" + (" đường thẳng" if not leg.get("shape") else "")
            badge_html = transit_badge_html("walk", None, text=f"Đi bộ {math.ceil(leg['planned_minutes'])} phút", theme_mode=theme_mode)
        elif mode == "metro":
            title = f"Metro số 1 · {len(leg['stop_codes']) - 1} điểm dừng"
            badge_html = transit_badge_html("metro", "M1", text="Metro 1", theme_mode=theme_mode)
        else:
            ref = str(code or "").split("_")[0]
            title = f"{ts['label']} {ref} · {len(leg['stop_codes']) - 1} điểm dừng"
            badge_html = transit_badge_html("bus", code, text=f"{ts['label']} {ref}", theme_mode=theme_mode)

        if mode == "walk":
            st.markdown(
                f"""
                <div class="sg-leg-card" style="border-left:5px solid {color}">
                    <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px">
                        <div>{badge_html}</div>
                        <div style="font-weight:700;font-variant-numeric:tabular-nums">{leg["start_at"]:%H:%M} · {escape(title)}</div>
                    </div>
                    <div style="margin-top:8px"><b>Điểm đầu:</b> {escape(leg["from_stop_name"])}</div>
                    <div style="margin-top:3px"><b>Điểm cuối:</b> {escape(leg["to_stop_name"])}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if meters < 5:
                st.caption("Bạn đã ở sát điểm đến của chặng này.")
            else:
                walk_steps = [s for s in (leg.get("directions") or []) if str(s).strip()]
                if walk_steps:
                    with st.expander(f"🧭 Xem {len(walk_steps)} bước đi bộ tham khảo", expanded=False):
                        for step in walk_steps:
                            st.markdown(f"**{_walk_step_icon(step)}** {escape(step)}")
                        st.caption("Chỉ dẫn tham khảo từ OpenStreetMap — mở Google Maps bên dưới để dẫn đường thực tế.")
                st.link_button("Mở chỉ đường đi bộ trên Google Maps ↗", navigation_url(*leg["coordinates"]))
        else:
            st.markdown(
                f"""
                <div class="sg-leg-card" style="border-left:5px solid {color}">
                    <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px">
                        <div>{badge_html}</div>
                        <div style="font-weight:700;font-variant-numeric:tabular-nums">{leg["start_at"]:%H:%M} · {math.ceil(leg["planned_minutes"])} phút</div>
                    </div>
                    <div style="font-weight:700;margin-top:8px">{escape(leg["from_stop_name"])} → {escape(leg["to_stop_name"])}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            first, last = leg["service_window"]
            direction = f" · Hướng {leg['direction']}" if leg.get("direction") else ""
            sched_txt = ""
            if leg.get("scheduled_board_at") is not None:
                sched_txt = f" · Biểu đồ giờ: {leg['scheduled_board_at']:%H:%M}"
            fare_txt = ""
            if leg.get("planned_fare_vnd") is not None:
                fare_txt = f" · Vé ~{int(leg['planned_fare_vnd']):,} đ".replace(",", ".")
            st.caption(
                f'Dự kiến lên xe {leg["board_at"]:%H:%M} · Chờ khoảng {leg["wait_minutes"]:.0f} phút'
                f'{direction} · Khung chạy {first}–{last}{fare_txt}{sched_txt}'
            )
            if len(leg["stop_names"]) > 2:
                with st.expander(f'Xem {len(leg["stop_names"]) - 2} điểm dừng trung gian'):
                    for name in leg["stop_names"][1:-1]:
                        st.text("• " + name)

    if transit:
        st.caption(
            "Lưu ý: Tuyến có lịch chạy cố định hiển thị giờ theo biểu đồ bến; tuyến còn lại ước tính theo khung giờ hoạt động."
        )
        with st.expander("ℹ️ Thông tin kỹ thuật & nguồn dữ liệu", expanded=False):
            st.caption(
                "Biểu đồ giờ xuất bến lấy từ `departures.csv`; thời gian các tuyến còn lại ước tính theo khung hoạt động "
                "(chưa kết nối GPS xe buýt trực tiếp)."
            )


def show_saved_route_popup_if_needed() -> None:
    """Hiển thị pop-up thông báo đang chờ (giữ tương thích lời gọi cũ)."""
    render_action_popup_if_needed()
