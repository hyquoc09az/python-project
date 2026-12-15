"""Hệ thống Theme Giao Diện 'Đồng Xanh Minh Bạch' (Harvest Daylight · WCAG 2.2 AA/AAA)."""

from __future__ import annotations

import json
from html import escape
from typing import Any

import streamlit as st
import streamlit.components.v1 as components

THEME_MODE_LABELS: dict[str, str] = {
    "daylightStandard": "🌾 Đồng Xanh (Sáng)",
    "nightCommuteDark": "🌙 Tối Dịu Mắt",
    "easyViewHighContrast": "🔆 Chữ Lớn & Rõ",
}

THEME_MODE_SHORT: dict[str, str] = {
    "daylightStandard": "🌾 Sáng",
    "nightCommuteDark": "🌙 Tối",
    "easyViewHighContrast": "🔆 Chữ lớn",
}

ELECTRIC_BUS_REFS: set[str] = {
    "153", "154", "155", "156V", "157", "158", "159", "160",
    "161", "162", "163", "164", "165", "166", "167", "168",
    "169", "170", "171", "172", "D4", "GRP",
}

DESIGN_TOKENS: dict[str, Any] = {
    "themeName": "Urban Eco-Wayfinding (VN Transit)",
    "paletteName": "Đồng Xanh Minh Bạch (Harvest Daylight)",
    "typography": {
        "fontFamilyPrimary": "'Be Vietnam Pro', system-ui, -apple-system, 'Segoe UI', Roboto, 'Noto Sans', sans-serif",
        "fontFamilyAccessibleAlt": "'Be Vietnam Pro', 'Lexend', system-ui, sans-serif",
        "numericVariant": "tabular-nums",
        "scale": {
            "standard": {
                "etaDisplay": {"size": "1.625rem", "weight": 700, "lineHeight": 1.25},
                "heading": {"size": "1.25rem", "weight": 700, "lineHeight": 1.35},
                "body": {"size": "1rem", "weight": 400, "lineHeight": 1.55},
                "caption": {"size": "0.875rem", "weight": 500, "lineHeight": 1.4},
            },
            "easyView": {
                "etaDisplay": {"size": "2rem", "weight": 700, "lineHeight": 1.3},
                "heading": {"size": "1.5rem", "weight": 700, "lineHeight": 1.38},
                "body": {"size": "1.1875rem", "weight": 500, "lineHeight": 1.55},
                "caption": {"size": "1rem", "weight": 500, "lineHeight": 1.48},
            },
        },
    },
    "ergonomics": {
        "standard": {
            "touchTargetMin": "48px",
            "ctaHeight": "52px",
            "targetGapMin": "12px",
            "borderWidth": "1.5px",
            "radiusCard": "12px",
            "radiusControl": "10px",
        },
        "easyView": {
            "touchTargetMin": "60px",
            "ctaHeight": "60px",
            "targetGapMin": "16px",
            "borderWidth": "2px",
            "radiusCard": "12px",
            "radiusControl": "10px",
        },
    },
    "modes": {
        "daylightStandard": {
            "bgCanvas": "#F5F6F1",
            "bgSurface": "#FFFFFF",
            "bgSurfaceSubtle": "#F5F6F1",
            "textPrimary": "#162019",
            "textSecondary": "#435247",
            "textMuted": "#435247",
            "borderDefault": "#70826E",
            "borderSubtle": "#CBD5C9",
            "brandPrimary": "#1B6B3A",
            "brandPrimaryHover": "#14532D",
            "brandOnPrimary": "#FFFFFF",
            "brandPrimarySoft": "#E8F5EC",
            "brandOnPrimarySoft": "#14532D",
            "accentWayfinding": "#FEF7DC",
            "accentOnWayfinding": "#78350F",
            "accentWayfindingBorder": "#EAB308",
            "accentActionOrange": "#C2410C",
            "accentActionOrangeHover": "#9A3412",
            "accentActionOrangeSoft": "#FFF0E6",
            "accentOnActionOrange": "#FFFFFF",
            "harvestGold": "#EAB308",
            "harvestBg": "#FEF7DC",
            "harvestText": "#78350F",
            "semanticSuccessBg": "#E6F4EC",
            "semanticSuccessText": "#146C43",
            "semanticWarningBg": "#FFF0E6",
            "semanticWarningText": "#9A3412",
            "semanticErrorBg": "#FEE2E2",
            "semanticErrorText": "#B91C1C",
            "semanticInfoBg": "#E8F2FC",
            "semanticInfoText": "#0058B3",
            "transitModes": {
                "standardBus": {"fill": "#0058B3", "ink": "#FFFFFF", "prefix": "B"},
                "electricBus": {"fill": "#1B6B3A", "ink": "#FFFFFF", "prefix": "E"},
                "metro": {"fill": "#C2410C", "ink": "#FFFFFF", "prefix": "M"},
                "waterbus": {"fill": "#6D28D9", "ink": "#FFFFFF", "prefix": "W"},
                "feederBrt": {"fill": "#EAB308", "ink": "#162019", "casing": "#78350F", "prefix": "F"},
                "walkBike": {"fill": "#435247", "ink": "#FFFFFF", "prefix": "🚶"},
            },
        },
        "nightCommuteDark": {
            "bgCanvas": "#0D1317",
            "bgSurface": "#141D18",
            "bgSurfaceSubtle": "#1C2922",
            "textPrimary": "#F2F5F1",
            "textSecondary": "#CBD8CE",
            "textMuted": "#A3B4A8",
            "borderDefault": "#7C9182",
            "borderSubtle": "#2C3E32",
            "brandPrimary": "#34D399",
            "brandPrimaryHover": "#10B981",
            "brandOnPrimary": "#062519",
            "brandPrimarySoft": "#103824",
            "brandOnPrimarySoft": "#BBF7D0",
            "accentWayfinding": "#FDE047",
            "accentOnWayfinding": "#162019",
            "accentWayfindingBorder": "#EAB308",
            "accentActionOrange": "#FB923C",
            "accentActionOrangeHover": "#F97316",
            "accentActionOrangeSoft": "#3B1B0B",
            "accentOnActionOrange": "#1C0A02",
            "harvestGold": "#FACC15",
            "harvestBg": "#362A08",
            "harvestText": "#FEF08A",
            "semanticSuccessBg": "#0D3522",
            "semanticSuccessText": "#86EFAC",
            "semanticWarningBg": "#3B1F0A",
            "semanticWarningText": "#FDBA74",
            "semanticErrorBg": "#451212",
            "semanticErrorText": "#FECACA",
            "semanticInfoBg": "#0C2B4E",
            "semanticInfoText": "#93C5FD",
            "transitModes": {
                "standardBus": {"fill": "#60A5FA", "ink": "#08203E", "prefix": "B"},
                "electricBus": {"fill": "#34D399", "ink": "#062519", "prefix": "E"},
                "metro": {"fill": "#FB923C", "ink": "#290F04", "prefix": "M"},
                "waterbus": {"fill": "#C084FC", "ink": "#2E1065", "prefix": "W"},
                "feederBrt": {"fill": "#FDE047", "ink": "#162019", "casing": "#78350F", "prefix": "F"},
                "walkBike": {"fill": "#CBD8CE", "ink": "#162019", "prefix": "🚶"},
            },
        },
        "easyViewHighContrast": {
            "bgCanvas": "#F5F6F1",
            "bgSurface": "#FFFFFF",
            "bgSurfaceSubtle": "#F5F6F1",
            "textPrimary": "#162019",
            "textSecondary": "#162019",
            "textMuted": "#435247",
            "borderDefault": "#162019",
            "borderSubtle": "#70826E",
            "brandPrimary": "#14532D",
            "brandPrimaryHover": "#0F3F22",
            "brandOnPrimary": "#FFFFFF",
            "brandPrimarySoft": "#E8F5EC",
            "brandOnPrimarySoft": "#14532D",
            "accentWayfinding": "#FEF7DC",
            "accentOnWayfinding": "#78350F",
            "accentWayfindingBorder": "#78350F",
            "accentActionOrange": "#9A3412",
            "accentActionOrangeHover": "#7C2D12",
            "accentActionOrangeSoft": "#FFF0E6",
            "accentOnActionOrange": "#FFFFFF",
            "harvestGold": "#EAB308",
            "harvestBg": "#FEF7DC",
            "harvestText": "#78350F",
            "semanticSuccessBg": "#E6F4EC",
            "semanticSuccessText": "#14532D",
            "semanticWarningBg": "#FFF0E6",
            "semanticWarningText": "#9A3412",
            "semanticErrorBg": "#FEE2E2",
            "semanticErrorText": "#991B1B",
            "semanticInfoBg": "#E8F2FC",
            "semanticInfoText": "#004488",
            "transitModes": {
                "standardBus": {"fill": "#004488", "ink": "#FFFFFF", "prefix": "B"},
                "electricBus": {"fill": "#004D38", "ink": "#FFFFFF", "prefix": "E"},
                "metro": {"fill": "#9A3412", "ink": "#FFFFFF", "prefix": "M"},
                "waterbus": {"fill": "#581C87", "ink": "#FFFFFF", "prefix": "W"},
                "feederBrt": {"fill": "#EAB308", "ink": "#162019", "casing": "#162019", "prefix": "F"},
                "walkBike": {"fill": "#162019", "ink": "#FFFFFF", "prefix": "🚶"},
            },
        },
    },
}


