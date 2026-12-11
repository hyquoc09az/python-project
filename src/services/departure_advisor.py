"""M09: Gợi ý giờ xuất phát bằng Pandas (Trung vị cho Ngày thường, P90 cho Hôm nay đi thi)."""

from __future__ import annotations

import math
from datetime import datetime, timedelta
from typing import Any

import pandas as pd
from sqlalchemy import Engine, and_, select

from src.db import first_valid_vn_dt, to_vn_tz, trips

MIN_SAMPLES_NORMAL = 3
MIN_SAMPLES_EXAM = 5

TIME_WINDOW_LABELS: dict[str, str] = {
    "morning_peak": "Sáng cao điểm (06:00–09:59)",
    "off_peak": "Giữa ngày (10:00–15:59)",
    "evening_peak": "Chiều cao điểm (16:00–19:59)",
    "night": "Tối / Đêm (20:00–05:59)",
}


def classify_day_type(dt: datetime) -> str:
    """Phân loại ngày thường (T2–T6) và cuối tuần (T7–CN)."""
    return "weekend" if dt.weekday() >= 5 else "weekday"


def classify_time_window(dt: datetime) -> str:
    """Phân khung giờ địa phương để lọc chuyến tương tự."""
    h = dt.hour
    if 6 <= h <= 9:
        return "morning_peak"
    if 10 <= h <= 15:
        return "off_peak"
    if 16 <= h <= 19:
        return "evening_peak"
    return "night"


