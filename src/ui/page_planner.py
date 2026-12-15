"""M05: Trang Lập hành trình và bản đồ ưu tiên điện thoại (ghép M04, M07, M09, M10)."""

from __future__ import annotations

import math
from datetime import date, datetime, time, timedelta
from typing import Any

import streamlit as st
from sqlalchemy import Engine, and_, func, select


from src.data_catalog import SAMPLE_DIR
from src.db import DEFAULT_TZ, now_vn, trips
from src.delay import DelayModel
from src.services.departure_advisor import advise_departure_from_db, classify_day_type
from src.services.route_planner import (
    compare_route_options,
    list_routable_stops,
)
from src.services.trip_manager import (
    create_planned_trip,
    format_fare_display,
    get_trip,
    list_saved_routes,
    save_favorite_route,
)
from src.ui.explain_chart import build_departure_explanation_figure
from src.services.service_hours import check_legs
from src.services.user_places import PLACE_CATEGORY_ICONS, list_favorite_places
from src.services.walking import distance
from src.ui.address_planner import render_address
from src.ui.itinerary import render_journey, render_ml_coaching_card
from src.ui.searchable_select import searchable_select
from src.ui.theme import get_tokens, push_action_popup, show_action_popup_now


@st.cache_resource
def _get_delay_model() -> DelayModel:
    return DelayModel(SAMPLE_DIR / "do_tre_xe_buyt_mo_phong.csv")


def _parse_hhmm(hhmm: str | None) -> time:
    if hhmm:
        try:
            parts = hhmm.split(":")
            return time(int(parts[0]), int(parts[1]))
        except Exception:
            pass
    return time(7, 30)


def _default_target_date(engine: Engine, user_id: int) -> tuple[date, bool]:
    """Nếu hôm nay là cuối tuần và user chỉ có lịch sử ngày thường, gợi ý Thứ Hai kế tiếp."""
    today = now_vn().date()
    if today.weekday() < 5:
        return today, False
    with engine.connect() as conn:
        weekend_cnt = conn.execute(
            select(func.count())
            .select_from(trips)
            .where(
                and_(
                    trips.c.user_id == user_id,
                    trips.c.status == "completed",
                    trips.c.day_type == "weekend",
                )
            )
        ).scalar_one()
        weekday_cnt = conn.execute(
            select(func.count())
            .select_from(trips)
            .where(
                and_(
                    trips.c.user_id == user_id,
                    trips.c.status == "completed",
                    trips.c.day_type == "weekday",
                )
            )
        ).scalar_one()
    if weekend_cnt == 0 and weekday_cnt > 0:
        next_monday = today + timedelta(days=7 - today.weekday())
        return next_monday, True
    return today, False


_LIVE_CLOCK_COMPONENT: Any = (
    st.components.v2.component(
        "saigon_live_clock",
        html='<div class="sg-live-clock"></div>',
        css="""
        .sg-live-clock {
            font-family: var(--lc-font, 'Be Vietnam Pro', sans-serif);
            font-size: var(--lc-size, 14px);
            color: var(--lc-color, #475569);
            font-variant-numeric: tabular-nums;
            line-height: 1.45;
            padding: 2px 0;
        }
        """,
        js="""
        export default function(component) {
            const { data, parentElement } = component;
            const el = parentElement.querySelector(".sg-live-clock");
            if (!el) return;
            const theme = data?.theme || {};
            Object.entries(theme).forEach(([k, v]) => el.style.setProperty(k, v));

            const fmt = new Intl.DateTimeFormat("en-GB", {
                timeZone: "Asia/Ho_Chi_Minh",
                hour: "2-digit",
                minute: "2-digit",
                second: "2-digit",
                hour12: false,
            });
            function tick() {
                el.textContent = "Hôm nay · " + fmt.format(new Date()) + " giờ TP.HCM";
            }
            tick();
            const timer = setInterval(tick, 1000);
            return () => clearInterval(timer);
        }
        """,
    )
    if (hasattr(st, "components") and hasattr(st.components, "v2"))
    else None
)


def _render_live_clock(now: datetime, suffix: str) -> None:
    if _LIVE_CLOCK_COMPONENT is not None:
        tk = get_tokens()
        _LIVE_CLOCK_COMPONENT(
            key=f"live_clock_{suffix}",
            data={
                "theme": {
                    "--lc-font": tk["font"],
                    "--lc-size": tk["scale"]["caption"]["size"],
                    "--lc-color": tk["colors"]["textMuted"],
                }
            },
            width="stretch",
        )
    else:
        st.caption(f"Hôm nay · {now:%H:%M:%S} giờ TP.HCM")