def get_theme_mode() -> str:
    """Đọc chế độ hiển thị hiện tại từ session_state (an toàn khi chạy test ngoài Streamlit)."""
    try:
        mode = st.session_state.get("ui_theme_mode", "daylightStandard")
        if mode in DESIGN_TOKENS["modes"]:
            return str(mode)
    except Exception:
        pass
    return "daylightStandard"


def get_tokens(mode: str | None = None) -> dict[str, Any]:
    active = mode if mode in DESIGN_TOKENS["modes"] else get_theme_mode()
    is_easy = active == "easyViewHighContrast"
    scale_key = "easyView" if is_easy else "standard"
    return {
        "mode": active,
        "is_dark": active == "nightCommuteDark",
        "is_easy": is_easy,
        "colors": DESIGN_TOKENS["modes"][active],
        "scale": DESIGN_TOKENS["typography"]["scale"][scale_key],
        "ergo": DESIGN_TOKENS["ergonomics"][scale_key],
        "font": (
            DESIGN_TOKENS["typography"]["fontFamilyAccessibleAlt"]
            if is_easy
            else DESIGN_TOKENS["typography"]["fontFamilyPrimary"]
        ),
    }


def is_electric_bus(route_code: str | None) -> bool:
    if not route_code:
        return False
    base = str(route_code).split("_")[0].strip().upper()
    return base in ELECTRIC_BUS_REFS


def transit_style(
    mode: str,
    route_code: str | None = None,
    theme_mode: str | None = None,
) -> dict[str, str]:
    """Mã hóa 3 lớp (Màu sắc an toàn mù màu + Tiền tố chữ B/E/M/🚶 + Kiểu nét bản đồ)."""
    tm = get_tokens(theme_mode)["colors"]["transitModes"]
    if mode == "metro":
        spec = tm["metro"]
        return {
            "fill": spec["fill"],
            "ink": spec["ink"],
            "casing": "#FFFFFF",
            "prefix": "M",
            "label": "Metro số 1",
            "dash": "",
            "weight": "7",
        }
    if mode == "walk":
        spec = tm["walkBike"]
        return {
            "fill": spec["fill"],
            "ink": spec["ink"],
            "casing": "#FFFFFF",
            "prefix": "🚶",
            "label": "Đi bộ",
            "dash": "3, 9",
            "weight": "4",
        }
    if is_electric_bus(route_code):
        spec = tm["electricBus"]
        return {
            "fill": spec["fill"],
            "ink": spec["ink"],
            "casing": "#FFFFFF",
            "prefix": "E",
            "label": "Buýt điện",
            "dash": "",
            "weight": "6",
        }
    spec = tm["standardBus"]
    return {
        "fill": spec["fill"],
        "ink": spec["ink"],
        "casing": "#FFFFFF",
        "prefix": "B",
        "label": "Xe buýt",
        "dash": "",
        "weight": "6",
    }


def transit_badge_html(
    mode: str,
    route_code: str | None = None,
    text: str | None = None,
    theme_mode: str | None = None,
) -> str:
    """Thẻ viên thuốc mã tuyến chuẩn Mã hóa Ba lớp (WCAG AA/AAA, tabular-nums)."""
    st_info = transit_style(mode, route_code, theme_mode)
    label = text or (
        "Metro 1"
        if mode == "metro"
        else f"{st_info['label']} {str(route_code).split('_')[0]}" if route_code else st_info["label"]
    )
    prefix_box = (
        f'<span style="display:inline-grid;place-items:center;min-width:22px;height:22px;'
        f'border-radius:6px;background:rgba(255,255,255,0.22);font-weight:800;font-size:12px;'
        f'padding:0 5px">{escape(st_info["prefix"])}</span>'
    )
    border_css = f"2px solid {st_info['ink']}" if get_tokens(theme_mode)["is_easy"] else "1px solid transparent"
    return (
        f'<span style="display:inline-flex;align-items:center;gap:6px;background:{st_info["fill"]};'
        f'color:{st_info["ink"]};border:{border_css};border-radius:8px;padding:5px 11px 5px 6px;'
        f'font-size:14px;font-weight:700;font-variant-numeric:tabular-nums;line-height:1.25">'
        f'{prefix_box}<span>{escape(label)}</span></span>'
    )


def wayfinding_strip_html(
    icon: str,
    headline: str,
    subtext: str = "",
    theme_mode: str | None = None,
) -> str:
    """Dải Chỉ Dẫn Vàng Rơm & Vàng Lúa Chín (WCAG AAA 8.45:1) nổi bật bước hành động trọng tâm."""
    tk = get_tokens(theme_mode)
    c = tk["colors"]
    sub_html = (
        f'<div style="font-size:14px;font-weight:500;margin-top:4px;line-height:1.45;opacity:0.95">'
        f'{escape(subtext)}</div>'
        if subtext
        else ""
    )
    return (
        f'<div class="sg-wayfinding" style="background:{c["accentWayfinding"]};color:{c["accentOnWayfinding"]};'
        f'border:1.5px solid {c["accentWayfindingBorder"]};border-left:5px solid {c["accentActionOrange"]};'
        f'border-radius:12px;padding:13px 16px;margin:10px 0;font-variant-numeric:tabular-nums">'
        f'<div style="font-size:{tk["scale"]["body"]["size"]};font-weight:700;line-height:1.38">'
        f'{escape(icon)} {escape(headline)}</div>{sub_html}</div>'
    )


def plotly_theme_layout(theme_mode: str | None = None) -> dict[str, Any]:
    """Chuẩn hóa biểu đồ Plotly theo bảng màu Đồng Xanh Minh Bạch (Sáng / Tối / Chữ lớn)."""
    tk = get_tokens(theme_mode)
    c = tk["colors"]
    grid_color = c["borderSubtle"] if tk["is_dark"] else "#E2E8DF"
    return {
        "template": "plotly_dark" if tk["is_dark"] else "plotly_white",
        "paper_bgcolor": c["bgSurface"],
        "plot_bgcolor": c["bgSurface"],
        "font": {
            "family": "Be Vietnam Pro, Segoe UI, sans-serif",
            "color": c["textPrimary"],
            "size": 14 if tk["is_easy"] else 13,
        },
        "xaxis": {"gridcolor": grid_color, "linecolor": c["borderDefault"], "tickfont": {"color": c["textSecondary"]}},
        "yaxis": {"gridcolor": grid_color, "linecolor": c["borderDefault"], "tickfont": {"color": c["textSecondary"]}},
        "hoverlabel": {
            "bgcolor": c["bgCanvas"],
            "bordercolor": c["borderDefault"],
            "font": {"color": c["textPrimary"]},
        },
    }


def render_theme_switcher() -> str:
    """Dropdown chọn chế độ hiển thị (Đồng Xanh Sáng / Tối Dịu Mắt / Chữ Lớn & Rõ)."""
    options = list(THEME_MODE_LABELS.keys())
    current = get_theme_mode()
    if current not in options:
        current = options[0]
    st.session_state.setdefault("ui_theme_mode", current)
    chosen = st.selectbox(
        "Chế độ hiển thị",
        options=options,
        format_func=lambda k: THEME_MODE_LABELS[k],
        key="ui_theme_mode",
        label_visibility="collapsed",
        filter_mode=None,
        width="stretch",
    )
    return str(chosen or current)


_POPUP_DEFAULT_TITLES: dict[str, str] = {
    "success": "✅ Thông báo thành công",
    "info": "ℹ️ Thông báo",
    "warning": "⚠️ Lưu ý",
    "error": "❌ Không thực hiện được",
}


def push_action_popup(
    level: str,
    message: str,
    title: str | None = None,
    nav_page: str | None = None,
    nav_label: str | None = None,
) -> None:
    """Đưa thông báo thao tác vào hàng đợi để bật pop-up ngay sau st.rerun()."""
    st.session_state["sg_action_popup"] = {
        "level": level,
        "message": message,
        "title": title or _POPUP_DEFAULT_TITLES.get(level, "🔔 Thông báo"),
        "nav_page": nav_page,
        "nav_label": nav_label,
    }


