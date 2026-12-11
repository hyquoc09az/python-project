"""Học máy mở rộng (scikit-learn): Hồi quy dự đoán thời lượng chuyến và đánh giá MAE so với trung vị lịch sử."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from src.db import to_vn_tz

MIN_TRIPS_FOR_ML = 10


def _prepare_ml_dataframe(df_completed: pd.DataFrame) -> pd.DataFrame:
    if df_completed is None or df_completed.empty:
        return pd.DataFrame()
    df = df_completed.copy()
    if "status" in df.columns:
        df = df[df["status"] == "completed"]
    df = df[pd.to_numeric(df["actual_minutes"], errors="coerce").notna()].copy()
    df["actual_minutes"] = df["actual_minutes"].astype(float)

    timestamps = []
    for _, row in df.iterrows():
        ts = row.get("started_at") or row.get("created_at")
        if isinstance(ts, str):
            ts = datetime.fromisoformat(ts)
        ts = to_vn_tz(ts) if isinstance(ts, datetime) else None
        timestamps.append(ts)

    df["_ts"] = timestamps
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
