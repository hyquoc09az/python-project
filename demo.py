"""Chạy demo và kiểm kê dữ liệu định tuyến trên dòng lệnh."""

import argparse
import sys
from pathlib import Path

from src.route_demo import run_demo


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Sài Gòn – Di Chuyển Xanh")
    parser.add_argument("--feature", choices=["route"], help=argparse.SUPPRESS)
    parser.add_argument("--route-case", choices=["multimodal", "metro", "transfer", "choices", "pilot"],
                        default="multimodal")
    parser.add_argument("--criterion", choices=["time", "transfers", "fare"], default="time")
    parser.add_argument("--start", help="Mã điểm đi trong đồ thị")
    parser.add_argument("--goal", help="Mã điểm đến trong đồ thị")
    parser.add_argument("--period", choices=["morning_peak", "off_peak", "evening_peak"], default="morning_peak")
    parser.add_argument("--weather", choices=["dry", "rain", "heavy_rain"], default="rain")
    parser.add_argument("--inventory", action="store_true", help="Kiểm kê CSV thứ tự trạm buýt")
    run_demo(Path(__file__).resolve().parent, parser.parse_args())


if __name__ == "__main__":
    main()
