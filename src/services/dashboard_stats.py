"""M11: Tổng hợp dữ liệu thống kê từ PostgreSQL bằng Pandas cho Dashboard."""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
from sqlalchemy import Engine, select

from src.db import first_valid_vn_dt, trip_legs, trips
from src.services.departure_advisor import TIME_WINDOW_LABELS, classify_time_window


def load_user_trips_df(
    engine: Engine,
    user_id: int,
    date_from: date | None = None,
    date_to: date | None = None,
    route_code: str | None = None,
    route_label: str | None = None,
    data_source: str | None = None,
) -> pd.DataFrame:
    """Đọc nhật ký chuyến của user_id từ DB và lọc theo ngày, tuyến, hành trình và nguồn dữ liệu."""
    with engine.connect() as conn:
        rows = conn.execute(select(trips).where(trips.c.user_id == user_id)).mappings().all()
        if not rows:
            return pd.DataFrame()
        trip_ids = [int(r["id"]) for r in rows]
        leg_rows = conn.execute(
            select(trip_legs.c.trip_id, trip_legs.c.route_code).where(
                trip_legs.c.trip_id.in_(trip_ids)
            )
        ).all()

    leg_map: dict[int, set[str]] = {}
    for tid, rcode in leg_rows:
        if rcode:
            leg_map.setdefault(int(tid), set()).add(str(rcode))

    df = pd.DataFrame([dict(r) for r in rows])
    df["leg_route_codes"] = df["id"].apply(lambda tid: sorted(leg_map.get(int(tid), set())))

    # Chuẩn hóa mốc thời gian tham chiếu theo múi giờ VN
    df["ref_dt"] = [
        first_valid_vn_dt(row, "started_at", "target_arrival_at", "created_at")
        for _, row in df.iterrows()
    ]
    df["ref_date"] = df["ref_dt"].apply(lambda d: d.date() if d is not None else None)

    if data_source and data_source != "all":
        df = df[df["data_source"] == data_source]
    if route_code and route_code != "all":
        route_mask = (df["primary_route_code"] == route_code) | df["leg_route_codes"].apply(
            lambda codes: route_code in codes
        )
        df = df[route_mask]
    if route_label and route_label != "all":
        df = df[df["route_label"] == route_label]
    if date_from is not None:
        df = df[df["ref_date"].notna() & (df["ref_date"] >= date_from)]
    if date_to is not None:
        df = df[df["ref_date"].notna() & (df["ref_date"] <= date_to)]

    return df.reset_index(drop=True)


def list_user_route_codes(df: pd.DataFrame) -> list[str]:
    """Lấy danh sách mã tuyến duy nhất xuất hiện ở tuyến chính hoặc các chặng con."""
    if df is None or df.empty:
        return []
    codes: set[str] = set()
    if "primary_route_code" in df.columns:
        codes.update(str(x) for x in df["primary_route_code"].dropna().tolist() if x)
    if "leg_route_codes" in df.columns:
        for leg_codes in df["leg_route_codes"]:
            if isinstance(leg_codes, (list, set, tuple)):
                codes.update(str(x) for x in leg_codes if x)
    return sorted(codes)