def _journey_time(clock, now, default_date, arrival, suffix):
    if clock == "Đi ngay":
        _render_live_clock(now, suffix)
        return now
    left, right = st.columns(2)
    coming = now + timedelta(minutes=30)
    if clock == "Đến trước":
        day = max(default_date, now.date() + timedelta(days=int(arrival <= now.time())))
        initial = arrival
    else:
        day, initial = coming.date(), coming.time()
    date_value = left.date_input("Ngày đi", value=day, min_value=now.date(), format="DD/MM/YYYY",
                                 key=f"day_{clock}_{suffix}")
    time_value = right.time_input(clock, value=initial, step=60, key=f"hour_{clock}_{suffix}")
    moment = datetime.combine(date_value, time_value, tzinfo=DEFAULT_TZ)
    if moment < now:
        st.warning("Thời điểm đã qua. Hãy chọn lại giờ hoặc ngày đi.")
        return None
    return moment


def _go_to_my_trips() -> None:
    st.session_state["nav_page"] = "my_trips"


def _nearest_stop_code(lat: float, lon: float, stops_list: list[dict[str, Any]]) -> str | None:
    best_code = None
    best_dist = float("inf")
    for s in stops_list:
        if s.get("lat") is None or s.get("lon") is None:
            continue
        d = distance((lat, lon), (float(s["lat"]), float(s["lon"])))
        if d < best_dist:
            best_dist = d
            best_code = s["stop_code"]
    return best_code


