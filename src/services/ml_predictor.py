"""Học máy mở rộng (scikit-learn): Hồi quy dự đoán thời lượng chuyến và đánh giá MAE so với trung vị lịch sử."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from src.db import first_valid_vn_dt

MIN_TRIPS_FOR_ML = 10


def _prepare_ml_dataframe(df_completed: pd.DataFrame) -> pd.DataFrame:
    if df_completed is None or df_completed.empty:
        return pd.DataFrame()
    df = df_completed.copy()
    if "status" in df.columns:
        df = df[df["status"] == "completed"]
    df = df[pd.to_numeric(df["actual_minutes"], errors="coerce").notna()].copy()
    df["actual_minutes"] = df["actual_minutes"].astype(float)

    df["_ts"] = [
        first_valid_vn_dt(row, "started_at", "created_at")
        for _, row in df.iterrows()
    ]
    df = df[df["_ts"].notna()].sort_values("_ts").reset_index(drop=True)
    if df.empty:
        return df

    df["route_key"] = (
        df["route_signature"].fillna(df["primary_route_code"]).fillna("UNKNOWN").astype(str)
    )
    df["departure_hour"] = df["_ts"].apply(lambda d: d.hour + d.minute / 60.0)
    df["day_of_week"] = df["_ts"].apply(lambda d: d.weekday())
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
    return df


def evaluate_duration_regression(df_completed: pd.DataFrame) -> dict[str, Any]:
    """
    Huấn luyện mô hình hồi quy Ridge dự đoán actual_minutes từ:
    - tuyến (route_key)
    - giờ xuất phát (departure_hour)
    - ngày trong tuần (day_of_week, is_weekend)
    Đánh giá theo thứ tự thời gian (70% chuyến đầu train, 30% chuyến sau test)
    bằng MAE và so sánh với baseline trung vị lịch sử.
    """
    df = _prepare_ml_dataframe(df_completed)
    n = len(df)
    if n < MIN_TRIPS_FOR_ML:
        return {
            "ready": False,
            "sample_count": n,
            "min_required": MIN_TRIPS_FOR_ML,
            "message": f"Cần tối thiểu {MIN_TRIPS_FOR_ML} chuyến đã hoàn tất để đánh giá hồi quy (hiện có {n}).",
        }

    split_idx = max(1, int(n * 0.7))
    if split_idx >= n:
        split_idx = n - 1
    train_df = df.iloc[:split_idx].copy()
    test_df = df.iloc[split_idx:].copy()

    features = ["route_key", "departure_hour", "day_of_week", "is_weekend"]
    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), ["route_key"]),
            ("num", "passthrough", ["departure_hour", "day_of_week", "is_weekend"]),
        ]
    )
    pipeline = Pipeline(
        steps=[
            ("prep", preprocessor),
            ("model", Ridge(alpha=1.0)),
        ]
    )
    pipeline.fit(train_df[features], train_df["actual_minutes"])
    y_true = test_df["actual_minutes"].to_numpy()
    y_pred_ml = np.maximum(0.0, pipeline.predict(test_df[features]))

    # Baseline trung vị theo từng tuyến trên tập train (fallback trung vị toàn train)
    global_median = float(train_df["actual_minutes"].median())
    route_medians = train_df.groupby("route_key")["actual_minutes"].median().to_dict()
    y_pred_baseline = np.array(
        [route_medians.get(rk, global_median) for rk in test_df["route_key"]],
        dtype=float,
    )

    mae_ml = round(float(mean_absolute_error(y_true, y_pred_ml)), 2)
    mae_baseline = round(float(mean_absolute_error(y_true, y_pred_baseline)), 2)

    return {
        "ready": True,
        "sample_count": n,
        "train_count": len(train_df),
        "test_count": len(test_df),
        "mae_ml": mae_ml,
        "mae_baseline_median": mae_baseline,
        "improvement_minutes": round(mae_baseline - mae_ml, 2),
        "model_name": "Ridge Regression (scikit-learn)",
        "pipeline": pipeline,
        "message": (
            f"MAE mô hình hồi quy: {mae_ml:.2f} phút vs Baseline trung vị: {mae_baseline:.2f} phút "
            f"(trên {len(test_df)} chuyến ghi nhận về sau)."
        ),
    }


def predict_trip_duration(
    df_completed: pd.DataFrame,
    route_key: str,
    departure_dt: Any,
) -> dict[str, Any]:
    """
    Dùng mô hình Ridge Regression huấn luyện trên toàn bộ chuyến hoàn tất của người dùng
    để dự đoán thời lượng cho chuyến sắp đi và đếm số lần trễ trong 10 chuyến gần nhất.
    """
    df = _prepare_ml_dataframe(df_completed)
    n = len(df)

    # Đếm số chuyến bị trễ trong tối đa 10 chuyến gần nhất (ưu tiên cùng tuyến nếu có >= 3 mẫu)
    recent_pool = df[df["route_key"] == str(route_key)] if (not df.empty and route_key) else pd.DataFrame()
    scope_label = "cùng tuyến"
    if len(recent_pool) < 3:
        recent_pool = df
        scope_label = "gần đây"
    recent = recent_pool.tail(10)
    recent_total = int(len(recent))
    late_count = 0
    if recent_total > 0:
        for _, row in recent.iterrows():
            planned = pd.to_numeric(row.get("planned_minutes"), errors="coerce")
            actual = float(row["actual_minutes"])
            ended = first_valid_vn_dt(row, "ended_at")
            target = first_valid_vn_dt(row, "target_arrival_at")
            rec_dep = first_valid_vn_dt(row, "recommended_departure_at")
            if target is not None and ended is not None and (rec_dep is None or target > rec_dep):
                if ended > target:
                    late_count += 1
            elif pd.notna(planned) and actual > float(planned) + 3.0:
                late_count += 1

    if n < MIN_TRIPS_FOR_ML or departure_dt is None:
        return {
            "ready": False,
            "predicted_minutes": None,
            "sample_count": n,
            "recent_total": recent_total,
            "recent_late_count": late_count,
            "recent_scope": scope_label,
        }

    features = ["route_key", "departure_hour", "day_of_week", "is_weekend"]
    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), ["route_key"]),
            ("num", "passthrough", ["departure_hour", "day_of_week", "is_weekend"]),
        ]
    )
    pipeline = Pipeline(
        steps=[
            ("prep", preprocessor),
            ("model", Ridge(alpha=1.0)),
        ]
    )
    pipeline.fit(df[features], df["actual_minutes"])

    dep_hour = departure_dt.hour + departure_dt.minute / 60.0
    dow = departure_dt.weekday()
    x_pred = pd.DataFrame(
        [
            {
                "route_key": str(route_key or "UNKNOWN"),
                "departure_hour": dep_hour,
                "day_of_week": dow,
                "is_weekend": int(dow >= 5),
            }
        ]
    )
    pred_min = round(float(max(1.0, pipeline.predict(x_pred)[0])), 1)
    return {
        "ready": True,
        "predicted_minutes": pred_min,
        "sample_count": n,
        "recent_total": recent_total,
        "recent_late_count": late_count,
        "recent_scope": scope_label,
    }