def _go_popup_nav(target_page: str) -> None:
    st.session_state["nav_page"] = target_page


def _rerun_app() -> None:
    try:
        st.rerun(scope="app")
    except TypeError:
        st.rerun()


if hasattr(st, "dialog"):
    @st.dialog("🔔 Thông báo")
    def _action_popup_dialog(
        level: str,
        message: str,
        title: str,
        nav_page: str | None = None,
        nav_label: str | None = None,
    ) -> None:
        if title:
            st.markdown(f"#### {title}")
        if level == "success":
            st.success(message)
        elif level == "warning":
            st.warning(message)
        elif level == "error":
            st.error(message)
        else:
            st.info(message)

        if nav_page and nav_label:
            c1, c2 = st.columns(2)
            with c1:
                if st.button(
                    nav_label,
                    key="sg_popup_nav_btn",
                    type="primary",
                    width="stretch",
                ):
                    st.session_state["nav_page"] = nav_page
                    _rerun_app()
            with c2:
                if st.button("Đóng", key="sg_popup_close_btn", width="stretch"):
                    _rerun_app()
        else:
            if st.button("Đóng", key="sg_popup_close_btn", type="primary", width="stretch"):
                _rerun_app()


def show_action_popup_now(
    level: str,
    message: str,
    title: str | None = None,
    nav_page: str | None = None,
    nav_label: str | None = None,
) -> None:
    """Hiển thị ngay pop-up modal + toast cho thao tác hiện tại."""
    st.session_state.pop("sg_action_popup", None)
    resolved_title = title or _POPUP_DEFAULT_TITLES.get(level, "🔔 Thông báo")
    if hasattr(st, "toast"):
        icon = {"success": "✅", "info": "ℹ️", "warning": "⚠️", "error": "❌"}.get(level, "🔔")
        st.toast(message, icon=icon)
    if hasattr(st, "dialog"):
        _action_popup_dialog(level, message, resolved_title, nav_page, nav_label)
    else:
        getattr(st, level if level in ("success", "info", "warning", "error") else "info")(message)


def render_action_popup_if_needed() -> None:
    """Kiểm tra và bật pop-up thông báo đang chờ sau khi rerun."""
    payload = st.session_state.pop("sg_action_popup", None)
    if not isinstance(payload, dict) or not payload.get("message"):
        return
    show_action_popup_now(
        level=str(payload.get("level", "info")),
        message=str(payload["message"]),
        title=payload.get("title"),
        nav_page=payload.get("nav_page"),
        nav_label=payload.get("nav_label"),
    )


