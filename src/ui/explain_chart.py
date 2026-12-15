"""M10: Biểu đồ Plotly giải thích mục 'Vì sao chọn giờ này?' từ cùng kết quả tính toán M09."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from src.ui.theme import get_theme_mode, get_tokens, plotly_theme_layout


def build_departure_explanation_figure(
    advice: dict[str, Any],
    theme_mode: str | None = None,
) -> go.Figure:
    """
    Vẽ biểu đồ Plotly giải thích giờ xuất phát theo hệ màu Urban Eco-Wayfinding:
    - Các chuyến lịch sử tương tự (chạm xem chi tiết ngày, phút thực tế, nguồn dữ liệu).
    - Đường trung vị (Ngày thường) và mốc P90 (Hôm nay đi thi).
    - Phần dự phòng (buffer = P90 - trung vị).
    - Tự động thích ứng 3 chế độ Sáng Tiêu chuẩn / Tối Dịu Mắt / Gọn & Rõ.
    """
    active_mode = theme_mode or get_theme_mode()
    tk = get_tokens(active_mode)
    c = tk["colors"]
    tm = c["transitModes"]
    p_layout = plotly_theme_layout(active_mode)

    observations = advice.get("observations", [])
    median_min = advice.get("median_minutes")
    p90_min = advice.get("p90_minutes")
    chosen_min = advice["chosen_minutes"]
    graph_min = advice["graph_estimated_minutes"]
    travel_mode = advice["travel_mode"]
    used_fallback = advice["used_fallback"]

    fig = go.Figure()

    if observations:
        x_labels = [o["date_label"] for o in observations]
        y_vals = [o["actual_minutes"] for o in observations]
        colors = [
            tm["standardBus"]["fill"] if o.get("data_source") == "real" else c["textMuted"]
            for o in observations
        ]
        hover_texts = []
        for o in observations:
            src_lbl = "Nhật ký thực tế" if o.get("data_source") == "real" else "Dữ liệu minh họa"
            wait_txt = f"<br>Chờ xe: {o['wait_minutes']} phút" if o.get("wait_minutes") is not None else ""
            note_txt = f"<br>Ghi chú: {o['notes']}" if o.get("notes") else ""
            hover_texts.append(
                f"<b>{o['date_label']}</b><br>"
                f"Thời lượng thực tế: <b>{o['actual_minutes']:.1f} phút</b>"
                f"{wait_txt}<br>Nguồn: {src_lbl}{note_txt}"
            )

        fig.add_trace(
            go.Scatter(
                x=x_labels,
                y=y_vals,
                mode="markers+lines",
                name="Chuyến tương tự đã đi",
                marker=dict(size=11, color=colors, line=dict(width=1.8, color=c["bgSurface"])),
                line=dict(color=c["borderDefault"], width=2),
                hovertemplate="%{text}<extra></extra>",
                text=hover_texts,
            )
        )

        # Vùng dự phòng (P50 -> P90) dùng tông Vàng Lúa Chín (#EAB308) bán trong suốt
        if median_min is not None and p90_min is not None and p90_min > median_min:
            fig.add_hrect(
                y0=median_min,
                y1=p90_min,
                fillcolor="rgba(234, 179, 8, 0.22)",
                line_width=0,
                annotation_text=f"Dự phòng +{p90_min - median_min:.1f} phút",
                annotation_position="top right",
                annotation_font=dict(size=12, color=c["harvestText"]),
            )

        if median_min is not None:
            is_active = (not used_fallback) and travel_mode == "normal"
            fig.add_hline(
                y=median_min,
                line_dash="solid" if is_active else "dash",
                line_width=3 if is_active else 2.0,
                line_color=c["brandPrimary"],
                annotation_text=(
                    f"Ngày thường (Trung vị): {median_min:.0f} phút"
                    + (" ★ Đang dùng" if is_active else "")
                ),
                annotation_position="bottom left",
                annotation_font=dict(size=12, color=c["brandPrimary"]),
            )

        if p90_min is not None:
            is_active = (not used_fallback) and travel_mode == "exam"
            fig.add_hline(
                y=p90_min,
                line_dash="solid" if is_active else "dot",
                line_width=3 if is_active else 2.0,
                line_color=c["accentActionOrange"],
                annotation_text=(
                    f"Đi sớm cho chắc (P90): {p90_min:.0f} phút"
                    + (" ★ Đang dùng" if is_active else "")
                ),
                annotation_position="top left",
                annotation_font=dict(size=12, color=c["accentActionOrange"]),
            )
    else:
        fig.add_trace(
            go.Bar(
                x=["Ước tính từ đồ thị"],
                y=[graph_min],
                name="Ước tính định tuyến",
                marker_color=c["brandPrimary"],
                width=[0.4],
                hovertemplate="Ước tính từ đồ thị: <b>%{y:.1f} phút</b><extra></extra>",
            )
        )

    if used_fallback and observations:
        fig.add_hline(
            y=graph_min,
            line_dash="solid",
            line_width=3,
            line_color=c["brandPrimary"],
            annotation_text=f"Ước tính đồ thị (Đang dùng): {graph_min:.1f} phút",
            annotation_position="top left",
            annotation_font=dict(size=12, color=c["brandPrimary"]),
        )

    title_text = (
        f"Vì sao nên xuất phát lúc {advice['recommended_departure_str']}? "
        f"(Áp dụng: {chosen_min:.1f} phút · n={advice['sample_count']})"
    )

    fig.update_layout(
        title=dict(text=title_text, font=dict(size=15, color=c["textPrimary"])),
        xaxis_title="Các chuyến tương tự",
        yaxis_title="Thời lượng (phút)",
        hovermode="closest",
        height=350,
        margin=dict(l=44, r=20, t=58, b=48),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        **p_layout,
    )
    return fig