def compute_departure_advice_from_df(
    df_completed: pd.DataFrame,
    target_arrival: datetime,
    graph_estimated_minutes: float,
    travel_mode: str = "normal",
    route_signature: str | None = None,
    origin_stop_code: str | None = None,
    dest_stop_code: str | None = None,
    min_samples_normal: int = MIN_SAMPLES_NORMAL,
    min_samples_exam: int = MIN_SAMPLES_EXAM,
    strict_time_window: bool = True,
    relax_time_window_if_empty: bool = False,
) -> dict[str, Any]:
    """
    Tính gợi ý giờ xuất phát từ DataFrame các chuyến đã hoàn tất bằng Pandas.
    - Ngày thường (normal): trung vị (P50) khi đủ >= min_samples_normal.
    - Hôm nay đi thi (exam): phân vị 90 (P90) khi đủ >= min_samples_exam.
    - Thiếu mẫu: trả về ước tính từ đồ thị kèm số quan sát hiện có.
    """
    if travel_mode not in ("normal", "exam"):
        raise ValueError("travel_mode phải là 'normal' hoặc 'exam'.")

    target_dt = to_vn_tz(target_arrival)
    assert target_dt is not None
    target_day_type = classify_day_type(target_dt)
    target_window = classify_time_window(target_dt)
    threshold = min_samples_exam if travel_mode == "exam" else min_samples_normal

    df = df_completed.copy() if df_completed is not None else pd.DataFrame()
    if not df.empty:
        # Chỉ lấy chuyến đã hoàn tất có actual_minutes hợp lệ
        if "status" in df.columns:
            df = df[df["status"] == "completed"]
        df = df[pd.to_numeric(df["actual_minutes"], errors="coerce").notna()].copy()
        df["actual_minutes"] = df["actual_minutes"].astype(float)
        df = df[df["actual_minutes"] >= 0]

    # 1. Lọc theo cùng hành trình (ưu tiên route_signature + chuyến thủ công tương thích, fallback origin+dest)
    matched_by = "none"
    if not df.empty:
        sig_mask = pd.Series(False, index=df.index)
        if route_signature and "route_signature" in df.columns:
            sig_mask = df["route_signature"] == route_signature

            # Ghép thêm các chuyến nhập thủ công cùng cặp trạm nếu tuyến chính tương thích với route_signature
            if "|" in route_signature and origin_stop_code and dest_stop_code and {"origin_stop_code", "dest_stop_code"}.issubset(df.columns):
                sig_prefix, sig_chain = route_signature.split("|", 1)
                chain_tokens = set(sig_chain.split("-"))

                def _route_token_matches(token: str, tokens: set[str]) -> bool:
                    if token in tokens:
                        return True
                    base = token.split("_", 1)[0]
                    return any(t == base or t.split("_", 1)[0] == base for t in tokens)

                def _is_compatible_manual(row: pd.Series) -> bool:
                    if row.get("origin_stop_code") != origin_stop_code or row.get("dest_stop_code") != dest_stop_code:
                        return False
                    rsig = row.get("route_signature")
                    if not isinstance(rsig, str) or "|" not in rsig:
                        return True
                    r_prefix, r_chain = rsig.split("|", 1)
                    if r_prefix != sig_prefix or "-" in r_chain:
                        return False
                    return r_chain == "MANUAL" or _route_token_matches(r_chain, chain_tokens)

                manual_mask = df.apply(_is_compatible_manual, axis=1)
                sig_mask = sig_mask | manual_mask

        sig_df = df[sig_mask] if sig_mask.any() else pd.DataFrame()

        if not sig_df.empty:
            df = sig_df
            matched_by = "route_signature"
        elif origin_stop_code and dest_stop_code and {"origin_stop_code", "dest_stop_code"}.issubset(df.columns):
            od_df = df[
                (df["origin_stop_code"] == origin_stop_code)
                & (df["dest_stop_code"] == dest_stop_code)
            ]
            df = od_df
            matched_by = "origin_dest" if not od_df.empty else "none"

    # 2. Lọc theo loại ngày (weekday / weekend)
    if not df.empty and "day_type" in df.columns:
        df = df[df["day_type"] == target_day_type]

    # 3. Lọc theo khung giờ phù hợp
    time_window_relaxed = False
    if not df.empty:
        if strict_time_window:
            ref_times = [
                classify_time_window(ts)
                if (ts := first_valid_vn_dt(row, "target_arrival_at", "ended_at", "started_at", "created_at"))
                else None
                for _, row in df.iterrows()
            ]
            df = df.copy()
            df["_time_window"] = ref_times
            window_df = df[df["_time_window"] == target_window]
            if len(window_df) > 0:
                df = window_df
            elif relax_time_window_if_empty:
                time_window_relaxed = True
            else:
                df = window_df
        else:
            time_window_relaxed = True

    sample_count = int(len(df))
    median_minutes: float | None = None
    p90_minutes: float | None = None
    buffer_minutes: float = 0.0

    if sample_count > 0:
        median_minutes = round(float(df["actual_minutes"].median()), 2)
        p90_minutes = round(float(df["actual_minutes"].quantile(0.90)), 2)
        buffer_minutes = round(max(0.0, p90_minutes - median_minutes), 2)

    enough_samples = sample_count >= threshold
    if enough_samples:
        used_fallback = False
        chosen_minutes = p90_minutes if travel_mode == "exam" else median_minutes
        assert chosen_minutes is not None
        metric_name = "Phân vị 90 (P90)" if travel_mode == "exam" else "Trung vị (P50)"
        window_desc = "mọi khung giờ" if time_window_relaxed else TIME_WINDOW_LABELS[target_window]
        basis_label = (
            f"Dựa trên {sample_count} chuyến lịch sử tương tự "
            f"({window_desc}, {'Ngày thường' if target_day_type == 'weekday' else 'Cuối tuần'})"
        )
    else:
        used_fallback = True
        chosen_minutes = round(float(graph_estimated_minutes), 2)
        metric_name = "Ước tính từ đồ thị"
        basis_label = (
            f"Chưa đủ mẫu lịch sử ({sample_count}/{threshold} chuyến) — "
            f"đang dùng thời gian ước tính từ đồ thị ({chosen_minutes:.1f} phút)."
        )

    # Giờ nên đi = giờ cần có mặt - thời lượng theo chế độ (làm tròn lên theo phút nếu có phần lẻ để an toàn đến đúng giờ)
    subtract_minutes = math.ceil(chosen_minutes) if not math.isclose(chosen_minutes, round(chosen_minutes), abs_tol=1e-6) else int(round(chosen_minutes))
    recommended_dt = target_dt - timedelta(minutes=subtract_minutes)
    crossed_previous_day = recommended_dt.date() < target_dt.date()

    # Chuẩn bị danh sách quan sát chi tiết để M10 vẽ biểu đồ từ CÙNG nguồn dữ liệu
    observations: list[dict[str, Any]] = []
    if sample_count > 0:
        sort_col = "started_at" if "started_at" in df.columns else "id"
        df_sorted = df.sort_values(sort_col, na_position="last") if sort_col in df.columns else df
        for idx_obs, (_, row) in enumerate(df_sorted.iterrows(), start=1):
            ts = first_valid_vn_dt(row, "started_at", "ended_at", "created_at")
            observations.append(
                {
                    "index": idx_obs,
                    "trip_id": int(row["id"]) if "id" in row and pd.notna(row["id"]) else idx_obs,
                    "date_label": ts.strftime("%d/%m %H:%M") if ts else f"Chuyến #{idx_obs}",
                    "actual_minutes": round(float(row["actual_minutes"]), 2),
                    "planned_minutes": round(float(row["planned_minutes"]), 2)
                    if "planned_minutes" in row and pd.notna(row["planned_minutes"])
                    else None,
                    "wait_minutes": round(float(row["wait_minutes"]), 2)
                    if "wait_minutes" in row and pd.notna(row["wait_minutes"])
                    else None,
                    "actual_fare_vnd": int(row["actual_fare_vnd"])
                    if "actual_fare_vnd" in row and pd.notna(row["actual_fare_vnd"])
                    else None,
                    "data_source": str(row.get("data_source", "real")),
                    "notes": str(row.get("notes") or ""),
                }
            )

    return {
        "travel_mode": travel_mode,
        "travel_mode_label": "Hôm nay đi thi" if travel_mode == "exam" else "Ngày thường",
        "day_type": target_day_type,
        "time_window": target_window,
        "time_window_label": TIME_WINDOW_LABELS[target_window],
        "target_arrival_at": target_dt,
        "recommended_departure_at": recommended_dt,
        "recommended_departure_str": recommended_dt.strftime("%H:%M"),
        "recommended_departure_date_str": recommended_dt.strftime("%d/%m/%Y"),
        "target_arrival_str": target_dt.strftime("%H:%M"),
        "crossed_previous_day": crossed_previous_day,
        "chosen_minutes": chosen_minutes,
        "subtract_minutes": subtract_minutes,
        "graph_estimated_minutes": round(float(graph_estimated_minutes), 2),
        "median_minutes": median_minutes,
        "p90_minutes": p90_minutes,
        "buffer_minutes": buffer_minutes,
        "sample_count": sample_count,
        "threshold_required": threshold,
        "used_fallback": used_fallback,
        "metric_name": metric_name,
        "basis_label": basis_label,
        "matched_by": matched_by,
        "time_window_relaxed": time_window_relaxed,
        "observations": observations,
    }