def render_theme_css(mode: str | None = None) -> None:
    """Tiêm toàn bộ Design Tokens CSS theo hệ 'Đồng Xanh Minh Bạch' (Harvest Daylight)."""
    tk = get_tokens(mode)
    c = tk["colors"]
    sc = tk["scale"]
    eg = tk["ergo"]
    font = tk["font"]
    bw = eg["borderWidth"]
    rad = eg["radiusCard"]
    rad_ctrl = eg["radiusControl"]
    touch = eg["touchTargetMin"]
    cta_h = eg["ctaHeight"]
    gap = eg["targetGapMin"]
    is_dark = tk["is_dark"]
    header_bg = "#143D25" if is_dark else c["brandPrimary"]
    header_fg = "#FFFFFF"
    header_sub = "#D8F0E0"
    header_pill_bg = "rgba(255, 255, 255, 0.16)"
    header_pill_border = "rgba(255, 255, 255, 0.30)"

    css = f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap');

    :root {{
        --sg-bg-canvas: {c['bgCanvas']};
        --sg-bg-surface: {c['bgSurface']};
        --sg-bg-subtle: {c['bgSurfaceSubtle']};
        --sg-text-primary: {c['textPrimary']};
        --sg-text-secondary: {c['textSecondary']};
        --sg-text-muted: {c['textMuted']};
        --sg-border-default: {c['borderDefault']};
        --sg-border-subtle: {c['borderSubtle']};
        --sg-brand: {c['brandPrimary']};
        --sg-brand-hover: {c['brandPrimaryHover']};
        --sg-on-brand: {c['brandOnPrimary']};
        --sg-brand-soft: {c['brandPrimarySoft']};
        --sg-on-brand-soft: {c['brandOnPrimarySoft']};
        --sg-accent: {c['accentActionOrange']};
        --sg-accent-hover: {c['accentActionOrangeHover']};
        --sg-accent-soft: {c['accentActionOrangeSoft']};
        --sg-on-accent: {c['accentOnActionOrange']};
        --sg-harvest: {c['harvestGold']};
        --sg-harvest-bg: {c['harvestBg']};
        --sg-harvest-text: {c['harvestText']};
        --sg-wayfinding: {c['accentWayfinding']};
        --sg-on-wayfinding: {c['accentOnWayfinding']};
        --sg-wayfinding-border: {c['accentWayfindingBorder']};
        --sg-success-bg: {c['semanticSuccessBg']};
        --sg-success-text: {c['semanticSuccessText']};
        --sg-warning-bg: {c['semanticWarningBg']};
        --sg-warning-text: {c['semanticWarningText']};
        --sg-error-bg: {c['semanticErrorBg']};
        --sg-error-text: {c['semanticErrorText']};
        --sg-info-bg: {c['semanticInfoBg']};
        --sg-info-text: {c['semanticInfoText']};
        --sg-header-bg: {header_bg};
        --sg-header-fg: {header_fg};
        --sg-header-sub: {header_sub};
        --sg-font: {font};
        --sg-eta-size: {sc['etaDisplay']['size']};
        --sg-heading-size: {sc['heading']['size']};
        --sg-body-size: {sc['body']['size']};
        --sg-body-weight: {sc['body']['weight']};
        --sg-body-lh: {sc['body']['lineHeight']};
        --sg-caption-size: {sc['caption']['size']};
        --sg-touch-min: {touch};
        --sg-cta-height: {cta_h};
        --sg-gap: {gap};
        --sg-bw: {bw};
        --sg-radius: {rad};
        --sg-radius-ctrl: {rad_ctrl};
    }}

    html {{
        font-size: 100%;
    }}

    html, body, [data-testid="stAppViewContainer"], [data-testid="stMain"], .stApp {{
        background-color: var(--sg-bg-canvas) !important;
        color: var(--sg-text-primary) !important;
        font-family: var(--sg-font) !important;
    }}

    /* Ẩn thanh header trống mặc định (Deploy / menu ⋮) để đẩy thanh điều hướng app sát đỉnh trang */
    header[data-testid="stHeader"],
    [data-testid="stHeader"],
    [data-testid="stToolbar"],
    [data-testid="stDecoration"] {{
        display: none !important;
        height: 0 !important;
        min-height: 0 !important;
    }}

    /* Ẩn hoàn toàn sidebar gốc để không trùng với thanh điều hướng phẳng 4 mục ở đầu trang */
    [data-testid="stSidebar"],
    section[data-testid="stSidebar"],
    [data-testid="stSidebarCollapsedControl"],
    [data-testid="stExpandSidebarButton"] {{
        display: none !important;
        width: 0 !important;
        min-width: 0 !important;
    }}

    .block-container {{
        padding-top: 0.65rem !important;
        padding-bottom: 2.5rem !important;
        max-width: 1220px !important;
    }}

    /* Typography tiếng Việt chống dính dấu (Be Vietnam Pro) */
    .stMarkdown, [data-testid="stText"] {{
        font-family: var(--sg-font) !important;
        font-size: var(--sg-body-size);
        font-weight: var(--sg-body-weight);
        line-height: var(--sg-body-lh);
        color: var(--sg-text-primary);
    }}

    [data-testid="stWidgetLabel"] p {{
        font-family: var(--sg-font) !important;
        font-size: var(--sg-caption-size) !important;
        font-weight: 600 !important;
        line-height: 1.4 !important;
        color: var(--sg-text-primary) !important;
        margin-bottom: 3px;
    }}

    h1, h2, h3, h4,
    [data-testid="stMarkdownContainer"] h2,
    [data-testid="stMarkdownContainer"] h3,
    [data-testid="stMarkdownContainer"] h4 {{
        font-family: var(--sg-font) !important;
        color: var(--sg-text-primary) !important;
        font-size: var(--sg-heading-size) !important;
        font-weight: 700 !important;
        line-height: 1.35 !important;
        letter-spacing: -0.012em !important;
    }}

    [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p, small {{
        font-family: var(--sg-font) !important;
        font-size: var(--sg-caption-size) !important;
        line-height: 1.45 !important;
        color: var(--sg-text-secondary) !important;
    }}

    /* Số liệu thẳng hàng dọc (tabular-nums) */
    [data-testid="stMetricValue"], .sg-tabular, .sg-price {{
        font-variant-numeric: tabular-nums !important;
        font-feature-settings: "tnum" 1 !important;
        font-family: var(--sg-font) !important;
    }}

    /* Thẻ nội dung viền 1.5px sắc nét — không dùng bóng mờ dễ mất nét ngoài nắng */
    [data-testid="stForm"],
    [data-testid="stVerticalBlockBorderWrapper"] {{
        background-color: var(--sg-bg-surface) !important;
        border: var(--sg-bw) solid var(--sg-border-subtle) !important;
        border-radius: var(--sg-radius) !important;
        padding: 16px 18px !important;
        max-width: 100% !important;
        box-shadow: none !important;
    }}

    [data-testid="stExpander"] {{
        background-color: var(--sg-bg-surface) !important;
        border: var(--sg-bw) solid var(--sg-border-subtle) !important;
        border-radius: var(--sg-radius) !important;
        overflow: hidden;
        box-shadow: none !important;
    }}
    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] summary p {{
        color: var(--sg-text-primary) !important;
        font-weight: 600 !important;
        min-height: var(--sg-touch-min) !important;
        display: flex !important;
        align-items: center !important;
    }}

    /* Metric KPI cards theo chuẩn Đồng Xanh Minh Bạch (viền trên màu nhấn + số đậm thẳng hàng) */
    [data-testid="stMetric"] {{
        background-color: var(--sg-bg-surface) !important;
        border: var(--sg-bw) solid var(--sg-border-subtle) !important;
        border-top: 3.5px solid var(--sg-brand) !important;
        border-radius: var(--sg-radius) !important;
        padding: 14px 16px !important;
    }}
    [data-testid="stMetricLabel"] p {{
        color: var(--sg-text-secondary) !important;
        font-size: var(--sg-caption-size) !important;
        font-weight: 600 !important;
    }}
    [data-testid="stMetricValue"] {{
        color: var(--sg-brand) !important;
        font-size: var(--sg-eta-size) !important;
        font-weight: 700 !important;
    }}

    /* Nút bấm chuẩn vùng chạm 48px / CTA chính 52px Cam Đất Chốt Đơn (#C2410C) */
    div.stButton button,
    [data-testid="stFormSubmitButton"] button,
    [data-testid="stLinkButton"] > a,
    [data-testid="stPopover"] button {{
        min-height: var(--sg-touch-min) !important;
        max-width: 100% !important;
        overflow: hidden !important;
        text-overflow: ellipsis !important;
        font-family: var(--sg-font) !important;
        font-size: var(--sg-body-size) !important;
        font-weight: 600 !important;
        border-radius: var(--sg-radius-ctrl) !important;
        white-space: nowrap !important;
        box-shadow: none !important;
        transition: background-color 0.14s ease, border-color 0.14s ease, color 0.14s ease !important;
    }}
    div.stButton button [data-testid="stMarkdownContainer"],
    div.stButton button [data-testid="stMarkdownContainer"] p,
    [data-testid="stFormSubmitButton"] button [data-testid="stMarkdownContainer"],
    [data-testid="stFormSubmitButton"] button [data-testid="stMarkdownContainer"] p {{
        max-width: 100% !important;
        overflow: hidden !important;
        text-overflow: ellipsis !important;
        white-space: nowrap !important;
        margin: 0 !important;
    }}

    /* Primary CTA: Cam Đất Chốt Đơn (#C2410C) cao tối thiểu 52px */
    div.stButton button[kind="primary"],
    div.stButton button[data-testid="stBaseButton-primary"],
    [data-testid="stFormSubmitButton"] button[kind="primary"],
    [data-testid="stFormSubmitButton"] button[data-testid="stBaseButton-primaryFormSubmit"] {{
        min-height: var(--sg-cta-height) !important;
        background-color: var(--sg-accent) !important;
        color: var(--sg-on-accent) !important;
        border: 2px solid var(--sg-accent) !important;
        font-weight: 700 !important;
    }}
    div.stButton button[kind="primary"] *,
    div.stButton button[data-testid="stBaseButton-primary"] *,
    [data-testid="stFormSubmitButton"] button[kind="primary"] *,
    [data-testid="stFormSubmitButton"] button[data-testid="stBaseButton-primaryFormSubmit"] * {{
        color: var(--sg-on-accent) !important;
        font-weight: 700 !important;
    }}
    div.stButton button[kind="primary"]:hover,
    div.stButton button[data-testid="stBaseButton-primary"]:hover,
    [data-testid="stFormSubmitButton"] button[kind="primary"]:hover,
    [data-testid="stFormSubmitButton"] button[data-testid="stBaseButton-primaryFormSubmit"]:hover {{
        background-color: var(--sg-accent-hover) !important;
        border-color: var(--sg-accent-hover) !important;
    }}

    /* Secondary button: Trắng tinh + viền 1.5px #70826E sắc nét */
    div.stButton button[kind="secondary"],
    div.stButton button[data-testid="stBaseButton-secondary"],
    [data-testid="stFormSubmitButton"] button[kind="secondary"],
    [data-testid="stFormSubmitButton"] button[data-testid="stBaseButton-secondaryFormSubmit"],
    [data-testid="stLinkButton"] > a,
    [data-testid="stPopover"] button {{
        background-color: var(--sg-bg-surface) !important;
        color: var(--sg-text-primary) !important;
        border: var(--sg-bw) solid var(--sg-border-default) !important;
    }}
    div.stButton button[kind="secondary"] *,
    div.stButton button[data-testid="stBaseButton-secondary"] *,
    [data-testid="stFormSubmitButton"] button[kind="secondary"] *,
    [data-testid="stFormSubmitButton"] button[data-testid="stBaseButton-secondaryFormSubmit"] *,
    [data-testid="stLinkButton"] > a *,
    [data-testid="stPopover"] button * {{
        color: var(--sg-text-primary) !important;
        font-weight: 600 !important;
    }}
    div.stButton button[kind="secondary"]:hover,
    div.stButton button[data-testid="stBaseButton-secondary"]:hover,
    [data-testid="stLinkButton"] > a:hover,
    [data-testid="stPopover"] button:hover {{
        background-color: var(--sg-brand-soft) !important;
        border-color: var(--sg-brand) !important;
    }}
    div.stButton button[kind="secondary"]:hover *,
    div.stButton button[data-testid="stBaseButton-secondary"]:hover *,
    [data-testid="stLinkButton"] > a:hover *,
    [data-testid="stPopover"] button:hover * {{
        color: var(--sg-on-brand-soft) !important;
    }}

    div.stButton button[kind="tertiary"],
    div.stButton button[data-testid="stBaseButton-tertiary"] {{
        min-height: 44px !important;
        color: var(--sg-text-primary) !important;
        border: var(--sg-bw) solid var(--sg-border-default) !important;
        background: var(--sg-bg-surface) !important;
        padding: 0 14px !important;
    }}
    div.stButton button[kind="tertiary"] *,
    div.stButton button[data-testid="stBaseButton-tertiary"] * {{
        color: var(--sg-text-primary) !important;
        font-weight: 600 !important;
    }}
    div.stButton button[kind="tertiary"]:hover,
    div.stButton button[data-testid="stBaseButton-tertiary"]:hover {{
        background: var(--sg-error-bg) !important;
        border-color: var(--sg-error-text) !important;
    }}
    div.stButton button[kind="tertiary"]:hover *,
    div.stButton button[data-testid="stBaseButton-tertiary"]:hover * {{
        color: var(--sg-error-text) !important;
    }}

    /* Ẩn dòng Press Enter mặc định */
    [data-testid="InputInstructions"] {{
        display: none !important;
    }}

    /* Ô nhập liệu & Selectbox nền trắng tinh, viền 1.5px #70826E đạt 4.11:1 */
    [data-testid="stTextInput"] input,
    [data-testid="stNumberInput"] input,
    [data-testid="stTextArea"] textarea,
    [data-testid="stDateInput"] input,
    [data-testid="stTimeInput"] input,
    [data-baseweb="select"] > div {{
        background-color: var(--sg-bg-surface) !important;
        color: var(--sg-text-primary) !important;
        border: var(--sg-bw) solid var(--sg-border-default) !important;
        border-radius: var(--sg-radius-ctrl) !important;
        min-height: var(--sg-touch-min) !important;
        font-family: var(--sg-font) !important;
        font-size: var(--sg-body-size) !important;
    }}
    [data-testid="stTextInput"] input:focus,
    [data-testid="stNumberInput"] input:focus,
    [data-testid="stTextArea"] textarea:focus,
    [data-testid="stDateInput"] input:focus,
    [data-testid="stTimeInput"] input:focus,
    [data-baseweb="select"] > div:focus-within {{
        border-color: var(--sg-brand) !important;
        box-shadow: 0 0 0 3px rgba(27, 107, 58, 0.22) !important;
    }}
    [data-baseweb="select"] span,
    [data-baseweb="select"] div,
    [data-baseweb="popover"] li {{
        color: var(--sg-text-primary) !important;
    }}
    [data-baseweb="popover"] ul,
    [data-baseweb="menu"] {{
        background-color: var(--sg-bg-surface) !important;
        border: var(--sg-bw) solid var(--sg-border-default) !important;
        border-radius: var(--sg-radius-ctrl) !important;
    }}
    [data-baseweb="popover"] li:hover {{
        background-color: var(--sg-brand-soft) !important;
    }}

    /* Radio chips tối thiểu 48px, khoảng cách 10-12px chống bấm nhầm */
    [data-testid="stRadio"] [role="radiogroup"] {{
        gap: 10px 12px !important;
    }}
    [data-testid="stRadio"] [role="radiogroup"] label {{
        background-color: var(--sg-bg-surface) !important;
        border: var(--sg-bw) solid var(--sg-border-default) !important;
        border-radius: var(--sg-radius-ctrl) !important;
        padding: 8px 15px !important;
        min-height: 46px !important;
        display: inline-flex !important;
        align-items: center !important;
        cursor: pointer !important;
    }}
    [data-testid="stRadio"] [role="radiogroup"] label p {{
        color: var(--sg-text-primary) !important;
        font-size: var(--sg-body-size) !important;
        font-weight: 500 !important;
        margin: 0 !important;
    }}
    [data-testid="stRadio"] [role="radiogroup"] label[data-checked="true"],
    [data-testid="stRadio"] [role="radiogroup"] label:has(input:checked) {{
        background-color: var(--sg-brand-soft) !important;
        border: 2px solid var(--sg-brand) !important;
    }}
    [data-testid="stRadio"] [role="radiogroup"] label[data-checked="true"] p,
    [data-testid="stRadio"] [role="radiogroup"] label:has(input:checked) p {{
        color: var(--sg-on-brand-soft) !important;
        font-weight: 700 !important;
    }}

    [data-testid="stCheckbox"] label p {{
        color: var(--sg-text-primary) !important;
        font-size: var(--sg-body-size) !important;
        font-weight: 500 !important;
    }}

    /* Tabs */
    [data-testid="stTabs"] [role="tablist"] {{
        gap: 8px !important;
        border-bottom: 1.5px solid var(--sg-border-subtle) !important;
    }}
    [data-testid="stTabs"] button[role="tab"] {{
        min-height: var(--sg-touch-min) !important;
        font-family: var(--sg-font) !important;
        font-size: var(--sg-body-size) !important;
        font-weight: 600 !important;
        color: var(--sg-text-secondary) !important;
        padding: 8px 14px !important;
    }}
    [data-testid="stTabs"] button[role="tab"][aria-selected="true"] {{
        color: var(--sg-brand) !important;
        border-bottom: 3px solid var(--sg-brand) !important;
        font-weight: 700 !important;
    }}

    /* Segmented Control (khớp cả stSegmentedControl và React Aria ToggleButtonGroup của Streamlit 1.68+) */
    [data-testid="stSegmentedControl"] > div,
    [data-testid="stButtonGroup"] .react-aria-ToggleButtonGroup,
    [data-testid="stButtonGroup"] [role="radiogroup"],
    [data-testid="stButtonGroup"] > div:last-child {{
        display: flex !important;
        flex-wrap: wrap !important;
        gap: 10px !important;
        border: none !important;
        background: transparent !important;
    }}
    [data-testid="stSegmentedControl"] button,
    [data-testid="stButtonGroup"] button {{
        min-height: var(--sg-touch-min) !important;
        font-family: var(--sg-font) !important;
        font-size: var(--sg-body-size) !important;
        font-weight: 600 !important;
        background-color: var(--sg-bg-surface) !important;
        color: var(--sg-text-primary) !important;
        border: var(--sg-bw) solid var(--sg-border-default) !important;
        border-radius: var(--sg-radius-ctrl) !important;
        padding: 8px 16px !important;
        margin: 0 !important;
        box-shadow: none !important;
    }}
    [data-testid="stSegmentedControl"] button:hover,
    [data-testid="stButtonGroup"] button:hover {{
        background-color: var(--sg-brand-soft) !important;
        border-color: var(--sg-brand) !important;
        color: var(--sg-on-brand-soft) !important;
    }}
    [data-testid="stSegmentedControl"] button[kind="segmented_controlActive"],
    [data-testid="stSegmentedControl"] button[data-testid="stBaseButton-segmented_controlActive"],
    [data-testid="stSegmentedControl"] button[aria-pressed="true"],
    [data-testid="stSegmentedControl"] button[aria-selected="true"],
    [data-testid="stSegmentedControl"] button[data-selected="true"],
    [data-testid="stSegmentedControl"] button[data-selected],
    [data-testid="stButtonGroup"] button[kind="segmented_controlActive"],
    [data-testid="stButtonGroup"] button[data-testid="stBaseButton-segmented_controlActive"],
    [data-testid="stButtonGroup"] button[aria-pressed="true"],
    [data-testid="stButtonGroup"] button[aria-checked="true"],
    [data-testid="stButtonGroup"] button[aria-selected="true"],
    [data-testid="stButtonGroup"] button[data-selected="true"],
    [data-testid="stButtonGroup"] button[data-selected] {{
        background-color: var(--sg-brand) !important;
        color: var(--sg-on-brand) !important;
        border: 2px solid var(--sg-brand) !important;
        font-weight: 700 !important;
    }}
    [data-testid="stSegmentedControl"] button[kind="segmented_controlActive"] *,
    [data-testid="stSegmentedControl"] button[data-testid="stBaseButton-segmented_controlActive"] *,
    [data-testid="stSegmentedControl"] button[aria-pressed="true"] *,
    [data-testid="stSegmentedControl"] button[aria-selected="true"] *,
    [data-testid="stSegmentedControl"] button[data-selected="true"] *,
    [data-testid="stSegmentedControl"] button[data-selected] *,
    [data-testid="stButtonGroup"] button[kind="segmented_controlActive"] *,
    [data-testid="stButtonGroup"] button[data-testid="stBaseButton-segmented_controlActive"] *,
    [data-testid="stButtonGroup"] button[aria-pressed="true"] *,
    [data-testid="stButtonGroup"] button[aria-checked="true"] *,
    [data-testid="stButtonGroup"] button[aria-selected="true"] *,
    [data-testid="stButtonGroup"] button[data-selected="true"] *,
    [data-testid="stButtonGroup"] button[data-selected] * {{
        color: var(--sg-on-brand) !important;
        font-weight: 700 !important;
    }}

    /* Alerts & DataFrames */
    [data-testid="stAlert"] {{
        border-radius: var(--sg-radius) !important;
        border-width: var(--sg-bw) !important;
    }}
    [data-testid="stDataFrame"] {{
        border: var(--sg-bw) solid var(--sg-border-subtle) !important;
        border-radius: var(--sg-radius) !important;
        overflow: hidden;
    }}

    /* Bản đồ Folium viền rõ 1.5px */
    [data-testid="stElementContainer"] iframe[title*="folium"] {{
        border-radius: var(--sg-radius) !important;
        border: var(--sg-bw) solid var(--sg-border-subtle) !important;
    }}

    /* ===== NAVBAR ĐỈNH TRANG GỌN 2 DẢI LIỀN KHỐI (XANH ĐỒNG LÚA #1B6B3A + 4 TAB PHẲNG) ===== */
    .st-key-sg_top_header,
    .st-key-sg_top_header[data-testid="stVerticalBlockBorderWrapper"] {{
        background: var(--sg-bg-surface) !important;
        border: var(--sg-bw) solid var(--sg-border-subtle) !important;
        border-radius: var(--sg-radius) !important;
        padding: 0 !important;
        overflow: hidden !important;
        margin-bottom: 10px !important;
    }}
    .st-key-sg_top_header > [data-testid="stVerticalBlock"],
    .st-key-sg_top_header > div > [data-testid="stVerticalBlock"] {{
        gap: 0 !important;
    }}
    .st-key-sg_nav_top {{
        background: var(--sg-header-bg) !important;
        color: var(--sg-header-fg) !important;
        padding: 8px 16px !important;
    }}
    .st-key-sg_nav_top [data-testid="stCaptionContainer"],
    .st-key-sg_nav_top [data-testid="stCaptionContainer"] p,
    .st-key-sg_nav_top [data-testid="stCaptionContainer"] strong {{
        color: var(--sg-header-fg) !important;
        font-size: 13.5px !important;
        margin: 0 !important;
        text-align: right !important;
    }}
    .st-key-sg_nav_top [data-baseweb="select"] > div {{
        min-height: 38px !important;
        background-color: var(--sg-bg-surface) !important;
        border: 1.5px solid rgba(255, 255, 255, 0.35) !important;
        border-radius: 8px !important;
        font-size: 13.5px !important;
    }}
    .st-key-sg_nav_top div.stButton button[kind="tertiary"],
    .st-key-sg_nav_top div.stButton button[data-testid="stBaseButton-tertiary"] {{
        min-height: 38px !important;
        background: {header_pill_bg} !important;
        border: 1.5px solid {header_pill_border} !important;
        border-radius: 8px !important;
        color: var(--sg-header-fg) !important;
        font-size: 13.5px !important;
        padding: 0 10px !important;
    }}
    .st-key-sg_nav_top div.stButton button[kind="tertiary"] *,
    .st-key-sg_nav_top div.stButton button[data-testid="stBaseButton-tertiary"] * {{
        color: var(--sg-header-fg) !important;
        font-weight: 700 !important;
    }}
    .st-key-sg_nav_top div.stButton button[kind="tertiary"]:hover,
    .st-key-sg_nav_top div.stButton button[data-testid="stBaseButton-tertiary"]:hover {{
        background: rgba(255, 255, 255, 0.28) !important;
        border-color: #FFFFFF !important;
    }}
    .st-key-sg_nav_top div.stButton button[kind="secondary"],
    .st-key-sg_nav_top div.stButton button[data-testid="stBaseButton-secondary"],
    .st-key-sg_nav_top .st-key-btn_quick_easy_view button[kind="secondary"] {{
        min-height: 38px !important;
        background: {header_pill_bg} !important;
        border: 1.5px solid {header_pill_border} !important;
        border-radius: 8px !important;
        color: var(--sg-header-fg) !important;
        font-size: 13.5px !important;
        padding: 0 10px !important;
    }}
    .st-key-sg_nav_top div.stButton button[kind="secondary"] *,
    .st-key-sg_nav_top div.stButton button[data-testid="stBaseButton-secondary"] *,
    .st-key-sg_nav_top .st-key-btn_quick_easy_view button[kind="secondary"] * {{
        color: var(--sg-header-fg) !important;
        font-weight: 700 !important;
    }}
    .st-key-sg_nav_top div.stButton button[kind="secondary"]:hover,
    .st-key-sg_nav_top div.stButton button[data-testid="stBaseButton-secondary"]:hover,
    .st-key-sg_nav_top .st-key-btn_quick_easy_view button[kind="secondary"]:hover {{
        background: rgba(255, 255, 255, 0.28) !important;
        border-color: #FFFFFF !important;
    }}
    .st-key-sg_nav_top div.stButton button[kind="primary"],
    .st-key-sg_nav_top div.stButton button[data-testid="stBaseButton-primary"],
    .st-key-sg_nav_top .st-key-btn_quick_easy_view button[kind="primary"] {{
        min-height: 38px !important;
        background: var(--sg-harvest-bg) !important;
        border: 2px solid var(--sg-harvest) !important;
        border-radius: 8px !important;
        color: var(--sg-harvest-text) !important;
        font-size: 13.5px !important;
        padding: 0 10px !important;
    }}
    .st-key-sg_nav_top div.stButton button[kind="primary"] *,
    .st-key-sg_nav_top div.stButton button[data-testid="stBaseButton-primary"] *,
    .st-key-sg_nav_top .st-key-btn_quick_easy_view button[kind="primary"] * {{
        color: var(--sg-harvest-text) !important;
        font-weight: 700 !important;
    }}
    .sg-brand-bar {{
        display: flex;
        align-items: center;
        gap: 10px;
        min-width: 0;
    }}
    .sg-brand-mark {{
        display: grid;
        place-items: center;
        width: 36px;
        height: 36px;
        border-radius: 9px;
        background: #FFFFFF;
        color: #1B6B3A;
        font-weight: 800;
        font-size: 15px;
        letter-spacing: -0.5px;
        flex-shrink: 0;
    }}
    .sg-brand-title {{
        font-size: 1.05rem;
        font-weight: 800;
        color: var(--sg-header-fg);
        line-height: 1.2;
    }}
    .sg-brand-sub {{
        font-size: 12.5px;
        color: var(--sg-header-sub);
        margin-top: 1px;
        font-weight: 500;
    }}

    /* ===== THANH ĐIỀU HƯỚNG PHẲNG 4 MỤC GẮN LIỀN DƯỚI NAVBAR ===== */
    .st-key-sg_flat_nav {{
        background: var(--sg-bg-surface) !important;
        border: none !important;
        border-top: 1px solid var(--sg-border-subtle) !important;
        border-radius: 0 !important;
        padding: 7px 12px !important;
        margin-bottom: 0 !important;
    }}
    .st-key-sg_flat_nav div.stButton button {{
        min-height: 40px !important;
        border-radius: 8px !important;
        font-size: 0.9rem !important;
        padding: 4px 10px !important;
    }}
    .st-key-sg_flat_nav div.stButton button[kind="primary"],
    .st-key-sg_flat_nav div.stButton button[data-testid="stBaseButton-primary"] {{
        min-height: 40px !important;
        background-color: var(--sg-brand-soft) !important;
        border: 2px solid var(--sg-brand) !important;
        color: var(--sg-on-brand-soft) !important;
    }}
    .st-key-sg_flat_nav div.stButton button[kind="primary"] *,
    .st-key-sg_flat_nav div.stButton button[data-testid="stBaseButton-primary"] * {{
        color: var(--sg-on-brand-soft) !important;
        font-weight: 700 !important;
    }}
    .st-key-sg_flat_nav div.stButton button[kind="secondary"],
    .st-key-sg_flat_nav div.stButton button[data-testid="stBaseButton-secondary"] {{
        background-color: var(--sg-bg-canvas) !important;
        border: 1.5px solid var(--sg-border-subtle) !important;
        color: var(--sg-text-secondary) !important;
    }}
    .st-key-sg_flat_nav div.stButton button[kind="secondary"] *,
    .st-key-sg_flat_nav div.stButton button[data-testid="stBaseButton-secondary"] * {{
        color: var(--sg-text-secondary) !important;
        font-weight: 600 !important;
    }}
    .st-key-sg_flat_nav div.stButton button[kind="secondary"]:hover,
    .st-key-sg_flat_nav div.stButton button[data-testid="stBaseButton-secondary"]:hover {{
        background-color: var(--sg-brand-soft) !important;
        border-color: var(--sg-brand) !important;
    }}

    /* ===== PHIẾU HÀNH TRÌNH MINH BẠCH (NGUYÊN TẮC 6) ===== */
    .journey-head {{
        padding: 16px 18px;
        border: var(--sg-bw) solid var(--sg-border-subtle);
        border-top: 4px solid var(--sg-brand);
        background: var(--sg-bg-surface);
        border-radius: var(--sg-radius);
        color: var(--sg-text-primary);
        margin-bottom: 10px;
    }}
    .sg-eta-hero {{
        font-size: var(--sg-eta-size);
        font-weight: 800;
        color: var(--sg-text-primary);
        font-variant-numeric: tabular-nums;
        font-feature-settings: "tnum" 1;
        line-height: 1.25;
    }}
    .sg-fare-hero {{
        color: var(--sg-accent);
        font-weight: 800;
        font-size: 1.125rem;
        font-variant-numeric: tabular-nums;
        font-feature-settings: "tnum" 1;
    }}
    .sg-meta-row {{
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        margin: 8px 0 12px;
        font-size: var(--sg-body-size);
        color: var(--sg-text-secondary);
        font-variant-numeric: tabular-nums;
    }}
    .sg-free-pill {{
        display: inline-flex;
        align-items: center;
        gap: 4px;
        background: var(--sg-success-bg);
        color: var(--sg-success-text);
        border: 1.5px solid var(--sg-success-text);
        border-radius: 8px;
        padding: 2px 10px;
        font-size: 13.5px;
        font-weight: 700;
    }}
    .sg-src-pill {{
        display: inline-flex;
        align-items: center;
        gap: 5px;
        background: var(--sg-brand-soft);
        color: var(--sg-on-brand-soft);
        border: 1px solid var(--sg-brand);
        border-radius: 999px;
        padding: 3px 11px;
        font-size: 13px;
        font-weight: 700;
    }}
    .sg-src-pill.est {{
        background: var(--sg-harvest-bg);
        color: var(--sg-harvest-text);
        border: 1px solid var(--sg-harvest);
    }}

    /* Thẻ Coaching / Gợi ý giờ xuất phát (Normal: Xanh Mạ Non · Exam: Cam Nhạt) */
    .sg-coach-card {{
        background: var(--sg-brand-soft);
        color: var(--sg-on-brand-soft);
        border: var(--sg-bw) solid var(--sg-brand);
        border-left: 5px solid var(--sg-brand);
        border-radius: var(--sg-radius);
        padding: 15px 18px;
        margin: 8px 0 12px;
        font-variant-numeric: tabular-nums;
    }}
    .sg-coach-card.is-exam {{
        background: var(--sg-accent-soft);
        color: var(--sg-accent-hover);
        border: var(--sg-bw) solid var(--sg-accent);
        border-left: 5px solid var(--sg-accent);
    }}
    .sg-coach-time {{
        display: inline-block;
        padding: 2px 10px;
        border-radius: 8px;
        background: var(--sg-bg-surface);
        color: var(--sg-accent);
        border: 1.5px solid var(--sg-accent);
        font-variant-numeric: tabular-nums;
        font-weight: 800;
    }}

    /* Thẻ chọn phương án ngang kiểu bảng 3 bậc (Xanh Mạ Non + viền 2px #1B6B3A khi đang chọn) */
    .st-key-sg_opt_cards div.stButton button {{
        white-space: normal !important;
        text-align: left !important;
        justify-content: flex-start !important;
        align-items: flex-start !important;
        height: auto !important;
        min-height: 92px !important;
        padding: 12px 14px !important;
        border-radius: var(--sg-radius) !important;
        line-height: 1.42 !important;
        font-variant-numeric: tabular-nums !important;
    }}
    .st-key-sg_opt_cards div.stButton button [data-testid="stMarkdownContainer"],
    .st-key-sg_opt_cards div.stButton button [data-testid="stMarkdownContainer"] p {{
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: clip !important;
        text-align: left !important;
        font-weight: 500 !important;
        font-variant-numeric: tabular-nums !important;
    }}
    .st-key-sg_opt_cards div.stButton button[kind="primary"],
    .st-key-sg_opt_cards div.stButton button[data-testid="stBaseButton-primary"] {{
        background-color: var(--sg-brand-soft) !important;
        border: 2px solid var(--sg-brand) !important;
        color: var(--sg-on-brand-soft) !important;
    }}
    .st-key-sg_opt_cards div.stButton button[kind="primary"] *,
    .st-key-sg_opt_cards div.stButton button[data-testid="stBaseButton-primary"] * {{
        color: var(--sg-on-brand-soft) !important;
    }}
    .st-key-sg_opt_cards div.stButton button[kind="secondary"],
    .st-key-sg_opt_cards div.stButton button[data-testid="stBaseButton-secondary"] {{
        background-color: var(--sg-bg-surface) !important;
        border: var(--sg-bw) solid var(--sg-border-subtle) !important;
        color: var(--sg-text-primary) !important;
    }}
    .st-key-sg_opt_cards div.stButton button[kind="secondary"]:hover,
    .st-key-sg_opt_cards div.stButton button[data-testid="stBaseButton-secondary"]:hover {{
        border-color: var(--sg-brand) !important;
        background-color: var(--sg-brand-soft) !important;
    }}

    /* Chuỗi chặng & thẻ từng chặng */
    .sg-stepper {{
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 8px;
        padding: 12px 14px;
        background: var(--sg-bg-surface);
        border: var(--sg-bw) solid var(--sg-border-subtle);
        border-radius: var(--sg-radius);
        margin: 8px 0 12px;
    }}

    .sg-leg-card {{
        background: var(--sg-bg-surface);
        border: var(--sg-bw) solid var(--sg-border-subtle);
        border-radius: var(--sg-radius);
        padding: 13px 15px;
        margin: 8px 0;
        color: var(--sg-text-primary);
        font-variant-numeric: tabular-nums;
    }}

    .sg-trip-banner {{
        border-radius: var(--sg-radius);
        padding: 16px 18px;
        margin-bottom: 12px;
        border: var(--sg-bw) solid var(--sg-border-subtle);
        font-variant-numeric: tabular-nums;
    }}

    /* Hộp ghi chú Vàng Rơm Nhạt (#FEF7DC + chữ Nâu Đất #78350F) */
    .sg-harvest-tip {{
        background: var(--sg-harvest-bg);
        color: var(--sg-harvest-text);
        border: 1.5px solid var(--sg-harvest);
        border-radius: var(--sg-radius-ctrl);
        padding: 11px 14px;
        margin: 8px 0;
        font-size: 14px;
        font-weight: 500;
        line-height: 1.48;
    }}

    /* ===== DASHBOARD ĐỒNG XANH MINH BẠCH (4 KPI MÀU NGỮ NGHĨA + THẺ BIỂU ĐỒ) ===== */
    .st-key-sg_dash_kpis [data-testid="stMetric"] {{
        min-height: 124px !important;
        display: flex !important;
        flex-direction: column !important;
        justify-content: space-between !important;
        padding: 15px 16px !important;
    }}
    .st-key-sg_dash_kpis [data-testid="stMetricDelta"] {{
        font-size: 13px !important;
        font-weight: 600 !important;
        color: var(--sg-text-secondary) !important;
        background: transparent !important;
        padding: 0 !important;
    }}
    .st-key-sg_dash_kpis [data-testid="stMetricDelta"] svg {{
        display: none !important;
    }}
    .st-key-sg_dash_kpis [data-testid="stColumn"]:nth-child(1) [data-testid="stMetric"] {{
        border-top: 4px solid var(--sg-brand) !important;
    }}
    .st-key-sg_dash_kpis [data-testid="stColumn"]:nth-child(1) [data-testid="stMetricValue"] {{
        color: var(--sg-brand) !important;
    }}
    .st-key-sg_dash_kpis [data-testid="stColumn"]:nth-child(2) [data-testid="stMetric"] {{
        border-top: 4px solid var(--sg-success-text) !important;
    }}
    .st-key-sg_dash_kpis [data-testid="stColumn"]:nth-child(2) [data-testid="stMetricValue"] {{
        color: var(--sg-success-text) !important;
    }}
    .st-key-sg_dash_kpis [data-testid="stColumn"]:nth-child(3) [data-testid="stMetric"] {{
        border-top: 4px solid var(--sg-info-text) !important;
    }}
    .st-key-sg_dash_kpis [data-testid="stColumn"]:nth-child(3) [data-testid="stMetricValue"] {{
        color: var(--sg-info-text) !important;
    }}
    .st-key-sg_dash_kpis [data-testid="stColumn"]:nth-child(4) [data-testid="stMetric"] {{
        border-top: 4px solid var(--sg-accent) !important;
    }}
    .st-key-sg_dash_kpis [data-testid="stColumn"]:nth-child(4) [data-testid="stMetricValue"] {{
        color: var(--sg-accent) !important;
    }}

    .sg-dash-card-head {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 10px;
        flex-wrap: wrap;
        padding-bottom: 10px;
        margin-bottom: 6px;
        border-bottom: 1px solid var(--sg-border-subtle);
    }}
    .sg-dash-card-title {{
        font-size: 1.0625rem;
        font-weight: 700;
        color: var(--sg-text-primary);
        line-height: 1.3;
    }}
    .sg-dash-card-sub {{
        font-size: 13px;
        color: var(--sg-text-secondary);
        margin-top: 2px;
    }}
    .sg-dash-pill {{
        display: inline-flex;
        align-items: center;
        gap: 5px;
        padding: 4px 11px;
        border-radius: 999px;
        font-size: 13px;
        font-weight: 700;
        font-variant-numeric: tabular-nums;
        white-space: nowrap;
        background: var(--sg-brand-soft);
        color: var(--sg-on-brand-soft);
        border: 1px solid var(--sg-brand);
    }}
    .sg-dash-pill.is-blue {{
        background: var(--sg-info-bg);
        color: var(--sg-info-text);
        border-color: var(--sg-info-text);
    }}
    .sg-dash-pill.is-orange {{
        background: var(--sg-accent-soft);
        color: var(--sg-accent-hover);
        border-color: var(--sg-accent);
    }}
    .sg-dash-pill.is-gold {{
        background: var(--sg-harvest-bg);
        color: var(--sg-harvest-text);
        border-color: var(--sg-harvest);
    }}

    /* Thẻ Insight trên Dashboard */
    .sg-insight-card {{
        background: var(--sg-bg-surface);
        border: var(--sg-bw) solid var(--sg-border-subtle);
        border-left: 4px solid var(--sg-brand);
        border-radius: var(--sg-radius);
        padding: 14px 16px;
        min-height: 112px;
        display: flex;
        flex-direction: column;
        justify-content: center;
        color: var(--sg-text-primary);
        font-variant-numeric: tabular-nums;
    }}
    .sg-insight-card.is-warn {{
        background: var(--sg-accent-soft);
        border-color: var(--sg-accent);
        border-left-color: var(--sg-accent);
        color: var(--sg-accent-hover);
    }}
    .sg-insight-card.is-info {{
        background: var(--sg-info-bg);
        border-color: var(--sg-info-text);
        border-left-color: var(--sg-info-text);
        color: var(--sg-info-text);
    }}

    /* Thẻ Đăng nhập gọn gàng */
    .sg-auth-banner {{
        background: var(--sg-brand-soft);
        border: var(--sg-bw) solid var(--sg-brand);
        border-radius: var(--sg-radius);
        padding: 14px 16px;
        margin-bottom: 12px;
        color: var(--sg-on-brand-soft);
    }}

    [data-testid="stVerticalBlock"] {{
        gap: 0.78rem;
    }}

    @media (max-width: 640px) {{
        .block-container {{
            padding-left: 0.75rem !important;
            padding-right: 0.75rem !important;
            padding-top: 0.45rem !important;
        }}
        .st-key-sg_nav_top {{
            padding: 8px 12px !important;
        }}
        .st-key-sg_nav_top [data-testid="stCaptionContainer"],
        .st-key-sg_nav_top [data-testid="stCaptionContainer"] p {{
            text-align: left !important;
        }}
    }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)


