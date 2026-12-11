"""M05: Trang Lập hành trình và bản đồ ưu tiên điện thoại (ghép M04, M07, M09, M10)."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

import streamlit as st
from sqlalchemy import Engine, and_, func, select
from streamlit_folium import st_folium

from src.data_catalog import SAMPLE_DIR
from src.db import DEFAULT_TZ, now_vn, trips
from src.delay import DelayModel
from src.services.departure_advisor import advise_departure_from_db, classify_day_type
from src.services.route_planner import (
    MODE_LABELS,
    compare_route_options,
    list_routable_stops,
)
from src.services.trip_manager import (
    create_planned_trip,
    format_fare_display,
    list_saved_routes,
    save_favorite_route,
)
from src.ui.explain_chart import build_departure_explanation_figure
from src.ui.map_view import build_route_map
from src.ui.searchable_select import searchable_select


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


def render_planner_page(engine: Engine, current_user: dict[str, Any]) -> None:
    """Trang Lập hành trình — bố cục một cột ưu tiên điện thoại."""
    st.subheader("🧭 Lập hành trình — Đi học đúng giờ")

    planner_flash = st.session_state.pop("planner_flash", None)
    if planner_flash:
        lvl, msg = planner_flash
        if lvl == "success":
            st.success(msg)
        else:
            st.info(msg)

    stops_list = list_routable_stops(engine)
    if not stops_list:
        st.warning("Chưa có dữ liệu mạng lưới trong cơ sở dữ liệu. Hãy chạy lệnh nhập dữ liệu M03 trước.")
        return

    stop_codes = [s["stop_code"] for s in stops_list]
    stop_labels = {
        s["stop_code"]: f"{'🚇' if s['mode'] == 'metro' else '🚌'} {s['stop_name']} ({s['stop_code']})"
        for s in stops_list
    }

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
        for sr in saved_list:
            fav_options[f"⭐ {sr['label']} ({sr['origin_name']} → {sr['dest_name']})"] = sr
        picked_fav_key = st.selectbox("Hành trình quen thuộc", list(fav_options.keys()))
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
    origin_code = searchable_select(
        "Điểm đi",
        options=stop_codes,
        index=stop_codes.index(default_origin),
        format_func=lambda c: stop_labels[c],
        key=f"planner_origin_{fav_scope}",
    )
    dest_code = searchable_select(
        "Điểm đến",
        options=stop_codes,
        index=stop_codes.index(default_dest),
        format_func=lambda c: stop_labels[c],
        key=f"planner_dest_{fav_scope}",
    )

    default_date, shifted_to_weekday = _default_target_date(engine, int(current_user["id"]))
    col_d, col_t = st.columns(2)
    with col_d:
        target_date = st.date_input("Ngày đi", value=default_date)
    with col_t:
        target_time = st.time_input("Giờ cần có mặt", value=default_arrival)
    if shifted_to_weekday and target_date == default_date:
        st.caption(
            f"📅 Hôm nay là cuối tuần và bạn chưa có mẫu cuối tuần — đang chọn sẵn ngày thường kế tiếp ({default_date.strftime('%d/%m/%Y')})."
        )

    travel_mode_choice = st.radio(
        "Chế độ gợi ý giờ xuất phát",
        options=["normal", "exam"],
        format_func=lambda m: "🌤️ Ngày thường (Trung vị)" if m == "normal" else "📝 Hôm nay đi thi (Dự phòng P90)",
        horizontal=True,
    )

    with st.expander("⚙️ Tùy chọn vé & mô phỏng trễ xe buýt"):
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
            "Bật ước tính độ trễ xe buýt Naive Bayes (Dữ liệu mô phỏng)",
            value=False,
        )
        period = "morning_peak"
        weather = "rain"
        if use_bayes_delay:
            st.caption("⚠️ Nhãn: **Dữ liệu mô phỏng** (tập `do_tre_xe_buyt_mo_phong.csv`, không phải log thực tế).")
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

    options = result["options"]
    if not options:
        st.error("Không có phương án nào khả dụng.")
        return

    # Chọn phương án nếu có nhiều hơn 1 phương án khác nhau
    if len(options) == 1:
        selected_opt = options[0]
        st.caption(f"Phương án tối ưu ({selected_opt['merged_label']} · thuật toán {selected_opt['algorithm'].upper()})")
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
                f"{options[i]['minutes']:.1f} phút | "
                f"{format_fare_display(options[i]['fare_vnd'])} | "
                f"{options[i]['transfers']} lần chuyển"
            ),
        )
        selected_opt = options[opt_idx]

    # 3. Tính gợi ý giờ xuất phát từ M09
    target_dt = datetime.combine(target_date, target_time, tzinfo=DEFAULT_TZ)
    advice = advise_departure_from_db(
        engine=engine,
        user_id=current_user["id"],
        target_arrival=target_dt,
        graph_estimated_minutes=selected_opt["minutes"],
        travel_mode=travel_mode_choice,
        route_signature=selected_opt["route_signature"],
        origin_stop_code=origin_code,
        dest_stop_code=dest_code,
        include_demo_samples=include_demo_samples,
        relax_time_window_if_empty=relax_time_window,
    )

    # 4. THẺ GIỜ XUẤT PHÁT & NÚT HÀNH ĐỘNG CHÍNH (đặt TRƯỚC bản đồ trên điện thoại)
    day_note = (
        f" (lùi sang ngày {advice['recommended_departure_date_str']})"
        if advice["crossed_previous_day"]
        else ""
    )
    st.markdown(
        f"""
        <div style="background:#E8F5E9;border-left:5px solid #2E7D32;padding:14px 16px;border-radius:10px;margin:8px 0 12px 0;">
            <div style="font-size:13px;color:#1B5E20;font-weight:600;">
                GỢI Ý GIỜ XUẤT PHÁT ({advice['travel_mode_label'].upper()})
            </div>
            <div style="font-size:32px;font-weight:800;color:#1B5E20;line-height:1.2;">
                {advice['recommended_departure_str']}<span style="font-size:14px;font-weight:500;">{day_note}</span>
            </div>
            <div style="font-size:13px;color:#2E7D32;margin-top:4px;">
                Để kịp có mặt lúc <b>{advice['target_arrival_str']}</b> · Áp dụng <b>{advice['chosen_minutes']:.1f} phút</b>
                ({advice['metric_name']}, n={advice['sample_count']})
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if use_bayes_delay:
        st.info("ℹ️ Thời lượng đồ thị đang cộng thêm độ trễ dự kiến từ Naive Bayes (**Dữ liệu mô phỏng**).")

    m1, m2, m3 = st.columns(3)
    m1.metric("Ước tính đồ thị", f"{selected_opt['minutes']:.1f} phút")
    m2.metric("Tiền vé dự kiến", format_fare_display(selected_opt["fare_vnd"]))
    m3.metric("Chuyển tuyến", f"{selected_opt['transfers']} lần")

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
                recommended_departure_at=advice["recommended_departure_at"],
                saved_route_id=saved_route_id if matches_saved else None,
                notes=f"Lưu từ Lập hành trình ({selected_opt['merged_label']})",
                data_source="real",
                deduplicate=True,
            )
            if created_trip.get("already_existed"):
                st.info(
                    f"Chuyến dự kiến #{created_trip['id']} đã được lưu trước đó — "
                    "mở tab 'Chuyến của tôi' để bấm Bắt đầu chuyến."
                )
            else:
                st.success(
                    f"Đã lưu chuyến #{created_trip['id']} vào Chuyến của tôi! "
                    "Vào mục 'Chuyến của tôi' để bấm Bắt đầu chuyến khi xuất phát."
                )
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
                    save_favorite_route(
                        engine=engine,
                        user_id=current_user["id"],
                        label=fav_label,
                        origin_stop_code=origin_code,
                        dest_stop_code=dest_code,
                        preferred_criterion=selected_opt["criteria"][0],
                        payment_method=payment_method,
                        default_arrival_time=target_time.strftime("%H:%M"),
                        route_signature=selected_opt["route_signature"],
                    )
                    st.session_state["planner_flash"] = (
                        "success",
                        f"Đã lưu hành trình quen thuộc '{fav_label}'!",
                    )
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))

    # 5. Mục "Vì sao chọn giờ này?" (M10 Plotly — dùng CÙNG dict advice từ M09)
    with st.expander("📊 Vì sao chọn giờ này?", expanded=True):
        st.caption(advice["basis_label"])
        if advice.get("demo_sample_count", 0) > 0:
            st.caption(
                f"Nguồn quan sát: {advice['real_sample_count']} nhật ký thực tế, "
                f"{advice['demo_sample_count']} chuyến dữ liệu minh họa."
            )
        fig = build_departure_explanation_figure(advice)
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    # 6. Danh sách từng chặng (xem nhanh trên màn hình nhỏ)
    st.markdown("#### 📋 Chi tiết từng chặng")
    for leg in selected_opt["legs"]:
        icon = {"metro": "🚇", "bus": "🚌", "walk": "🚶"}.get(leg["mode"], "➡️")
        route_badge = f" · Tuyến `{leg['route_code']}`" if leg.get("route_code") else ""
        wait_txt = f" (chờ {leg['wait_minutes']:.1f}p + chạy {leg['travel_minutes']:.1f}p)" if leg["wait_minutes"] > 0 else ""
        fare_txt = format_fare_display(leg.get("planned_fare_vnd"))
        st.markdown(
            f"**{leg['leg_order']}. {icon} {MODE_LABELS.get(leg['mode'], leg['mode'])}{route_badge}**  \n"
            f"{leg['from_stop_name']} → {leg['to_stop_name']}  \n"
            f"⏱️ {leg['planned_minutes']:.1f} phút{wait_txt} · 💳 {fare_txt}"
        )

    # 7. Bản đồ Folium (đặt sau giờ xuất phát, nút lưu và danh sách chặng)
    st.markdown("#### 🗺️ Bản đồ lộ trình")
    st.caption(
        "🔵 Metro số 1 · 🟢 Xe buýt · 🟠 Đi bộ. Nét liền theo hình học OpenStreetMap. "
        "Nét đứt nối trạm để minh họa khi chưa khớp đường chạy hoặc lối đi bộ."
    )
    fmap = build_route_map(selected_opt, stop_map=result["stop_map"])
    st_folium(
        fmap,
        width=None,
        height=360,
        returned_objects=[],
        key=f"planner_map_{fav_scope}_{origin_code}_{dest_code}_{payment_method}_{selected_opt['route_signature']}",
    )