def advise_departure_from_db(
    engine: Engine,
    user_id: int,
    target_arrival: datetime,
    graph_estimated_minutes: float,
    travel_mode: str = "normal",
    route_signature: str | None = None,
    origin_stop_code: str | None = None,
    dest_stop_code: str | None = None,
    include_demo_samples: bool = True,
    min_samples_normal: int = MIN_SAMPLES_NORMAL,
    min_samples_exam: int = MIN_SAMPLES_EXAM,
    strict_time_window: bool = True,
    relax_time_window_if_empty: bool = False,
) -> dict[str, Any]:
    """Đọc nhật ký chuyến hoàn tất từ PostgreSQL/SQLAlchemy và tính gợi ý giờ xuất phát."""
    conditions = [trips.c.user_id == user_id, trips.c.status == "completed"]
    if not include_demo_samples:
        conditions.append(trips.c.data_source == "real")

    with engine.connect() as conn:
        rows = conn.execute(select(trips).where(and_(*conditions))).mappings().all()

    df = pd.DataFrame([dict(r) for r in rows])
    advice = compute_departure_advice_from_df(
        df_completed=df,
        target_arrival=target_arrival,
        graph_estimated_minutes=graph_estimated_minutes,
        travel_mode=travel_mode,
        route_signature=route_signature,
        origin_stop_code=origin_stop_code,
        dest_stop_code=dest_stop_code,
        min_samples_normal=min_samples_normal,
        min_samples_exam=min_samples_exam,
        strict_time_window=strict_time_window,
        relax_time_window_if_empty=relax_time_window_if_empty,
    )
    advice["includes_demo_samples"] = include_demo_samples
    advice["demo_sample_count"] = sum(
        1 for o in advice["observations"] if o.get("data_source") == "demo_sample"
    )
    advice["real_sample_count"] = sum(
        1 for o in advice["observations"] if o.get("data_source") == "real"
    )
    return advice