def render_voice_and_share_bar(
    speech_text: str,
    share_text: str,
    key_suffix: str,
    theme_mode: str | None = None,
) -> None:
    """
    Thanh tiện ích trợ năng & an toàn gia đình:
    - 🔊 Đọc hướng dẫn tiếng Việt (Web Speech API)
    - 📤 Gửi lịch trình / vị trí cho người thân (Web Share API / Sao chép 1 chạm)
    """
    tk = get_tokens(theme_mode)
    c = tk["colors"]
    touch = tk["ergo"]["touchTargetMin"]
    bw = tk["ergo"]["borderWidth"]
    body_sz = tk["scale"]["body"]["size"]
    font = tk["font"]

    safe_speech = json.dumps(speech_text, ensure_ascii=False)
    safe_share = json.dumps(share_text, ensure_ascii=False)
    height = 112 if tk["is_easy"] else 96

    html = f"""
    <!doctype html>
    <html><head><meta charset="utf-8"><style>
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      body {{
        background: transparent;
        font-family: {font};
        display: flex;
        flex-direction: column;
        gap: 6px;
        padding: 2px 0;
      }}
      .btn-row {{
        display: flex;
        gap: 10px;
        align-items: center;
      }}
      button {{
        flex: 1;
        min-height: {touch};
        padding: 8px 12px;
        border-radius: 10px;
        border: {bw} solid {c['borderDefault']};
        background: {c['bgSurface']};
        color: {c['textPrimary']};
        font-family: {font};
        font-size: {body_sz};
        font-weight: 700;
        cursor: pointer;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 6px;
        transition: background 0.14s, border-color 0.14s, color 0.14s;
      }}
      button.share-btn {{
        border-color: {c['semanticInfoText']};
        color: {c['semanticInfoText']};
        background: {c['semanticInfoBg']};
      }}
      button:hover {{
        background: {c['brandPrimarySoft']};
        color: {c['brandOnPrimarySoft']};
        border-color: {c['brandPrimary']};
      }}
      button.speaking {{
        background: {c['harvestBg']};
        color: {c['harvestText']};
        border-color: {c['harvestGold']};
      }}
      button.copied {{
        background: {c['semanticSuccessBg']};
        color: {c['semanticSuccessText']};
        border-color: {c['semanticSuccessText']};
      }}
      .fb-row {{
        display: none;
        align-items: center;
        gap: 6px;
        font-size: 12.5px;
        color: {c['textSecondary']};
      }}
      .fb-row.show {{
        display: flex;
      }}
      .fb-input {{
        flex: 1;
        min-width: 0;
        padding: 5px 8px;
        border-radius: 8px;
        border: 1px solid {c['borderDefault']};
        background: {c['bgSurfaceSubtle']};
        color: {c['textPrimary']};
        font-family: {font};
        font-size: 12.5px;
      }}
    </style></head>
    <body>
      <div class="btn-row">
        <button id="speakBtn_{key_suffix}" type="button">🔊 Đọc hướng dẫn</button>
        <button id="shareBtn_{key_suffix}" class="share-btn" type="button">📤 Gửi người thân</button>
      </div>
      <div id="fbRow_{key_suffix}" class="fb-row">
        <span id="fbMsg_{key_suffix}"></span>
        <input id="fbInput_{key_suffix}" class="fb-input" type="text" readonly hidden />
      </div>
      <script>
        (function() {{
          const speechText = {safe_speech};
          const shareText = {safe_share};
          const speakBtn = document.getElementById("speakBtn_{key_suffix}");
          const shareBtn = document.getElementById("shareBtn_{key_suffix}");
          const fbRow = document.getElementById("fbRow_{key_suffix}");
          const fbMsg = document.getElementById("fbMsg_{key_suffix}");
          const fbInput = document.getElementById("fbInput_{key_suffix}");
          let isSpeaking = false;

          function showFeedback(msg, copyFallbackText) {{
            fbMsg.textContent = msg || "";
            if (copyFallbackText) {{
              fbInput.hidden = false;
              fbInput.value = copyFallbackText.replace(/\\n+/g, " | ");
              setTimeout(() => {{
                try {{ fbInput.focus(); fbInput.select(); }} catch (e) {{}}
              }}, 30);
            }} else {{
              fbInput.hidden = true;
            }}
            fbRow.classList.toggle("show", Boolean(msg || copyFallbackText));
          }}

          speakBtn.addEventListener("click", function() {{
            if (!("speechSynthesis" in window)) {{
              showFeedback("⚠️ Trình duyệt này không hỗ trợ đọc giọng nói.", "");
              return;
            }}
            if (isSpeaking) {{
              window.speechSynthesis.cancel();
              isSpeaking = false;
              speakBtn.classList.remove("speaking");
              speakBtn.textContent = "🔊 Đọc hướng dẫn";
              showFeedback("", "");
              return;
            }}
            window.speechSynthesis.cancel();
            const utter = new SpeechSynthesisUtterance(speechText);
            utter.lang = "vi-VN";
            utter.rate = 0.94;
            const voices = window.speechSynthesis.getVoices ? window.speechSynthesis.getVoices() : [];
            const viVoice = voices.find((v) => (v.lang || "").toLowerCase().startsWith("vi"));
            if (viVoice) {{
              utter.voice = viVoice;
              showFeedback("", "");
            }} else if (voices.length > 0) {{
              showFeedback("⚠️ Thiết bị chưa cài giọng tiếng Việt (vi-VN) — âm thanh có thể chưa chuẩn.", "");
            }}
            utter.onstart = function() {{
              isSpeaking = true;
              speakBtn.classList.add("speaking");
              speakBtn.textContent = "⏹️ Dừng đọc";
            }};
            utter.onend = function() {{
              isSpeaking = false;
              speakBtn.classList.remove("speaking");
              speakBtn.textContent = "🔊 Đọc hướng dẫn";
            }};
            utter.onerror = function() {{
              isSpeaking = false;
              speakBtn.classList.remove("speaking");
              speakBtn.textContent = "🔊 Đọc hướng dẫn";
              showFeedback("⚠️ Không phát được âm thanh trên thiết bị này.", "");
            }};
            window.speechSynthesis.speak(utter);
          }});

          shareBtn.addEventListener("click", async function() {{
            if (navigator.share) {{
              try {{
                await navigator.share({{ title: "Lộ trình Sài Gòn – Di Chuyển Xanh", text: shareText }});
                shareBtn.classList.add("copied");
                shareBtn.textContent = "✅ Đã chia sẻ";
                showFeedback("", "");
                setTimeout(() => {{
                  shareBtn.classList.remove("copied");
                  shareBtn.textContent = "📤 Gửi người thân";
                }}, 2600);
                return;
              }} catch (err) {{
                if (err && err.name === "AbortError") return;
              }}
            }}
            if (navigator.clipboard && navigator.clipboard.writeText) {{
              try {{
                await navigator.clipboard.writeText(shareText);
                shareBtn.classList.add("copied");
                shareBtn.textContent = "✅ Đã sao chép gửi người thân";
                showFeedback("", "");
                setTimeout(() => {{
                  shareBtn.classList.remove("copied");
                  shareBtn.textContent = "📤 Gửi người thân";
                }}, 2600);
                return;
              }} catch (err) {{}}
            }}
            showFeedback("📋 Chạm giữ ô bên để sao chép:", shareText);
          }});
        }})();
      </script>
    </body></html>
    """
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
    else:
        components.html(html, height=height)
