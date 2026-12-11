"""M08: Trang Chuyến của tôi — hành trình đã lưu, chuyến đang đi và CRUD nhật ký trên điện thoại."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any

import streamlit as st
import streamlit.components.v1 as components
from sqlalchemy import Engine

from src.db import DEFAULT_TZ, now_vn, to_vn_tz
from src.services.route_planner import list_routable_stops, lookup_network_routes
from src.ui.searchable_select import searchable_select
from src.services.trip_manager import (
    STATUS_LABELS,
    complete_trip,
    create_manual_trip,
    delete_saved_route,
    delete_trip,
    format_fare_display,
    get_active_trip,
    list_saved_routes,
    list_trips,
    start_trip,
    update_trip,
)


def _fmt_dt(dt: datetime | None) -> str:
    local = to_vn_tz(dt)
    return local.strftime("%d/%m/%Y %H:%M") if local else "—"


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

    # 1. KHỐI HÀNH ĐỘNG NHANH Ở ĐẦU MÀN HÌNH (mobile-first)
    active_trip = get_active_trip(engine, user_id)
    planned_trips = list_trips(engine, user_id, status="planned", include_legs=False, limit=5)

    if active_trip is not None:
        started_local = to_vn_tz(active_trip["started_at"])
        elapsed_min = (
            max(0.0, (now_vn() - started_local).total_seconds() / 60.0)
            if started_local
            else 0.0
        )
        st.markdown(
            f"""
            <div style="background:#FFF8E1;border-left:5px solid #F57C00;padding:14px 16px;border-radius:10px;margin-bottom:10px;">
                <div style="font-size:12px;font-weight:700;color:#E65100;">🟢 CHUYẾN ĐANG ĐI (#{active_trip['id']})</div>
                <div style="font-size:18px;font-weight:700;color:#212121;margin-top:2px;">{active_trip['route_label']}</div>
                <div style="font-size:13px;color:#5D4037;margin-top:4px;">
                    Bắt đầu lúc <b>{_fmt_dt(active_trip['started_at'])}</b> · Đã đi ~<b>{elapsed_min:.1f} phút</b>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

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

    elif planned_trips:
        next_trip = planned_trips[0]
        st.markdown(
            f"""
            <div style="background:#E3F2FD;border-left:5px solid #1565C0;padding:14px 16px;border-radius:10px;margin-bottom:10px;">
                <div style="font-size:12px;font-weight:700;color:#0D47A1;">📌 CHUYẾN DỰ KIẾN SẮP TỚI (#{next_trip['id']})</div>
                <div style="font-size:18px;font-weight:700;color:#212121;margin-top:2px;">{next_trip['route_label']}</div>
                <div style="font-size:13px;color:#1565C0;margin-top:4px;">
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

    # 2. CÁC TAB: LỊCH SỬ & LỌC | THÊM THỦ CÔNG | HÀNH TRÌNH ĐÃ LƯU
    tab_history, tab_manual, tab_saved = st.tabs(
        ["📜 Nhật ký chuyến", "➕ Thêm chuyến thủ công", "⭐ Hành trình đã lưu"]
    )

    with tab_history:
        all_routes = lookup_network_routes(engine)
        route_codes = ["all"] + [r["route_code"] for r in all_routes]

        f1, f2 = st.columns(2)
        with f1:
            status_filter = st.selectbox(
                "Trạng thái",
                ["all", "planned", "in_progress", "completed"],
                format_func=lambda s: "Tất cả trạng thái" if s == "all" else STATUS_LABELS[s],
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

        trip_list = list_trips(
            engine=engine,
            user_id=user_id,
            status=status_filter,
            route_code=route_filter,
            date_from=date_from if use_date_filter else None,
            date_to=date_to if use_date_filter else None,
            keyword=keyword or None,
        )

        st.caption(f"Tìm thấy **{len(trip_list)}** chuyến đi.")
        if not trip_list:
            st.info("Chưa có chuyến đi nào khớp bộ lọc.")

        for t in trip_list:
            badge = {"planned": "🕒", "in_progress": "🟢", "completed": "✅"}.get(t["status"], "•")
            src_tag = " · [Minh họa]" if t.get("data_source") == "demo_sample" else ""
            header = f"{badge} #{t['id']} · {t['route_label']} ({t['status_label']}){src_tag}"
            with st.expander(header, expanded=(t["status"] == "in_progress")):
                c_info1, c_info2 = st.columns(2)
                with c_info1:
                    st.write(f"**Điểm đi:** {t['origin_name']}")
                    st.write(f"**Điểm đến:** {t['dest_name']}")
                    st.write(f"**Tuyến chính:** `{t['primary_route_code'] or '—'}`")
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

                # Nút đổi trạng thái nhanh trên từng thẻ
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

                # Form chỉnh sửa tiền thực trả, phút chờ và ghi chú
                with st.form(f"edit_trip_{t['id']}"):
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
                            format_func=lambda x: "Đã ghi (gồm 0p)" if x == "recorded" else "Chưa ghi",
                            horizontal=True,
                            key=f"wmode_{t['id']}",
                        )
                        new_wait = st.number_input(
                            "Phút chờ xe",
                            min_value=0.0,
                            step=1.0,
                            value=float(t["wait_minutes"] or 0.0),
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
                    s_col, d_col = st.columns(2)
                    with s_col:
                        save_btn = st.form_submit_button("💾 Cập nhật", width="stretch")
                    with d_col:
                        del_btn = st.form_submit_button("🗑️ Xóa chuyến", width="stretch")

                    if save_btn:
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
                        st.rerun()
                    if del_btn:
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