def compute_dashboard_metrics(df: pd.DataFrame) -> dict[str, Any]:
    """
    Tính chỉ số tổng hợp theo đúng quy tắc của đồ án:
    - Số chuyến hoàn tất, thời lượng và CHI PHÍ THỰC TRẢ chỉ tính từ status == 'completed'.
    - Tổng chi phí chỉ tính từ các chuyến hoàn tất có actual_fare_vnd không null (0 đồng là hợp lệ).
    - Chênh lệch dự kiến vs thực tế = actual_minutes - planned_minutes.
    - Bổ sung: chi phí TB/ngày, tổng thời gian tháng, tỷ lệ đúng giờ, tuyến hay trễ,
      khung giờ hiệu quả nhất và so sánh tháng này vs tháng trước.
    """
    empty_result: dict[str, Any] = {
        "total_records": 0,
        "completed_count": 0,
        "in_progress_count": 0,
        "planned_count": 0,
        "fare_recorded_count": 0,
        "fare_missing_count": 0,
        "zero_fare_count": 0,
        "total_actual_fare_vnd": 0,
        "avg_daily_fare_vnd": None,
        "total_actual_minutes": 0.0,
        "current_month_minutes": 0.0,
        "current_month_label": None,
        "on_time_rate_pct": None,
        "on_time_count": 0,
        "evaluated_punctuality_count": 0,
        "most_delayed_route": None,
        "best_time_window": None,
        "month_comparison": None,
        "avg_actual_minutes": None,
        "median_actual_minutes": None,
        "avg_delta_minutes": None,
        "weekly_cost_df": pd.DataFrame(columns=["week", "total_fare_vnd", "trips_with_fare"]),
        "route_counts_df": pd.DataFrame(columns=["route_key", "completed_trips"]),
        "route_delay_df": pd.DataFrame(columns=["route_key", "avg_delta_minutes", "late_trips", "total_trips"]),
        "window_efficiency_df": pd.DataFrame(columns=["time_window", "avg_actual_minutes", "avg_delta_minutes", "trips"]),
        "planned_vs_actual_df": pd.DataFrame(
            columns=["trip_id", "date_label", "route_label", "planned_minutes", "actual_minutes", "delta_minutes"]
        ),
    }
    if df is None or df.empty:
        return empty_result

    completed = df[df["status"] == "completed"].copy()
    in_progress_count = int((df["status"] == "in_progress").sum())
    planned_count = int((df["status"] == "planned").sum())
    completed_count = int(len(completed))

    # Chi phí thực trả: CHỈ tính trên chuyến đã hoàn tất (tránh tính nhầm chuyến dự kiến chưa đi)
    fare_series = pd.to_numeric(completed["actual_fare_vnd"], errors="coerce") if not completed.empty else pd.Series(dtype=float)
    has_fare_mask = fare_series.notna()
    fare_recorded = completed[has_fare_mask].copy() if not completed.empty else pd.DataFrame()
    if not fare_recorded.empty:
        fare_recorded["actual_fare_vnd_num"] = fare_series[has_fare_mask].astype(int)

    fare_recorded_count = int(len(fare_recorded))
    fare_missing_count = int(len(df)) - fare_recorded_count
    zero_fare_count = int((fare_recorded["actual_fare_vnd_num"] == 0).sum()) if fare_recorded_count > 0 else 0
    total_actual_fare_vnd = int(fare_recorded["actual_fare_vnd_num"].sum()) if fare_recorded_count > 0 else 0

    # Chi phí trung bình mỗi ngày có đi
    avg_daily_fare_vnd: int | None = None
    if fare_recorded_count > 0 and "ref_date" in fare_recorded.columns:
        active_days = int(fare_recorded["ref_date"].dropna().nunique())
        if active_days > 0:
            avg_daily_fare_vnd = int(round(total_actual_fare_vnd / active_days))

    # Thời lượng chỉ từ chuyến đã hoàn tất
    dur_series = pd.to_numeric(completed["actual_minutes"], errors="coerce").dropna() if not completed.empty else pd.Series(dtype=float)
    total_actual_minutes = round(float(dur_series.sum()), 1) if not dur_series.empty else 0.0
    avg_actual_minutes = round(float(dur_series.mean()), 2) if not dur_series.empty else None
    median_actual_minutes = round(float(dur_series.median()), 2) if not dur_series.empty else None

    # Tổng thời gian theo tháng & so sánh tháng mới nhất vs tháng liền trước
    current_month_minutes = 0.0
    current_month_label: str | None = None
    month_comparison: dict[str, Any] | None = None
    if not completed.empty and "ref_dt" in completed.columns and completed["ref_dt"].notna().any():
        comp_m = completed[completed["ref_dt"].notna()].copy()
        comp_m["ym"] = comp_m["ref_dt"].apply(lambda d: (d.year, d.month))
        comp_m["actual_num"] = pd.to_numeric(comp_m["actual_minutes"], errors="coerce")
        comp_m["fare_num"] = pd.to_numeric(comp_m["actual_fare_vnd"], errors="coerce")
        latest_ym = max(comp_m["ym"])
        y, m = latest_ym
        prev_ym = (y - 1, 12) if m == 1 else (y, m - 1)
        current_month_label = f"{m:02d}/{y}"
        cur_df = comp_m[comp_m["ym"] == latest_ym]
        prev_df = comp_m[comp_m["ym"] == prev_ym]
        current_month_minutes = round(float(cur_df["actual_num"].dropna().sum()), 1)
        month_comparison = {
            "current_label": current_month_label,
            "previous_label": f"{prev_ym[1]:02d}/{prev_ym[0]}",
            "current_trips": int(len(cur_df)),
            "previous_trips": int(len(prev_df)),
            "current_fare_vnd": int(cur_df["fare_num"].dropna().sum()),
            "previous_fare_vnd": int(prev_df["fare_num"].dropna().sum()),
            "current_minutes": current_month_minutes,
            "previous_minutes": round(float(prev_df["actual_num"].dropna().sum()), 1),
            "has_previous_data": len(prev_df) > 0,
        }

    # Chi phí theo tuần ISO (YYYY-Www)
    if not fare_recorded.empty and fare_recorded["ref_dt"].notna().any():
        valid_weekly = fare_recorded[fare_recorded["ref_dt"].notna()].copy()
        valid_weekly["week"] = valid_weekly["ref_dt"].apply(
            lambda d: f"{d.isocalendar().year}-W{d.isocalendar().week:02d}"
        )
        weekly_cost_df = (
            valid_weekly.groupby("week", as_index=False)
            .agg(
                total_fare_vnd=("actual_fare_vnd_num", "sum"),
                trips_with_fare=("actual_fare_vnd_num", "count"),
            )
            .sort_values("week")
            .reset_index(drop=True)
        )
    else:
        weekly_cost_df = pd.DataFrame(columns=["week", "total_fare_vnd", "trips_with_fare"])

    # Số chuyến hoàn tất theo tuyến
    if not completed.empty:
        completed["route_key"] = completed["primary_route_code"].fillna("Khác / Thủ công")
        route_counts_df = (
            completed.groupby("route_key", as_index=False)
            .size()
            .rename(columns={"size": "completed_trips"})
            .sort_values("completed_trips", ascending=False)
            .reset_index(drop=True)
        )
    else:
        route_counts_df = pd.DataFrame(columns=["route_key", "completed_trips"])

    # So sánh dự kiến vs thực tế & Tỷ lệ đúng giờ & Tuyến hay trễ & Khung giờ hiệu quả nhất
    on_time_count = 0
    evaluated_punctuality_count = 0
    if not completed.empty:
        for _, row in completed.iterrows():
            ended = first_valid_vn_dt(row, "ended_at")
            target = first_valid_vn_dt(row, "target_arrival_at")
            rec_dep = first_valid_vn_dt(row, "recommended_departure_at")
            p_val = pd.to_numeric(row.get("planned_minutes"), errors="coerce")
            a_val = pd.to_numeric(row.get("actual_minutes"), errors="coerce")
            has_valid_target = target is not None and ended is not None and (rec_dep is None or target > rec_dep)
            if has_valid_target:
                evaluated_punctuality_count += 1
                if ended <= target:
                    on_time_count += 1
            elif pd.notna(p_val) and pd.notna(a_val):
                evaluated_punctuality_count += 1
                if float(a_val) <= float(p_val) + 3.0:
                    on_time_count += 1
    on_time_rate_pct = (
        round(on_time_count / evaluated_punctuality_count * 100.0, 1)
        if evaluated_punctuality_count > 0
        else None
    )

    pva = completed.copy()
    if not pva.empty:
        pva["planned_num"] = pd.to_numeric(pva["planned_minutes"], errors="coerce")
        pva["actual_num"] = pd.to_numeric(pva["actual_minutes"], errors="coerce")
        pva = pva[pva["planned_num"].notna() & pva["actual_num"].notna()].copy()

    if not pva.empty:
        pva = pva.sort_values("ref_dt", na_position="last")
        pva["delta_minutes"] = (pva["actual_num"] - pva["planned_num"]).round(2)
        pva["date_label"] = pva["ref_dt"].apply(
            lambda d: d.strftime("%d/%m %H:%M") if d is not None else "—"
        )
        planned_vs_actual_df = pva[
            ["id", "date_label", "route_label", "planned_num", "actual_num", "delta_minutes"]
        ].rename(
            columns={
                "id": "trip_id",
                "planned_num": "planned_minutes",
                "actual_num": "actual_minutes",
            }
        ).reset_index(drop=True)
        avg_delta_minutes = round(float(planned_vs_actual_df["delta_minutes"].mean()), 2)

        # Tuyến thường xuyên bị trễ
        pva["route_key"] = pva["primary_route_code"].fillna("Khác / Thủ công")
        pva["is_late"] = (pva["delta_minutes"] > 3.0).astype(int)
        route_delay_df = (
            pva.groupby("route_key", as_index=False)
            .agg(
                avg_delta_minutes=("delta_minutes", "mean"),
                late_trips=("is_late", "sum"),
                total_trips=("delta_minutes", "count"),
            )
            .sort_values(["avg_delta_minutes", "late_trips"], ascending=[False, False])
            .reset_index(drop=True)
        )
        route_delay_df["avg_delta_minutes"] = route_delay_df["avg_delta_minutes"].round(2)
        delayed_only = route_delay_df[route_delay_df["avg_delta_minutes"] > 0]
        most_delayed_route = (
            {
                "route_key": str(delayed_only.iloc[0]["route_key"]),
                "avg_delta_minutes": float(delayed_only.iloc[0]["avg_delta_minutes"]),
                "late_trips": int(delayed_only.iloc[0]["late_trips"]),
                "total_trips": int(delayed_only.iloc[0]["total_trips"]),
            }
            if not delayed_only.empty
            else None
        )
    else:
        planned_vs_actual_df = pd.DataFrame(
            columns=["trip_id", "date_label", "route_label", "planned_minutes", "actual_minutes", "delta_minutes"]
        )
        avg_delta_minutes = None
        route_delay_df = pd.DataFrame(columns=["route_key", "avg_delta_minutes", "late_trips", "total_trips"])
        most_delayed_route = None

    # Khung giờ di chuyển hiệu quả nhất
    best_time_window: dict[str, Any] | None = None
    if not completed.empty and completed["ref_dt"].notna().any():
        win_df = completed[completed["ref_dt"].notna()].copy()
        win_df["actual_num"] = pd.to_numeric(win_df["actual_minutes"], errors="coerce")
        win_df["planned_num"] = pd.to_numeric(win_df["planned_minutes"], errors="coerce")
        win_df = win_df[win_df["actual_num"].notna()].copy()
        if not win_df.empty:
            win_df["window_key"] = win_df["ref_dt"].apply(classify_time_window)
            win_df["time_window"] = win_df["window_key"].map(TIME_WINDOW_LABELS)
            win_df["delta_num"] = win_df["actual_num"] - win_df["planned_num"]
            window_efficiency_df = (
                win_df.groupby("time_window", as_index=False)
                .agg(
                    avg_actual_minutes=("actual_num", "mean"),
                    avg_delta_minutes=("delta_num", "mean"),
                    trips=("actual_num", "count"),
                )
                .sort_values(["avg_delta_minutes", "avg_actual_minutes"], na_position="last")
                .reset_index(drop=True)
            )
            window_efficiency_df["avg_actual_minutes"] = window_efficiency_df["avg_actual_minutes"].round(1)
            window_efficiency_df["avg_delta_minutes"] = window_efficiency_df["avg_delta_minutes"].round(1)
            top_w = window_efficiency_df.iloc[0]
            best_time_window = {
                "time_window": str(top_w["time_window"]),
                "avg_actual_minutes": float(top_w["avg_actual_minutes"]),
                "avg_delta_minutes": float(top_w["avg_delta_minutes"]) if pd.notna(top_w["avg_delta_minutes"]) else None,
                "trips": int(top_w["trips"]),
            }
        else:
            window_efficiency_df = pd.DataFrame(columns=["time_window", "avg_actual_minutes", "avg_delta_minutes", "trips"])
    else:
        window_efficiency_df = pd.DataFrame(columns=["time_window", "avg_actual_minutes", "avg_delta_minutes", "trips"])

    return {
        "total_records": int(len(df)),
        "completed_count": completed_count,
        "in_progress_count": in_progress_count,
        "planned_count": planned_count,
        "fare_recorded_count": fare_recorded_count,
        "fare_missing_count": fare_missing_count,
        "zero_fare_count": zero_fare_count,
        "total_actual_fare_vnd": total_actual_fare_vnd,
        "avg_daily_fare_vnd": avg_daily_fare_vnd,
        "total_actual_minutes": total_actual_minutes,
        "current_month_minutes": current_month_minutes,
        "current_month_label": current_month_label,
        "on_time_rate_pct": on_time_rate_pct,
        "on_time_count": on_time_count,
        "evaluated_punctuality_count": evaluated_punctuality_count,
        "most_delayed_route": most_delayed_route,
        "best_time_window": best_time_window,
        "month_comparison": month_comparison,
        "avg_actual_minutes": avg_actual_minutes,
        "median_actual_minutes": median_actual_minutes,
        "avg_delta_minutes": avg_delta_minutes,
        "weekly_cost_df": weekly_cost_df,
        "route_counts_df": route_counts_df,
        "route_delay_df": route_delay_df,
        "window_efficiency_df": window_efficiency_df,
        "planned_vs_actual_df": planned_vs_actual_df,
    }
