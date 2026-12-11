"""M11: Tổng hợp dữ liệu thống kê từ PostgreSQL bằng Pandas cho Dashboard."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import pandas as pd
from sqlalchemy import Engine, select

from src.db import to_vn_tz, trips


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

    df = pd.DataFrame([dict(r) for r in rows])

    # Chuẩn hóa mốc thời gian tham chiếu theo múi giờ VN
    ref_dts = []
    for _, row in df.iterrows():
        raw_ts = row.get("started_at") or row.get("target_arrival_at") or row.get("created_at")
        if isinstance(raw_ts, str):
            raw_ts = datetime.fromisoformat(raw_ts)
        ref_dts.append(to_vn_tz(raw_ts) if isinstance(raw_ts, datetime) else None)
    df["ref_dt"] = ref_dts
    df["ref_date"] = df["ref_dt"].apply(lambda d: d.date() if d is not None else None)

    if data_source and data_source != "all":
        df = df[df["data_source"] == data_source]
    if route_code and route_code != "all":
        df = df[df["primary_route_code"] == route_code]
    if route_label and route_label != "all":
        df = df[df["route_label"] == route_label]
    if date_from is not None:
        df = df[df["ref_date"].notna() & (df["ref_date"] >= date_from)]
    if date_to is not None:
        df = df[df["ref_date"].notna() & (df["ref_date"] <= date_to)]

    return df.reset_index(drop=True)


def compute_dashboard_metrics(df: pd.DataFrame) -> dict[str, Any]:
    """
    Tính chỉ số tổng hợp theo đúng quy tắc của đồ án:
    - Số chuyến hoàn tất và thời lượng chỉ tính từ status == 'completed'.
    - Tổng chi phí chỉ tính từ các chuyến có actual_fare_vnd không null (0 đồng là hợp lệ).
    - Chênh lệch dự kiến vs thực tế = actual_minutes - planned_minutes.
    """
    if df is None or df.empty:
        return {
            "total_records": 0,
            "completed_count": 0,
            "in_progress_count": 0,
            "planned_count": 0,
            "fare_recorded_count": 0,
            "fare_missing_count": 0,
            "zero_fare_count": 0,
            "total_actual_fare_vnd": 0,
            "avg_actual_minutes": None,
            "median_actual_minutes": None,
            "avg_delta_minutes": None,
            "weekly_cost_df": pd.DataFrame(columns=["week", "total_fare_vnd", "trips_with_fare"]),
            "route_counts_df": pd.DataFrame(columns=["route_key", "completed_trips"]),
            "planned_vs_actual_df": pd.DataFrame(
                columns=["trip_id", "date_label", "route_label", "planned_minutes", "actual_minutes", "delta_minutes"]
            ),
        }

    completed = df[df["status"] == "completed"].copy()
    in_progress_count = int((df["status"] == "in_progress").sum())
    planned_count = int((df["status"] == "planned").sum())
    completed_count = int(len(completed))

    # Chi phí: chỉ tính các dòng đã ghi actual_fare_vnd (không null); 0 đồng là hợp lệ
    fare_series = pd.to_numeric(df["actual_fare_vnd"], errors="coerce")
    has_fare_mask = fare_series.notna()
    fare_recorded = df[has_fare_mask].copy()
    fare_recorded["actual_fare_vnd_num"] = fare_series[has_fare_mask].astype(int)

    fare_recorded_count = int(len(fare_recorded))
    fare_missing_count = int((~has_fare_mask).sum())
    zero_fare_count = int((fare_recorded["actual_fare_vnd_num"] == 0).sum())
    total_actual_fare_vnd = int(fare_recorded["actual_fare_vnd_num"].sum()) if fare_recorded_count > 0 else 0

    # Thời lượng chỉ từ chuyến đã hoàn tất
    dur_series = pd.to_numeric(completed["actual_minutes"], errors="coerce").dropna()
    avg_actual_minutes = round(float(dur_series.mean()), 2) if not dur_series.empty else None
    median_actual_minutes = round(float(dur_series.median()), 2) if not dur_series.empty else None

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

    # So sánh dự kiến vs thực tế (chỉ chuyến hoàn tất có cả planned_minutes và actual_minutes)
    pva = completed.copy()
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
    else:
        planned_vs_actual_df = pd.DataFrame(
            columns=["trip_id", "date_label", "route_label", "planned_minutes", "actual_minutes", "delta_minutes"]
        )
        avg_delta_minutes = None

    return {
        "total_records": int(len(df)),
        "completed_count": completed_count,
        "in_progress_count": in_progress_count,
        "planned_count": planned_count,
        "fare_recorded_count": fare_recorded_count,
        "fare_missing_count": fare_missing_count,
        "zero_fare_count": zero_fare_count,
        "total_actual_fare_vnd": total_actual_fare_vnd,
        "avg_actual_minutes": avg_actual_minutes,
        "median_actual_minutes": median_actual_minutes,
        "avg_delta_minutes": avg_delta_minutes,
        "weekly_cost_df": weekly_cost_df,
        "route_counts_df": route_counts_df,
        "planned_vs_actual_df": planned_vs_actual_df,
    }
