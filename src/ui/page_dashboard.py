"""M11: Trang Dashboard thống kê Đồng Xanh Minh Bạch — KPI phân màu, lưới biểu đồ đóng khung & ML."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from html import escape
from typing import Any

import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import Engine

from src.db import DEFAULT_TZ, first_valid_vn_dt, now_vn
from src.services.dashboard_stats import (
    compute_dashboard_metrics,
    list_user_route_codes,
    load_user_trips_df,
)
from src.services.departure_advisor import compute_departure_advice_from_df
from src.services.ml_predictor import evaluate_duration_regression
from src.ui.explain_chart import build_departure_explanation_figure
from src.ui.theme import get_theme_mode, get_tokens, plotly_theme_layout


def _enable_demo_stats_view() -> None:
    st.session_state["dash_source_filter"] = "all"


def _card_header_html(title: str, subtitle: str = "", pill: str = "", pill_variant: str = "") -> str:
    pill_cls = f"sg-dash-pill {pill_variant}".strip()
    pill_html = f'<span class="{pill_cls}">{escape(pill)}</span>' if pill else ""
    sub_html = f'<div class="sg-dash-card-sub">{escape(subtitle)}</div>' if subtitle else ""
    return (
        '<div class="sg-dash-card-head">'
        f'<div><div class="sg-dash-card-title">{escape(title)}</div>{sub_html}</div>'
        f"{pill_html}"
        "</div>"
    )


def render_dashboard_page(engine: Engine, current_user: dict[str, Any]) -> None:
    """Trang Thống kê: Bộ lọc gọn, 4 thẻ KPI phân màu, lưới biểu đồ đóng khung & kiểm chứng ML."""
    user_id = int(current_user["id"])

    df_all = load_user_trips_df(engine, user_id)
    if df_all.empty:
        st.markdown(
            _card_header_html(
                "📊 Thống kê di chuyển",
                "Tổng hợp chi phí, thời lượng, tỷ lệ đúng giờ và độ chính xác mô hình học máy.",
                pill="Chưa có dữ liệu",
                pill_variant="is-gold",
            ),
            unsafe_allow_html=True,
        )
        st.info("Bạn chưa có dữ liệu chuyến đi nào. Hãy lưu và hoàn tất chuyến ở mục Lập hành trình hoặc Chuyến của tôi.")
        return

    route_options = ["all"] + list_user_route_codes(df_all)
    label_options = ["all"] + sorted(df_all["route_label"].dropna().unique().tolist())

    # 1. KHỐI TIÊU ĐỀ & BỘ LỌC 1 HÀNG GỌN GÀNG (mặc định chỉ tính nhật ký thực tế)
    with st.container(border=True):
        st.markdown(
            _card_header_html(
                "📊 Thống kê di chuyển",
                "Phân tích chi phí, tỷ lệ đúng giờ và hiệu quả từng tuyến từ nhật ký của bạn.",
                pill=f"{len(df_all)} bản ghi nhật ký",
            ),
            unsafe_allow_html=True,
        )
        f1, f2, f3 = st.columns(3)
        with f1:
            route_filter = st.selectbox(
                "Tuyến",
                route_options,
                format_func=lambda x: "Tất cả tuyến" if x == "all" else x,
            )
        with f2:
            label_filter = st.selectbox(
                "Hành trình",
                label_options,
                format_func=lambda x: "Tất cả hành trình" if x == "all" else x,
            )
        with f3:
            source_filter = st.selectbox(
                "Nguồn nhật ký",
                ["real", "all", "demo_sample"],
                format_func=lambda x: {
                    "real": "Chỉ nhật ký của tôi (Thực tế)",
                    "all": "Tất cả (Thực tế + Dữ liệu mẫu)",
                    "demo_sample": "Chỉ xem dữ liệu mẫu minh họa",
                }[x],
                key="dash_source_filter",
            )

        use_date = st.checkbox("Lọc theo khoảng ngày", value=False)
        date_from = None
        date_to = None
        if use_date:
            d_col1, d_col2 = st.columns(2)
            with d_col1:
                date_from = st.date_input("Từ ngày", value=now_vn().date() - timedelta(days=30), format="DD/MM/YYYY")
            with d_col2:
                date_to = st.date_input("Đến ngày", value=now_vn().date(), format="DD/MM/YYYY")

    df_filtered = load_user_trips_df(
        engine=engine,
        user_id=user_id,
        date_from=date_from if use_date else None,
        date_to=date_to if use_date else None,
        route_code=route_filter,
        route_label=label_filter,
        data_source=source_filter,
    )
    if df_filtered.empty and source_filter == "real" and (df_all["data_source"] == "demo_sample").any():
        st.info("Bạn chưa có chuyến đi thực tế nào. Bật dữ liệu mẫu bên dưới nếu muốn xem thử biểu đồ minh họa.")
        st.button("👁️ Xem thử với dữ liệu mẫu minh họa", on_click=_enable_demo_stats_view, width="stretch")

    metrics = compute_dashboard_metrics(df_filtered)

    # Chuẩn bị chuỗi hiển thị sắc nét cho 4 thẻ KPI hàng đầu
    month_lbl = f"Tháng {metrics['current_month_label']}" if metrics["current_month_label"] else "Trong kỳ"
    month_min = metrics["current_month_minutes"]
    month_time_str = (
        f"{month_min / 60:.1f} giờ ({round(month_min)} phút)"
        if month_min >= 60
        else f"{round(month_min)} phút"
    )
    avg_delta_str = f"{round(metrics['avg_delta_minutes']):+d} phút" if metrics["avg_delta_minutes"] is not None else "—"
    total_fare_str = f"{metrics['total_actual_fare_vnd']:,} đ".replace(",", ".")
    avg_daily_str = (
        f"TB {metrics['avg_daily_fare_vnd']:,} đ/ngày".replace(",", ".")
        if metrics["avg_daily_fare_vnd"] is not None
        else "Chưa có ngày ghi vé"
    )
    if metrics["zero_fare_count"] > 0:
        fare_sub = f"{avg_daily_str} · {metrics['zero_fare_count']} vé 0 đ"
    else:
        fare_sub = avg_daily_str

    on_time_str = f"{round(metrics['on_time_rate_pct'])}%" if metrics["on_time_rate_pct"] is not None else "—"
    on_time_sub = (
        f"{metrics['on_time_count']}/{metrics['evaluated_punctuality_count']} chuyến kịp giờ"
        if metrics["evaluated_punctuality_count"] > 0
        else "Chưa đủ chuyến đánh giá"
    )
    med_str = f"{round(metrics['median_actual_minutes'])} phút" if metrics["median_actual_minutes"] is not None else "—"

    # 2. HÀNG 4 THẺ KPI PHÂN MÀU NGỮ NGHĨA (Xanh Đồng Lúa · Xanh Đạt Chuẩn · Xanh Tin Cậy · Cam Đất)
    with st.container(key="sg_dash_kpis"):
        k1, k2, k3, k4 = st.columns(4)
        k1.metric(
            "Chuyến đã hoàn tất",
            f"{metrics['completed_count']} / {metrics['total_records']}",
            delta=f"{month_lbl}: {month_time_str}",
            delta_color="off",
        )
        k2.metric(
            "Tỷ lệ đến đúng giờ",
            on_time_str,
            delta=on_time_sub,
            delta_color="off",
            help=f"{metrics['on_time_count']}/{metrics['evaluated_punctuality_count']} chuyến đến kịp giờ hẹn hoặc không trễ quá 3 phút so với dự kiến.",
        )
        k3.metric(
            "Thời lượng phổ biến",
            med_str,
            delta=f"Chênh lệch TB: {avg_delta_str}",
            delta_color="off",
        )
        k4.metric(
            "Tổng chi phí đã ghi",
            total_fare_str,
            delta=fare_sub,
            delta_color="off",
            help=f"Chỉ tính trên {metrics['fare_recorded_count']} chuyến hoàn tất có ghi tiền (gồm {metrics['zero_fare_count']} chuyến 0 đ; bỏ qua chuyến chưa thực hiện/chưa ghi tiền).",
        )

    # 3. HÀNG 3 THẺ ĐIỂM NHẤN PHÂN TÍCH ĐỀU CHIỀU CAO
    ins1, ins2, ins3 = st.columns(3)
    with ins1:
        md = metrics["most_delayed_route"]
        if md:
            st.markdown(
                f"""
                <div class="sg-insight-card is-warn">
                    <div style="font-size:12.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.02em">⚠️ Tuyến hay trễ nhất</div>
                    <div style="font-size:1.12rem;font-weight:800;margin-top:5px">{escape(str(md['route_key']))}</div>
                    <div style="font-size:13.5px;margin-top:4px">
                        Trễ trung bình <b>+{round(md['avg_delta_minutes'])} phút</b> · {md['late_trips']}/{md['total_trips']} chuyến trễ
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div class="sg-insight-card">
                    <div style="font-size:12.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.02em">✅ Đúng giờ ổn định</div>
                    <div style="font-size:14px;margin-top:6px">Chưa ghi nhận tuyến nào thường xuyên bị trễ.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    with ins2:
        bw = metrics["best_time_window"]
        if bw:
            delta_s = f" ({round(bw['avg_delta_minutes']):+d} phút so với dự kiến)" if bw["avg_delta_minutes"] is not None else ""
            st.markdown(
                f"""
                <div class="sg-insight-card">
                    <div style="font-size:12.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.02em">⚡ Khung giờ đi nhanh nhất</div>
                    <div style="font-size:1.08rem;font-weight:800;margin-top:5px">{escape(str(bw['time_window']))}</div>
                    <div style="font-size:13.5px;margin-top:4px">
                        Trung bình <b>{round(bw['avg_actual_minutes'])} phút</b>{delta_s} · {bw['trips']} chuyến
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div class="sg-insight-card">
                    <div style="font-size:12.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.02em">⚡ Khung giờ đi nhanh nhất</div>
                    <div style="font-size:14px;margin-top:6px">Chưa đủ dữ liệu để đánh giá khung giờ đi nhanh nhất.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    with ins3:
        mc = metrics["month_comparison"]
        if mc and mc["has_previous_data"]:
            d_trips = mc["current_trips"] - mc["previous_trips"]
            d_fare = mc["current_fare_vnd"] - mc["previous_fare_vnd"]
            fare_str = f"{mc['current_fare_vnd']:,} đ ({d_fare:+,} đ)".replace(",", ".")
            st.markdown(
                f"""
                <div class="sg-insight-card is-info">
                    <div style="font-size:12.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.02em">📅 {escape(str(mc['current_label']))} vs {escape(str(mc['previous_label']))}</div>
                    <div style="font-size:14px;margin-top:6px">Số chuyến: <b>{mc['current_trips']}</b> ({d_trips:+d})</div>
                    <div style="font-size:14px;margin-top:3px">Chi phí: <b>{fare_str}</b></div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        elif mc:
            fare_str = f"{mc['current_fare_vnd']:,} đ".replace(",", ".")
            st.markdown(
                f"""
                <div class="sg-insight-card is-info">
                    <div style="font-size:12.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.02em">📅 Tháng {escape(str(mc['current_label']))}</div>
                    <div style="font-size:14px;margin-top:6px">
                        <b>{mc['current_trips']}</b> chuyến · <b>{fare_str}</b> (chưa có dữ liệu tháng {escape(str(mc['previous_label']))}).
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div class="sg-insight-card is-info">
                    <div style="font-size:12.5px;font-weight:700;text-transform:uppercase;letter-spacing:0.02em">📅 So sánh tháng</div>
                    <div style="font-size:14px;margin-top:6px">Chưa có dữ liệu theo tháng để so sánh.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    active_mode = get_theme_mode()
    c_tok = get_tokens(active_mode)["colors"]
    p_layout = plotly_theme_layout(active_mode)

    # 4. LƯỚI 2 CỘT BIỂU ĐỒ CHÍNH ĐÓNG KHUNG SẮC NÉT
    ch_left, ch_right = st.columns(2, gap="medium")

    with ch_left:
        with st.container(border=True):
            weekly_df = metrics["weekly_cost_df"]
            st.markdown(
                _card_header_html(
                    "💳 Chi phí thực trả theo tuần",
                    "Tổng hợp vé thực trả (VNĐ) theo từng tuần",
                    pill=f"Tổng: {total_fare_str}",
                ),
                unsafe_allow_html=True,
            )
            if not weekly_df.empty:
                max_fare = float(weekly_df["total_fare_vnd"].max() or 0)
                y_upper = max(max_fare * 1.24, 10000.0)
                fig_week = go.Figure(
                    go.Bar(
                        x=weekly_df["week"].astype(str),
                        y=weekly_df["total_fare_vnd"],
                        text=[f"{int(v):,} đ".replace(",", ".") for v in weekly_df["total_fare_vnd"]],
                        textposition="outside",
                        cliponaxis=False,
                        marker=dict(color=c_tok["brandPrimary"], cornerradius=6),
                        hovertemplate="<b>Tuần %{x}</b><br>Tổng chi phí: <b>%{y:,.0f} đ</b><extra></extra>",
                    )
                )
                fig_week.update_layout(
                    height=300,
                    margin=dict(l=46, r=16, t=22, b=38),
                    bargap=0.38,
                    **p_layout,
                )
                fig_week.update_xaxes(type="category", showgrid=False, title_text="")
                fig_week.update_yaxes(range=[0, y_upper], title_text="VNĐ", separatethousands=True)
                st.plotly_chart(fig_week, width="stretch", config={"displayModeBar": False})
            else:
                st.info("Chưa có chuyến nào ghi nhận tiền thực trả trong phạm vi lọc.")

    with ch_right:
        with st.container(border=True):
            route_df = metrics["route_counts_df"]
            st.markdown(
                _card_header_html(
                    "🚌 Số chuyến hoàn tất theo tuyến",
                    "Sắp xếp theo số lượt di chuyển giảm dần",
                    pill=f"{len(route_df)} tuyến",
                    pill_variant="is-blue",
                ),
                unsafe_allow_html=True,
            )
            if not route_df.empty:
                r_sorted = route_df.sort_values("completed_trips", ascending=True)
                max_cnt = float(r_sorted["completed_trips"].max() or 1)
                fig_route = go.Figure(
                    go.Bar(
                        x=r_sorted["completed_trips"],
                        y=r_sorted["route_key"].astype(str),
                        orientation="h",
                        text=[f"{int(v)} chuyến" for v in r_sorted["completed_trips"]],
                        textposition="outside",
                        cliponaxis=False,
                        marker=dict(color=c_tok["transitModes"]["standardBus"]["fill"], cornerradius=6),
                        hovertemplate="<b>Tuyến %{y}</b><br>Hoàn tất: <b>%{x} chuyến</b><extra></extra>",
                    )
                )
                fig_route.update_layout(
                    height=300,
                    margin=dict(l=16, r=56, t=22, b=38),
                    bargap=0.35,
                    **p_layout,
                )
                fig_route.update_xaxes(range=[0, max_cnt * 1.28], title_text="Số chuyến", dtick=1 if max_cnt <= 10 else None)
                fig_route.update_yaxes(type="category", showgrid=False, title_text="", automargin=True)
                st.plotly_chart(fig_route, width="stretch", config={"displayModeBar": False})
            else:
                st.info("Chưa có chuyến hoàn tất để thống kê theo tuyến.")

    # 5. BIỂU ĐỒ SO SÁNH THỜI LƯỢNG DỰ KIẾN VS THỰC TẾ (ĐÓNG KHUNG RỘNG TOÀN HÀNG)
    with st.container(border=True):
        delta_val = metrics["avg_delta_minutes"]
        delta_pill_variant = "is-orange" if (delta_val is not None and delta_val > 1.0) else ""
        st.markdown(
            _card_header_html(
                "⏱️ So sánh thời lượng Dự kiến vs Thực tế",
                "Đối chiếu thời lượng dự kiến trên đồ thị (Xanh Tin Cậy) với thực tế ghi nhận (Cam Đất)",
                pill=f"Chênh lệch TB: {avg_delta_str}",
                pill_variant=delta_pill_variant,
            ),
            unsafe_allow_html=True,
        )
        pva_df = metrics["planned_vs_actual_df"]
        if not pva_df.empty:
            max_min = float(max(pva_df["planned_minutes"].max(), pva_df["actual_minutes"].max()) or 10)
            fig_pva = go.Figure()
            fig_pva.add_trace(
                go.Bar(
                    name="Dự kiến (phút)",
                    x=pva_df["date_label"].astype(str),
                    y=pva_df["planned_minutes"],
                    marker=dict(color=c_tok["transitModes"]["standardBus"]["fill"], cornerradius=5),
                    hovertemplate="Dự kiến: <b>%{y:.1f} phút</b><extra></extra>",
                )
            )
            fig_pva.add_trace(
                go.Bar(
                    name="Thực tế (phút)",
                    x=pva_df["date_label"].astype(str),
                    y=pva_df["actual_minutes"],
                    marker=dict(color=c_tok["accentActionOrange"], cornerradius=5),
                    hovertemplate="Thực tế: <b>%{y:.1f} phút</b><extra></extra>",
                )
            )
            fig_pva.update_layout(
                barmode="group",
                bargap=0.28,
                bargroupgap=0.12,
                hovermode="x unified",
                height=320,
                margin=dict(l=46, r=18, t=36, b=42),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
                **p_layout,
            )
            fig_pva.update_xaxes(type="category", showgrid=False, title_text="Chuyến đi")
            fig_pva.update_yaxes(range=[0, max_min * 1.16], title_text="Phút")
            st.plotly_chart(fig_pva, width="stretch", config={"displayModeBar": False})
        else:
            st.info("Chưa có chuyến hoàn tất nào có đủ cả thời lượng dự kiến và thực tế để so sánh.")

    # 6. KHỐI KIỂM CHỨNG "VÌ SAO CHỌN GIỜ NÀY?" TRONG KHUNG THẺ
    with st.container(border=True):
        completed_df = df_filtered[df_filtered["status"] == "completed"]
        st.markdown(
            _card_header_html(
                "🎯 Kiểm chứng: Vì sao chọn giờ xuất phát này?",
                "Thay đổi giờ cần có mặt hoặc chuyển chế độ Ngày thường / Đi sớm cho chắc để đối chiếu trực tiếp với lịch sử",
                pill=f"{len(completed_df)} chuyến hoàn tất",
                pill_variant="is-gold",
            ),
            unsafe_allow_html=True,
        )
        if not completed_df.empty:
            explain_labels = completed_df["route_label"].value_counts().index.tolist()
            picked_explain_label = explain_labels[0]

            if len(explain_labels) > 1:
                c_ex0, c_ex1, c_ex2 = st.columns([2.2, 1.4, 2.2])
                with c_ex0:
                    picked_explain_label = st.selectbox(
                        "Hành trình kiểm chứng",
                        options=explain_labels,
                        key="dash_explain_route_label",
                    )
                explain_df = completed_df[completed_df["route_label"] == picked_explain_label]
            else:
                c_ex1, c_ex2 = st.columns([1.6, 2.4])
                explain_df = completed_df

            sig_series = explain_df["route_signature"].dropna()
            dominant_sig = sig_series.value_counts().index[0] if not sig_series.empty else None
            sig_subset = explain_df[explain_df["route_signature"] == dominant_sig] if dominant_sig else explain_df
            sample_row = sig_subset.iloc[0]

            ref_dts = [
                ts
                for _, row in sig_subset.iterrows()
                if (ts := first_valid_vn_dt(row, "target_arrival_at", "ended_at", "started_at", "created_at")) is not None
            ]
            if ref_dts:
                mins_of_day = sorted(dt.hour * 60 + dt.minute for dt in ref_dts)
                med_tod = mins_of_day[len(mins_of_day) // 2]
                default_check_time = time(med_tod // 60, med_tod % 60)
            else:
                default_check_time = time(7, 30)

            with c_ex1:
                check_time = st.time_input(
                    "Giờ cần có mặt",
                    value=default_check_time,
                    key=f"dash_check_time_{picked_explain_label}",
                )
            with c_ex2:
                check_mode = st.radio(
                    "Chế độ gợi ý",
                    ["normal", "exam"],
                    format_func=lambda m: "Ngày thường" if m == "normal" else "Đi sớm cho chắc",
                    horizontal=True,
                    key="dash_check_mode",
                )

            target_dt = datetime.combine(now_vn().date(), check_time, tzinfo=DEFAULT_TZ)
            if target_dt.weekday() >= 5 and (explain_df["day_type"] == "weekday").any() and not (explain_df["day_type"] == "weekend").any():
                days_back = target_dt.weekday() - 4
                target_dt = target_dt - timedelta(days=days_back)

            if sig_subset["planned_minutes"].notna().any():
                est_fallback = float(sig_subset["planned_minutes"].dropna().median())
            elif sig_subset["actual_minutes"].notna().any():
                est_fallback = float(sig_subset["actual_minutes"].dropna().median())
            else:
                est_fallback = 30.0

            advice = compute_departure_advice_from_df(
                df_completed=explain_df,
                target_arrival=target_dt,
                graph_estimated_minutes=est_fallback,
                travel_mode=check_mode,
                route_signature=dominant_sig,
                origin_stop_code=sample_row.get("origin_stop_code"),
                dest_stop_code=sample_row.get("dest_stop_code"),
                relax_time_window_if_empty=True,
            )
            exam_cls = " is-exam" if check_mode == "exam" else ""
            st.markdown(
                f"""
                <div class="sg-coach-card{exam_cls}" style="padding:12px 16px;margin:6px 0 10px">
                    <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px">
                        <div style="font-size:15px;font-weight:700">
                            Xuất phát gợi ý: <span class="sg-coach-time">{escape(str(advice['recommended_departure_str']))}</span>
                            để kịp có mặt lúc <b>{check_time:%H:%M}</b>
                        </div>
                        <div style="font-size:13.5px;font-weight:600">
                            {escape(str(advice['metric_name']))}: <b>{round(advice['chosen_minutes'])} phút</b> · n={advice['sample_count']}
                        </div>
                    </div>
                    <div style="font-size:13px;margin-top:4px;opacity:0.9">{escape(str(advice['basis_label']))}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.plotly_chart(
                build_departure_explanation_figure(advice),
                width="stretch",
                config={"displayModeBar": False},
            )
        else:
            st.info("Cần có chuyến đã hoàn tất trong bộ lọc để giải thích giờ xuất phát.")

    # 7. KHỐI THÔNG TIN KỸ THUẬT (HỒI QUY RIDGE VS BASELINE TRUNG VỊ)
    with st.expander("🔧 Thông tin kỹ thuật (Độ chính xác dự đoán thời gian)", expanded=False):
        ml_res = evaluate_duration_regression(completed_df)
        st.markdown(
            _card_header_html(
                "🤖 Học máy mở rộng · Hồi quy Ridge (scikit-learn)",
                "So sánh sai số tuyệt đối trung bình (MAE) theo thứ tự thời gian với baseline Trung vị",
                pill="Đã đánh giá" if ml_res["ready"] else "Đang tích lũy mẫu",
                pill_variant="" if ml_res["ready"] else "is-gold",
            ),
            unsafe_allow_html=True,
        )
        if not ml_res["ready"]:
            st.markdown(
                f'<div class="sg-harvest-tip">ℹ️ {escape(str(ml_res["message"]))}</div>',
                unsafe_allow_html=True,
            )
        else:
            st.success(ml_res["message"])
            mc1, mc2, mc3 = st.columns(3)
            mc1.metric("Sai số mô hình (Ridge)", f"{ml_res['mae_ml']:.2f} phút")
            mc2.metric("Sai số cách tính trung vị", f"{ml_res['mae_baseline_median']:.2f} phút")
            mc3.metric("Mức cải thiện", f"{ml_res['improvement_minutes']:+.2f} phút")
            st.caption(
                f"Đánh giá theo thời gian: {ml_res['train_count']} chuyến trước để học → "
                f"{ml_res['test_count']} chuyến sau để kiểm tra."
            )

    # 8. GHI CHÚ MINH BẠCH QUY TẮC TÍNH TOÁN
    st.markdown(
        f"""
        <div class="sg-harvest-tip">
            📋 <b>Quy tắc tính minh bạch:</b> Thời lượng &amp; chi phí thực trả chỉ tính trên
            <b>{metrics['completed_count']}</b> chuyến đã hoàn tất
            (<b>{metrics['fare_recorded_count']}</b> chuyến có ghi tiền,
            <b>{metrics['zero_fare_count']}</b> chuyến vé 0 đồng hợp lệ,
            <b>{metrics['fare_missing_count']}</b> bản ghi chưa hoàn tất hoặc chưa ghi tiền).
            Chênh lệch trung bình thực tế − dự kiến: <b>{avg_delta_str}</b>.
        </div>
        """,
        unsafe_allow_html=True,
    )