def render_planner_page(engine: Engine, current_user: dict[str, Any]) -> None:
    """Trang Lập hành trình — bố cục một cột ưu tiên điện thoại."""
    now = now_vn().replace(second=0, microsecond=0)
    if "planner_source_override" in st.session_state:
        st.session_state["planner_source_mode"] = st.session_state.pop("planner_source_override")
    st.session_state.setdefault("planner_source_mode", "Địa chỉ")
    source = st.segmented_control(
        "Tìm theo",
        ["Địa chỉ", "Ga và trạm quen thuộc"],
        selection_mode="single",
        label_visibility="collapsed",
        key="planner_source_mode",
    )
    clock = st.radio("Thời gian", ("Đi ngay", "Xuất phát lúc", "Đến trước"), horizontal=True,
                     label_visibility="collapsed", key="planner_clock")
    backwards = clock == "Đến trước"
    if source != "Ga và trạm quen thuộc":
        moment = _journey_time(clock, now, now.date(), time(7, 30), "address")
        if moment is not None:
            render_address(engine, current_user, moment, backwards, clock, now)
        return

    stops_list = list_routable_stops(engine)
    if not stops_list:
        st.warning("Chưa có dữ liệu mạng lưới trong cơ sở dữ liệu. Hãy chạy lệnh nhập dữ liệu M03 trước.")
        return

    stop_codes = [s["stop_code"] for s in stops_list]
    stop_labels = {
        s["stop_code"]: f"{'🚇' if s['mode'] == 'metro' else '🚌'} {s['stop_name']} ({s['stop_code']})"
        for s in stops_list
    }

    st.caption("Các tuyến mẫu kết nối Metro 1 · Muốn tìm thêm tuyến buýt, chọn Địa chỉ.")
    # 1. Chọn nhanh từ Hành trình quen thuộc (saved_routes)
    saved_list = list_saved_routes(engine, current_user["id"])
    saved_route_id: int | None = None
    picked_fav: dict[str, Any] | None = None
    default_origin = "B153_BINH_AN_DI" if "B153_BINH_AN_DI" in stop_codes else stop_codes[0]
    default_dest = "M1-01" if "M1-01" in stop_codes else stop_codes[-1]
    default_arrival = time(7, 30)
    default_payment = "cashless"
    default_criterion = "time"

    if saved_list:
        fav_options = {"— Tự chọn trạm —": None}
        quick_saved_id = st.session_state.pop("planner_quick_saved_id", None)
        for sr in saved_list:
            opt_lbl = f"⭐ {sr['label']} ({sr['origin_name']} → {sr['dest_name']})"
            fav_options[opt_lbl] = sr
            if quick_saved_id is not None and int(sr["id"]) == int(quick_saved_id):
                st.session_state["planner_picked_fav_key"] = opt_lbl
        picked_fav_key = st.selectbox("Hành trình quen thuộc", list(fav_options.keys()), key="planner_picked_fav_key")
        picked_fav = fav_options[picked_fav_key]
        if picked_fav is not None:
            saved_route_id = int(picked_fav["id"])
            if picked_fav["origin_stop_code"] in stop_codes:
                default_origin = picked_fav["origin_stop_code"]
            if picked_fav["dest_stop_code"] in stop_codes:
                default_dest = picked_fav["dest_stop_code"]
            default_arrival = _parse_hhmm(picked_fav.get("default_arrival_time"))
            default_payment = picked_fav.get("payment_method") or "cashless"
            default_criterion = picked_fav.get("preferred_criterion") or "time"

    # 2. Form chọn điểm đi, điểm đến, ngày/giờ cần có mặt, chế độ
    fav_scope = str(saved_route_id or "custom")
    o_key = f"planner_origin_{fav_scope}"
    d_key = f"planner_dest_{fav_scope}"

    # Liên thông Địa điểm quen thuộc (favorite_places) sang trạm gần nhất trong chế độ Ga & trạm
    fav_places = [
        fp for fp in list_favorite_places(engine, int(current_user["id"]))
        if fp.get("lat") is not None and fp.get("lon") is not None
    ]
    if fav_places:
        with st.expander(f"📍 Chọn nhanh từ địa điểm quen đã lưu ({len(fav_places)})", expanded=False):
            for fp in fav_places:
                near_code = _nearest_stop_code(float(fp["lat"]), float(fp["lon"]), stops_list)
                if not near_code or near_code not in stop_labels:
                    continue
                icon = PLACE_CATEGORY_ICONS.get(fp.get("category", "other"), "📍")
                c_fp, c_b1, c_b2 = st.columns([3, 1.3, 1.3], vertical_alignment="center")
                with c_fp:
                    st.caption(f"{icon} **{fp['label']}** → gần *{stop_labels[near_code]}*")
                with c_b1:
                    if st.button("Đặt điểm đi", key=f"pl_fp_o_{fp['id']}_{fav_scope}", width="stretch"):
                        st.session_state[o_key] = near_code
                        st.rerun()
                with c_b2:
                    if st.button("Đặt điểm đến", key=f"pl_fp_d_{fp['id']}_{fav_scope}", width="stretch"):
                        st.session_state[d_key] = near_code
                        st.rerun()

    def _swap_stops() -> None:
        o_val = st.session_state.get(o_key)
        d_val = st.session_state.get(d_key)
        if o_val is not None and d_val is not None:
            st.session_state[o_key], st.session_state[d_key] = d_val, o_val

    sc1, sc2, sc3 = st.columns([5, 5, 1.6], vertical_alignment="bottom")
    with sc1:
        origin_code = searchable_select(
            "Điểm đi",
            options=stop_codes,
            index=stop_codes.index(default_origin),
            format_func=lambda c: stop_labels[c],
            key=o_key,
        )
    with sc2:
        dest_code = searchable_select(
            "Điểm đến",
            options=stop_codes,
            index=stop_codes.index(default_dest),
            format_func=lambda c: stop_labels[c],
            key=d_key,
        )
    with sc3:
        st.button("⇅ Đảo", on_click=_swap_stops, help="Đảo chiều điểm đi và điểm đến", width="stretch")

    default_date, _ = _default_target_date(engine, int(current_user["id"]))
    moment = _journey_time(clock, now, default_date, default_arrival, fav_scope)
    if moment is None:
        return
    if origin_code == dest_code:
        st.info("Hãy chọn điểm đến khác điểm đi.")
        return
    travel_mode_choice = "normal"
    if backwards:
        travel_mode_choice = st.radio(
            "Chế độ gợi ý giờ xuất phát", options=["normal", "exam"],
            format_func=lambda m: "Ngày thường" if m == "normal" else "Đi sớm cho chắc (khám bệnh / hẹn quan trọng)",
            horizontal=True,
        )

    with st.expander("Vé và tuỳ chọn nâng cao"):
        payment_method = st.radio(
            "Hình thức thanh toán vé Metro",
            options=["cashless", "cash"],
            index=0 if default_payment == "cashless" else 1,
            format_func=lambda p: "Không tiền mặt (giảm 1.000đ)" if p == "cashless" else "Tiền mặt",
            horizontal=True,
        )
        include_demo_samples = st.checkbox(
            "Tính gợi ý gồm cả dữ liệu mẫu minh họa (nếu chưa đủ nhật ký thực tế)",
            value=True,
        )
        relax_time_window = st.checkbox(
            "Mở rộng sang mọi khung giờ nếu khung giờ chọn chưa có mẫu",
            value=True,
        )
        use_bayes_delay = st.checkbox(
            "Dự phòng thêm nếu xe buýt có thể trễ (dữ liệu mô phỏng)",
            value=False,
        )
        period = "morning_peak"
        weather = "rain"
        if use_bayes_delay:
            st.caption("⚠️ Số liệu mô phỏng tham khảo (không phải dữ liệu trực tiếp từ xe buýt).")
            c1, c2 = st.columns(2)
            with c1:
                period = st.selectbox(
                    "Khung giờ mô phỏng",
                    ["morning_peak", "off_peak", "evening_peak"],
                    format_func=lambda x: {
                        "morning_peak": "Sáng cao điểm",
                        "off_peak": "Giữa ngày",
                        "evening_peak": "Chiều cao điểm",
                    }[x],
                )
            with c2:
                weather = st.selectbox(
                    "Thời tiết mô phỏng",
                    ["dry", "rain", "heavy_rain"],
                    format_func=lambda x: {"dry": "Nắng ráo", "rain": "Mưa", "heavy_rain": "Mưa lớn"}[x],
                )

    delay_model = _get_delay_model() if use_bayes_delay else None
    result = compare_route_options(
        engine=engine,
        start_stop=origin_code,
        goal_stop=dest_code,
        payment_method=payment_method,
        use_astar_for_time=True,
        delay_model=delay_model,
        period=period,
        weather=weather,
    )

    for w in result.get("warnings", []):
        st.warning(w)

    if result.get("error"):
        st.error(result["error"])
        return

    options, issues = [], []
    for opt in result["options"]:
        if backwards:
            advice = advise_departure_from_db(
                engine=engine, user_id=current_user["id"], target_arrival=moment,
                graph_estimated_minutes=opt["minutes"], travel_mode=travel_mode_choice,
                route_signature=opt["route_signature"], origin_stop_code=origin_code,
                dest_stop_code=dest_code, include_demo_samples=include_demo_samples,
                relax_time_window_if_empty=relax_time_window,
            )
            departure = advice["recommended_departure_at"]
            if departure < now:
                issues.append("Đã qua giờ cần xuất phát để đến kịp. Hãy chọn giờ đến muộn hơn.")
                continue
            opt["advice"] = advice
        else:
            departure = moment
        reason = check_legs(opt["legs"], departure)
        if reason:
            issues.append(reason)
        else:
            options.append(opt)
    if not options:
        st.warning("Không có hành trình phù hợp vào thời điểm này.")
        for reason in dict.fromkeys(issues):
            st.write(reason)
        st.caption("Chọn Xuất phát lúc để xem hành trình vào sáng hôm sau.")
        return

    # Chọn phương án nếu có nhiều hơn 1 phương án khác nhau
    if len(options) == 1:
        selected_opt = options[0]
    else:
        default_opt_idx = next(
            (i for i, opt in enumerate(options) if default_criterion in opt["criteria"]),
            0,
        )
        opt_idx = st.radio(
            "So sánh phương án tối ưu",
            options=list(range(len(options))),
            index=default_opt_idx,
            key=f"planner_opt_{fav_scope}_{origin_code}_{dest_code}_{payment_method}",
            format_func=lambda i: (
                f"{options[i]['merged_label']} — "
                f"{math.ceil(options[i]['minutes'])} phút | "
                f"{format_fare_display(options[i]['fare_vnd'])} | "
                f"{options[i]['transfers']} lần chuyển"
            ),
        )
        selected_opt = options[opt_idx]

    departure = selected_opt["legs"][0]["start_at"]
    target_dt = moment if backwards else selected_opt["legs"][-1]["end_at"]
    target_time = target_dt.time()
    if backwards:
        advice = selected_opt["advice"]
        render_ml_coaching_card(
            engine,
            int(current_user["id"]),
            advice,
            target_dt,
            selected_opt.get("route_signature") or selected_opt.get("primary_route_code"),
            include_demo_samples=include_demo_samples,
        )
        if selected_opt["legs"][-1]["end_at"] > target_dt:
            st.warning("Thời gian trên bản đồ dài hơn ước tính từ nhật ký. Hãy dự phòng thêm.")
    render_journey(selected_opt, result["stop_map"])
    if use_bayes_delay:
        st.caption("Đã cộng thời gian trễ mô phỏng vào thời lượng dự kiến.")

    # Nút hành động chính: Lưu chuyến dự kiến (M07)
    btn_col1, btn_col2 = st.columns(2)
    with btn_col1:
        if st.button("💾 Lưu chuyến dự kiến", type="primary", width="stretch"):
            matches_saved = (
                picked_fav is not None
                and origin_code == picked_fav.get("origin_stop_code")
                and dest_code == picked_fav.get("dest_stop_code")
            )
            created_trip = create_planned_trip(
                engine=engine,
                user_id=current_user["id"],
                option=selected_opt,
                origin_stop_code=origin_code,
                origin_name=result["start_name"],
                dest_stop_code=dest_code,
                dest_name=result["goal_name"],
                travel_mode=travel_mode_choice,
                day_type=classify_day_type(target_dt),
                target_arrival_at=target_dt,
                recommended_departure_at=departure,
                saved_route_id=saved_route_id if matches_saved else None,
                notes=f"Lưu từ Lập hành trình ({selected_opt['merged_label']})",
                data_source="real",
                deduplicate=True,
            )
            if created_trip.get("already_existed"):
                push_action_popup(
                    "info",
                    f"Chuyến dự kiến #{created_trip['id']} đã được lưu trước đó — mở mục 'Chuyến của tôi' để bấm Bắt đầu chuyến.",
                    title="ℹ️ Chuyến đã lưu trước đó",
                    nav_page="my_trips",
                    nav_label="🚌 Mở Chuyến của tôi",
                )
            else:
                push_action_popup(
                    "success",
                    f"Đã lưu chuyến #{created_trip['id']} vào Chuyến của tôi! Mở mục 'Chuyến của tôi' để bấm Bắt đầu chuyến khi xuất phát.",
                    title="💾 Đã lưu chuyến dự kiến",
                    nav_page="my_trips",
                    nav_label="🚌 Mở Chuyến của tôi",
                )
            st.session_state["planner_last_saved_id"] = created_trip["id"]
            st.rerun()
        last_saved_id = st.session_state.get("planner_last_saved_id")
        if last_saved_id:
            live_trip = get_trip(engine, int(current_user["id"]), int(last_saved_id))
            if live_trip is not None and live_trip.get("status") == "planned":
                st.button(
                    "🚌 Mở Chuyến của tôi để bấm Bắt đầu",
                    key="planner_open_mytrips",
                    on_click=_go_to_my_trips,
                    width="stretch",
                )
            else:
                st.session_state.pop("planner_last_saved_id", None)
    with btn_col2:
        with st.popover("⭐ Lưu hành trình quen thuộc", width="stretch"):
            default_fav_label = f"{result['start_name']} → {result['goal_name']}"
            fav_label = st.text_input(
                "Đặt tên (vd: Nhà → Trường)",
                value=default_fav_label,
                key=f"fav_label_input_{origin_code}_{dest_code}",
            )
            if st.button("Xác nhận lưu", key="btn_save_fav_confirm", width="stretch"):
                try:
                    saved_fav = save_favorite_route(
                        engine=engine,
                        user_id=current_user["id"],
                        label=fav_label,
                        origin_stop_code=origin_code,
                        dest_stop_code=dest_code,
                        preferred_criterion=selected_opt["criteria"][0],
                        payment_method=payment_method,
                        default_arrival_time=target_time.strftime("%H:%M"),
                        route_signature=selected_opt["route_signature"],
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

    if backwards:
        with st.expander("Vì sao chọn giờ này?"):
            st.caption(advice["basis_label"])
            st.caption(f"{advice['real_sample_count']} nhật ký thực tế · {advice['demo_sample_count']} chuyến minh họa")
            st.plotly_chart(build_departure_explanation_figure(advice), width="stretch",
                            config={"displayModeBar": False})
