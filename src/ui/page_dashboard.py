"""M11: Trang Dashboard thống kê bằng Plotly & Pandas, tích hợp Vì sao chọn giờ này? và đánh giá ML."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import Any

import plotly.express as px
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


def render_dashboard_page(engine: Engine, current_user: dict[str, Any]) -> None:
    """Trang Thống kê: KPI, chi phí theo tuần, số chuyến theo tuyến, dự kiến vs thực tế & ML."""
    user_id = int(current_user["id"])
    st.subheader("📊 Thống kê di chuyển")

    # Đọc toàn bộ nhật ký user để dựng danh sách giá trị bộ lọc
    df_all = load_user_trips_df(engine, user_id)
    if df_all.empty:
        st.info("Bạn chưa có dữ liệu chuyến đi nào. Hãy lưu và hoàn tất chuyến ở mục Lập hành trình hoặc Chuyến của tôi.")
        return

    route_options = ["all"] + list_user_route_codes(df_all)
    label_options = ["all"] + sorted(df_all["route_label"].dropna().unique().tolist())

    # Bộ lọc ngày, tuyến, hành trình và nguồn dữ liệu
    with st.expander("🔍 Bộ lọc thống kê", expanded=True):
        c1, c2 = st.columns(2)
        with c1:
            route_filter = st.selectbox(
                "Tuyến",
                route_options,
                format_func=lambda x: "Tất cả tuyến" if x == "all" else x,
            )
            source_filter = st.selectbox(
                "Nguồn nhật ký",
                ["all", "real", "demo_sample"],
                format_func=lambda x: {
                    "all": "Tất cả (Thực tế + Minh họa)",
                    "real": "Chỉ nhật ký thực tế",
                    "demo_sample": "Chỉ dữ liệu minh họa",
                }[x],
            )
        with c2:
            label_filter = st.selectbox(
                "Hành trình",
                label_options,
                format_func=lambda x: "Tất cả hành trình" if x == "all" else x,
            )
            use_date = st.checkbox("Lọc khoảng ngày", value=False)
            d_col1, d_col2 = st.columns(2)
            with d_col1:
                date_from = st.date_input("Từ", value=now_vn().date() - timedelta(days=30), disabled=not use_date)
            with d_col2:
                date_to = st.date_input("Đến", value=now_vn().date(), disabled=not use_date)

    df_filtered = load_user_trips_df(
        engine=engine,
        user_id=user_id,
        date_from=date_from if use_date else None,
        date_to=date_to if use_date else None,
        route_code=route_filter,
        route_label=label_filter,
        data_source=source_filter,
    )
    metrics = compute_dashboard_metrics(df_filtered)

    # KPI tổng quan
    k1, k2 = st.columns(2)
    k1.metric("Chuyến đã hoàn tất", f"{metrics['completed_count']} / {metrics['total_records']}")
    k2.metric(
        "Tổng chi phí đã ghi",
        f"{metrics['total_actual_fare_vnd']:,} đ".replace(",", "."),
        help=f"Tính trên {metrics['fare_recorded_count']} chuyến có ghi tiền (gồm {metrics['zero_fare_count']} chuyến 0 đ; bỏ qua {metrics['fare_missing_count']} chuyến chưa ghi tiền).",
    )
    k3, k4 = st.columns(2)
    k3.metric(
        "Trung vị thời lượng",
        f"{metrics['median_actual_minutes']:.1f} phút" if metrics["median_actual_minutes"] is not None else "—",
    )
    k4.metric(
        "Chênh lệch TB (Thực tế − Dự kiến)",
        f"{metrics['avg_delta_minutes']:+.1f} phút" if metrics["avg_delta_minutes"] is not None else "—",
    )

    st.caption(
        f"Quy tắc tính: Thời lượng chỉ tính trên {metrics['completed_count']} chuyến đã hoàn tất. "
        f"Chi phí tính trên {metrics['fare_recorded_count']} chuyến đã ghi tiền "
        f"({metrics['zero_fare_count']} chuyến 0 đồng hợp lệ, {metrics['fare_missing_count']} chuyến chưa ghi)."
    )

    # 1. Biểu đồ chi phí theo tuần
    st.markdown("#### 💳 Chi phí thực trả theo tuần")
    weekly_df = metrics["weekly_cost_df"]
    if not weekly_df.empty:
        fig_week = px.bar(
            weekly_df,
            x="week",
            y="total_fare_vnd",
            text="total_fare_vnd",
            labels={"week": "Tuần (ISO)", "total_fare_vnd": "Tổng chi phí (VNĐ)"},
            color_discrete_sequence=["#2E7D32"],
        )
        fig_week.update_traces(texttemplate="%{text:,.0f} đ", textposition="outside")
        fig_week.update_layout(height=300, margin=dict(l=35, r=15, t=25, b=40), template="plotly_white")
        st.plotly_chart(fig_week, width="stretch", config={"displayModeBar": False})
    else:
        st.info("Chưa có chuyến nào ghi nhận tiền thực trả trong phạm vi lọc.")

    # 2. Biểu đồ số chuyến theo tuyến
    st.markdown("#### 🚌 Số chuyến hoàn tất theo tuyến")
    route_df = metrics["route_counts_df"]
    if not route_df.empty:
        fig_route = px.bar(
            route_df,
            x="route_key",
            y="completed_trips",
            text="completed_trips",
            labels={"route_key": "Mã tuyến", "completed_trips": "Số chuyến hoàn tất"},
            color_discrete_sequence=["#1565C0"],
        )
        fig_route.update_traces(textposition="outside")
        fig_route.update_layout(height=280, margin=dict(l=35, r=15, t=25, b=40), template="plotly_white")
        st.plotly_chart(fig_route, width="stretch", config={"displayModeBar": False})
    else:
        st.info("Chưa có chuyến hoàn tất để thống kê theo tuyến.")

    # 3. Biểu đồ so sánh thời lượng dự kiến vs thực tế
    st.markdown("#### ⏱️ So sánh thời lượng Dự kiến vs Thực tế")
    pva_df = metrics["planned_vs_actual_df"]
    if not pva_df.empty:
        fig_pva = go.Figure()
        fig_pva.add_trace(
            go.Bar(
                name="Dự kiến (phút)",
                x=pva_df["date_label"],
                y=pva_df["planned_minutes"],
                marker_color="#90CAF9",
            )
        )
        fig_pva.add_trace(
            go.Bar(
                name="Thực tế (phút)",
                x=pva_df["date_label"],
                y=pva_df["actual_minutes"],
                marker_color="#EF6C00",
            )
        )
        fig_pva.update_layout(
            barmode="group",
            xaxis_title="Chuyến đi",
            yaxis_title="Thời lượng (phút)",
            height=320,
            margin=dict(l=35, r=15, t=30, b=45),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
            template="plotly_white",
        )
        st.plotly_chart(fig_pva, width="stretch", config={"displayModeBar": False})
    else:
        st.info("Chưa có chuyến hoàn tất nào có đủ cả thời lượng dự kiến và thực tế để so sánh.")

    # 4. Mở mục "Vì sao chọn giờ này?" ngay trên Dashboard
    st.markdown("#### 🎯 Vì sao chọn giờ này? (Kiểm tra từ nhật ký đã lọc)")
    completed_df = df_filtered[df_filtered["status"] == "completed"]
    if not completed_df.empty:
        explain_labels = completed_df["route_label"].value_counts().index.tolist()
        picked_explain_label = explain_labels[0]
        if len(explain_labels) > 1:
            picked_explain_label = st.selectbox(
                "Hành trình kiểm chứng",
                options=explain_labels,
                key="dash_explain_route_label",
            )
            explain_df = completed_df[completed_df["route_label"] == picked_explain_label]
        else:
            explain_df = completed_df

        # Chọn route_signature phổ biến nhất trong nhóm hành trình và giờ kiểm chứng mặc định từ dữ liệu thực tế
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

        c_ex1, c_ex2 = st.columns(2)
        with c_ex1:
            check_time = st.time_input(
                "Giờ cần có mặt kiểm chứng",
                value=default_check_time,
                key=f"dash_check_time_{picked_explain_label}",
            )
        with c_ex2:
            check_mode = st.radio(
                "Chế độ",
                ["normal", "exam"],
                format_func=lambda m: "Ngày thường" if m == "normal" else "Hôm nay đi thi",
                horizontal=True,
                key="dash_check_mode",
            )
        target_dt = datetime.combine(now_vn().date(), check_time, tzinfo=DEFAULT_TZ)
        # Dùng thứ 6 gần nhất (weekday) nếu hôm nay rơi vào cuối tuần nhưng dữ liệu lọc chủ yếu ngày thường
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
        st.plotly_chart(
            build_departure_explanation_figure(advice),
            width="stretch",
            config={"displayModeBar": False},
        )
    else:
        st.info("Cần có chuyến đã hoàn tất trong bộ lọc để giải thích giờ xuất phát.")

    # 5. Học máy mở rộng (scikit-learn MAE vs Baseline trung vị)
    with st.expander("🤖 Đánh giá học máy mở rộng (scikit-learn MAE vs Baseline trung vị)"):
        ml_res = evaluate_duration_regression(completed_df)
        if not ml_res["ready"]:
            st.info(ml_res["message"])
        else:
            st.success(ml_res["message"])
            mc1, mc2, mc3 = st.columns(3)
            mc1.metric("MAE Hồi quy (Ridge)", f"{ml_res['mae_ml']:.2f} phút")
            mc2.metric("MAE Baseline Trung vị", f"{ml_res['mae_baseline_median']:.2f} phút")
            mc3.metric("Chênh lệch MAE", f"{ml_res['improvement_minutes']:+.2f} phút")
            st.caption(
                f"Tách theo thời gian: {ml_res['train_count']} chuyến trước huấn luyện → "
                f"{ml_res['test_count']} chuyến ghi nhận về sau kiểm thử."
            )
