"""Hệ thống Theme Giao Diện Đa Thế Hệ: Xanh Đô Thị & Vàng Chỉ Dẫn (Urban Eco-Wayfinding · WCAG 2.2 AA/AAA)."""

from __future__ import annotations

import json
from html import escape
from typing import Any

import streamlit as st
import streamlit.components.v1 as components

THEME_MODE_LABELS: dict[str, str] = {
    "daylightStandard": "☀️ Sáng Tiêu chuẩn",
    "nightCommuteDark": "🌙 Tối Dịu Mắt",
    "easyViewHighContrast": "🔆 Gọn & Rõ",
}

THEME_MODE_SHORT: dict[str, str] = {
    "daylightStandard": "☀️ Sáng",
    "nightCommuteDark": "🌙 Tối",
    "easyViewHighContrast": "🔆 Gọn & Rõ",
}

ELECTRIC_BUS_REFS: set[str] = {
    "153", "154", "155", "156V", "157", "158", "159", "160",
    "161", "162", "163", "164", "165", "166", "167", "168",
    "169", "170", "171", "172", "D4", "GRP",
}

DESIGN_TOKENS: dict[str, Any] = {
    "themeName": "Urban Eco-Wayfinding (VN Transit)",
    "typography": {
        "fontFamilyPrimary": "'Be Vietnam Pro', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
        "fontFamilyAccessibleAlt": "'Lexend', 'Be Vietnam Pro', sans-serif",
        "numericVariant": "tabular-nums",
        "scale": {
            "standard": {
                "etaDisplay": {"size": "28px", "weight": 700, "lineHeight": 1.3},
                "heading": {"size": "20px", "weight": 600, "lineHeight": 1.35},
                "body": {"size": "16px", "weight": 400, "lineHeight": 1.5},
                "caption": {"size": "14px", "weight": 500, "lineHeight": 1.45},
            },
            "easyView": {
                "etaDisplay": {"size": "34px", "weight": 700, "lineHeight": 1.35},
                "heading": {"size": "24px", "weight": 700, "lineHeight": 1.4},
                "body": {"size": "20px", "weight": 500, "lineHeight": 1.55},
                "caption": {"size": "16px", "weight": 500, "lineHeight": 1.5},
            },
        },
    },
    "ergonomics": {
        "standard": {"touchTargetMin": "48px", "targetGapMin": "8px", "borderWidth": "1px", "radiusCard": "16px"},
        "easyView": {"touchTargetMin": "60px", "targetGapMin": "16px", "borderWidth": "2px", "radiusCard": "14px"},
    },
    "modes": {
        "daylightStandard": {
            "bgCanvas": "#F4F7F6",
            "bgSurface": "#FFFFFF",
            "bgSurfaceSubtle": "#EBF2F0",
            "textPrimary": "#0F172A",
            "textSecondary": "#334155",
            "textMuted": "#475569",
            "borderDefault": "#64748B",
            "borderSubtle": "#CBD5E1",
            "brandPrimary": "#00654A",
            "brandPrimaryHover": "#004F3A",
            "brandOnPrimary": "#FFFFFF",
            "brandPrimarySoft": "#D8F3E8",
            "brandOnPrimarySoft": "#004734",
            "accentWayfinding": "#F5B800",
            "accentOnWayfinding": "#0F172A",
            "accentWayfindingBorder": "#78350F",
            "accentActionOrange": "#B84200",
            "semanticSuccessBg": "#DCFCE7",
            "semanticSuccessText": "#064E3B",
            "semanticWarningBg": "#FEF3C7",
            "semanticWarningText": "#78350F",
            "semanticErrorBg": "#FEE2E2",
            "semanticErrorText": "#7F1D1D",
            "semanticInfoBg": "#E0F2FE",
            "semanticInfoText": "#0C4A6E",
            "transitModes": {
                "standardBus": {"fill": "#1D4ED8", "ink": "#FFFFFF", "prefix": "B"},
                "electricBus": {"fill": "#00654A", "ink": "#FFFFFF", "prefix": "E"},
                "metro": {"fill": "#B84200", "ink": "#FFFFFF", "prefix": "M"},
                "waterbus": {"fill": "#7E22CE", "ink": "#FFFFFF", "prefix": "W"},
                "feederBrt": {"fill": "#F5B800", "ink": "#0F172A", "casing": "#78350F", "prefix": "F"},
                "walkBike": {"fill": "#334155", "ink": "#FFFFFF", "prefix": "🚶"},
            },
        },
        "nightCommuteDark": {
            "bgCanvas": "#0D1317",
            "bgSurface": "#162027",
            "bgSurfaceSubtle": "#1F2D37",
            "textPrimary": "#F1F5F9",
            "textSecondary": "#CBD5E1",
            "textMuted": "#94A3B8",
            "borderDefault": "#8094A4",
            "borderSubtle": "#2E3F4D",
            "brandPrimary": "#34D399",
            "brandPrimaryHover": "#10B981",
            "brandOnPrimary": "#04261C",
            "brandPrimarySoft": "#0B3B2E",
            "brandOnPrimarySoft": "#A7F3D0",
            "accentWayfinding": "#FCD34D",
            "accentOnWayfinding": "#0F172A",
            "accentWayfindingBorder": "#F59E0B",
            "accentActionOrange": "#FB923C",
            "semanticSuccessBg": "#063729",
            "semanticSuccessText": "#A7F3D0",
            "semanticWarningBg": "#3D2605",
            "semanticWarningText": "#FDE68A",
            "semanticErrorBg": "#451212",
            "semanticErrorText": "#FECACA",
            "semanticInfoBg": "#0C2B4E",
            "semanticInfoText": "#BAE6FD",
            "transitModes": {
                "standardBus": {"fill": "#38BDF8", "ink": "#082F49", "prefix": "B"},
                "electricBus": {"fill": "#34D399", "ink": "#04261C", "prefix": "E"},
                "metro": {"fill": "#FB923C", "ink": "#431407", "prefix": "M"},
                "waterbus": {"fill": "#C084FC", "ink": "#2E1065", "prefix": "W"},
                "feederBrt": {"fill": "#FCD34D", "ink": "#0F172A", "casing": "#78350F", "prefix": "F"},
                "walkBike": {"fill": "#CBD5E1", "ink": "#0F172A", "prefix": "🚶"},
            },
        },
        "easyViewHighContrast": {
            "bgCanvas": "#FFFFFF",
            "bgSurface": "#FFFFFF",
            "bgSurfaceSubtle": "#F1F5F9",
            "textPrimary": "#000000",
            "textSecondary": "#1E293B",
            "textMuted": "#1E293B",
            "borderDefault": "#0F172A",
            "borderSubtle": "#0F172A",
            "brandPrimary": "#004D38",
            "brandPrimaryHover": "#003728",
            "brandOnPrimary": "#FFFFFF",
            "brandPrimarySoft": "#D8F3E8",
            "brandOnPrimarySoft": "#004734",
            "accentWayfinding": "#FFCC00",
            "accentOnWayfinding": "#000000",
            "accentWayfindingBorder": "#0F172A",
            "accentActionOrange": "#9A3412",
            "semanticSuccessBg": "#DCFCE7",
            "semanticSuccessText": "#064E3B",
            "semanticWarningBg": "#FEF3C7",
            "semanticWarningText": "#78350F",
            "semanticErrorBg": "#FFFFFF",
            "semanticErrorText": "#991B1B",
            "semanticInfoBg": "#FFFFFF",
            "semanticInfoText": "#00447C",
            "transitModes": {
                "standardBus": {"fill": "#1E3A8A", "ink": "#FFFFFF", "prefix": "B"},
                "electricBus": {"fill": "#004D38", "ink": "#FFFFFF", "prefix": "E"},
                "metro": {"fill": "#9A3412", "ink": "#FFFFFF", "prefix": "M"},
                "waterbus": {"fill": "#581C87", "ink": "#FFFFFF", "prefix": "W"},
                "feederBrt": {"fill": "#FFCC00", "ink": "#000000", "casing": "#0F172A", "prefix": "F"},
                "walkBike": {"fill": "#0F172A", "ink": "#FFFFFF", "prefix": "🚶"},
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
        f'<span style="display:inline-grid;place-items:center;min-width:20px;height:20px;'
        f'border-radius:999px;background:rgba(255,255,255,0.22);font-weight:800;font-size:12px;'
        f'padding:0 5px">{escape(st_info["prefix"])}</span>'
    )
    border_css = f"2px solid {st_info['ink']}" if get_tokens(theme_mode)["is_easy"] else "1px solid transparent"
    return (
        f'<span style="display:inline-flex;align-items:center;gap:6px;background:{st_info["fill"]};'
        f'color:{st_info["ink"]};border:{border_css};border-radius:999px;padding:5px 11px 5px 6px;'
        f'font-size:14px;font-weight:700;font-variant-numeric:tabular-nums;line-height:1.2">'
        f'{prefix_box}<span>{escape(label)}</span></span>'
    )


def wayfinding_strip_html(
    icon: str,
    headline: str,
    subtext: str = "",
    theme_mode: str | None = None,
) -> str:
    """Dải Vàng Chỉ Dẫn (#F5B800 / #FCD34D / #FFCC00 + chữ đậm) — chỉ dùng cho bước hành động trọng tâm."""
    tk = get_tokens(theme_mode)
    c = tk["colors"]
    sub_html = f'<div style="font-size:14px;font-weight:500;margin-top:3px;opacity:0.95">{escape(subtext)}</div>' if subtext else ""
    return (
        f'<div class="sg-wayfinding" style="background:{c["accentWayfinding"]};color:{c["accentOnWayfinding"]};'
        f'border:2px solid {c["accentWayfindingBorder"]};border-radius:12px;padding:12px 15px;margin:10px 0;'
        f'font-variant-numeric:tabular-nums">'
        f'<div style="font-size:{tk["scale"]["body"]["size"]};font-weight:700;line-height:1.35">'
        f'{escape(icon)} {escape(headline)}</div>{sub_html}</div>'
    )


def plotly_theme_layout(theme_mode: str | None = None) -> dict[str, Any]:
    """Chuẩn hóa giao diện biểu đồ Plotly đồng bộ với cả 3 chế độ Sáng / Tối / Gọn & Rõ."""
    tk = get_tokens(theme_mode)
    c = tk["colors"]
    grid_color = c["borderSubtle"] if tk["is_dark"] else "#E2E8F0"
    return {
        "template": "plotly_dark" if tk["is_dark"] else "plotly_white",
        "paper_bgcolor": c["bgSurface"],
        "plot_bgcolor": c["bgSurface"],
        "font": {"family": "Be Vietnam Pro, Segoe UI, sans-serif", "color": c["textPrimary"], "size": 14 if tk["is_easy"] else 13},
        "xaxis": {"gridcolor": grid_color, "linecolor": c["borderDefault"], "tickfont": {"color": c["textSecondary"]}},
        "yaxis": {"gridcolor": grid_color, "linecolor": c["borderDefault"], "tickfont": {"color": c["textSecondary"]}},
        "hoverlabel": {"bgcolor": c["bgSurfaceSubtle"], "bordercolor": c["borderDefault"], "font": {"color": c["textPrimary"]}},
    }


def render_theme_switcher() -> str:
    """Dropdown thu gọn chuyển nhanh 3 chế độ thích ứng (không làm xê dịch chỉ số radio/segmented_control)."""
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
    """Tiêm toàn bộ Design Tokens CSS (Be Vietnam Pro / Lexend, tabular-nums, WCAG 2.2 AA/AAA)."""
    tk = get_tokens(mode)
    c = tk["colors"]
    sc = tk["scale"]
    eg = tk["ergo"]
    font = tk["font"]
    bw = eg["borderWidth"]
    rad = eg["radiusCard"]
    touch = eg["touchTargetMin"]
    gap = eg["targetGapMin"]

    css = f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&family=Lexend:wght@400;500;600;700&display=swap');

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
        --sg-font: {font};
        --sg-eta-size: {sc['etaDisplay']['size']};
        --sg-heading-size: {sc['heading']['size']};
        --sg-body-size: {sc['body']['size']};
        --sg-body-weight: {sc['body']['weight']};
        --sg-body-lh: {sc['body']['lineHeight']};
        --sg-caption-size: {sc['caption']['size']};
        --sg-touch-min: {touch};
        --sg-gap: {gap};
        --sg-bw: {bw};
        --sg-radius: {rad};
    }}

    html, body, [data-testid="stAppViewContainer"], [data-testid="stMain"], .stApp {{
        background-color: var(--sg-bg-canvas) !important;
        color: var(--sg-text-primary) !important;
        font-family: var(--sg-font) !important;
    }}

    [data-testid="stHeader"] {{
        background-color: var(--sg-bg-canvas) !important;
        border-bottom: 1px solid var(--sg-border-subtle) !important;
    }}

    [data-testid="stSidebar"],
    [data-testid="stSidebar"] > div:first-child {{
        background-color: var(--sg-bg-surface) !important;
        color: var(--sg-text-primary) !important;
        border-right: var(--sg-bw) solid var(--sg-border-subtle) !important;
    }}
    [data-testid="stSidebar"]:has([aria-expanded="true"]) {{
        width: 224px !important;
        min-width: 224px !important;
        max-width: 224px !important;
    }}
    [data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {{
        padding-top: 0.5rem !important;
        padding-left: 14px !important;
        padding-right: 14px !important;
    }}
    [data-testid="stSidebar"] [data-testid="stRadioGroup"],
    [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] {{
        flex-direction: column !important;
        gap: 4px !important;
        width: 100% !important;
        padding: 0 4px !important;
    }}
    [data-testid="stSidebar"] [data-testid="stRadioGroup"] > div {{
        position: relative !important;
        width: 100% !important;
    }}
    [data-testid="stSidebar"] [data-testid="stRadioGroup"] > div:not(:last-child)::after {{
        content: "" !important;
        position: absolute !important;
        left: 10px !important;
        right: 10px !important;
        bottom: 0 !important;
        height: 1px !important;
        background-color: var(--sg-border-subtle) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stRadioOption"],
    [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label {{
        width: 100% !important;
        background: transparent !important;
        border: none !important;
        border-radius: 0 !important;
        box-shadow: none !important;
        padding: 24px 6px !important;
        min-height: 70px !important;
        justify-content: flex-start !important;
        margin: 0 !important;
    }}
    [data-testid="stSidebar"] [data-testid="stRadioOption"] p,
    [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label p {{
        white-space: nowrap !important;
        margin: 0 !important;
    }}
    /* Ẩn hoàn toàn nút tròn radio / ô tick (child đầu tiên bên trong flex wrapper của stRadioOption) */
    [data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child {{
        display: none !important;
        width: 0 !important;
        height: 0 !important;
        margin: 0 !important;
    }}
    [data-testid="stSidebar"] [data-testid="stRadioOption"]:hover p,
    [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label:hover p {{
        color: var(--sg-brand) !important;
    }}
    [data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"],
    [data-testid="stSidebar"] [data-testid="stRadioOption"]:has(input:checked),
    [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label[data-checked="true"],
    [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label:has(input:checked) {{
        background: transparent !important;
        border: none !important;
    }}
    [data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] p,
    [data-testid="stSidebar"] [data-testid="stRadioOption"]:has(input:checked) p,
    [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label[data-checked="true"] p,
    [data-testid="stSidebar"] [data-testid="stRadio"] [role="radiogroup"] label:has(input:checked) p {{
        color: var(--sg-brand) !important;
        font-weight: 800 !important;
    }}

    .block-container {{
        padding-top: 3.4rem !important;
        padding-bottom: 3rem !important;
        max-width: 1180px !important;
    }}

    /* Typography tiếng Việt chống bết dấu & chống mờ — KHÔNG dùng !important trên p/label toàn cục để tránh đè chữ nút & tiêu đề */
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
        line-height: 1.45 !important;
        color: var(--sg-text-secondary) !important;
        margin-bottom: 2px;
    }}

    h1, h2, h3, h4, [data-testid="stMarkdownContainer"] h3, [data-testid="stMarkdownContainer"] h4 {{
        font-family: var(--sg-font) !important;
        color: var(--sg-text-primary) !important;
        font-size: var(--sg-heading-size) !important;
        font-weight: 700 !important;
        line-height: 1.38 !important;
        letter-spacing: -0.015em !important;
    }}

    [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p, small {{
        font-family: var(--sg-font) !important;
        font-size: var(--sg-caption-size) !important;
        line-height: 1.48 !important;
        color: var(--sg-text-muted) !important;
    }}

    /* Số liệu ETA / giá vé / KPI dạng tabular-nums chống rung khung */
    [data-testid="stMetricValue"], .sg-tabular {{
        font-variant-numeric: tabular-nums !important;
        font-family: var(--sg-font) !important;
    }}

    /* Thẻ nổi (Forms, Containers, Metrics, Expanders) */
    [data-testid="stForm"],
    [data-testid="stVerticalBlockBorderWrapper"] {{
        background-color: var(--sg-bg-surface) !important;
        border: var(--sg-bw) solid var(--sg-border-default) !important;
        border-radius: var(--sg-radius) !important;
        padding: 16px 18px !important;
        max-width: 100% !important;
    }}

    [data-testid="stExpander"] {{
        background-color: var(--sg-bg-surface) !important;
        border: var(--sg-bw) solid var(--sg-border-default) !important;
        border-radius: var(--sg-radius) !important;
        overflow: hidden;
    }}
    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] summary p {{
        color: var(--sg-text-primary) !important;
        font-weight: 600 !important;
        min-height: var(--sg-touch-min) !important;
        display: flex !important;
        align-items: center !important;
    }}

    [data-testid="stMetric"] {{
        background-color: var(--sg-bg-surface) !important;
        border: var(--sg-bw) solid var(--sg-border-subtle) !important;
        border-radius: var(--sg-radius) !important;
        padding: 14px 16px !important;
    }}
    [data-testid="stMetricLabel"] p {{
        color: var(--sg-text-secondary) !important;
        font-size: var(--sg-caption-size) !important;
        font-weight: 600 !important;
    }}
    [data-testid="stMetricValue"] {{
        color: var(--sg-text-primary) !important;
        font-size: var(--sg-eta-size) !important;
        font-weight: 700 !important;
    }}

    /* Nút bấm đạt chuẩn vùng chạm 48px / 60px và tương phản AAA (khớp cả kind và data-testid của Streamlit mới) */
    div.stButton > button,
    [data-testid="stFormSubmitButton"] > button,
    [data-testid="stLinkButton"] > a,
    [data-testid="stPopover"] > div > button {{
        min-height: var(--sg-touch-min) !important;
        max-width: 100% !important;
        overflow: hidden !important;
        text-overflow: ellipsis !important;
        font-family: var(--sg-font) !important;
        font-size: var(--sg-body-size) !important;
        font-weight: 600 !important;
        border-radius: 12px !important;
        white-space: nowrap !important;
        transition: background-color 0.15s ease, transform 0.1s ease, border-color 0.15s ease !important;
    }}
    div.stButton > button [data-testid="stMarkdownContainer"],
    div.stButton > button [data-testid="stMarkdownContainer"] p,
    [data-testid="stFormSubmitButton"] > button [data-testid="stMarkdownContainer"],
    [data-testid="stFormSubmitButton"] > button [data-testid="stMarkdownContainer"] p {{
        max-width: 100% !important;
        overflow: hidden !important;
        text-overflow: ellipsis !important;
        white-space: nowrap !important;
        margin: 0 !important;
    }}

    div.stButton > button[kind="primary"],
    div.stButton > button[data-testid="stBaseButton-primary"],
    [data-testid="stFormSubmitButton"] > button[kind="primary"],
    [data-testid="stFormSubmitButton"] > button[data-testid="stBaseButton-primaryFormSubmit"] {{
        background-color: var(--sg-brand) !important;
        color: var(--sg-on-brand) !important;
        border: var(--sg-bw) solid var(--sg-brand) !important;
    }}
    div.stButton > button[kind="primary"] *,
    div.stButton > button[data-testid="stBaseButton-primary"] *,
    [data-testid="stFormSubmitButton"] > button[kind="primary"] *,
    [data-testid="stFormSubmitButton"] > button[data-testid="stBaseButton-primaryFormSubmit"] * {{
        color: var(--sg-on-brand) !important;
        font-weight: 700 !important;
    }}
    div.stButton > button[kind="primary"]:hover,
    div.stButton > button[data-testid="stBaseButton-primary"]:hover,
    [data-testid="stFormSubmitButton"] > button[kind="primary"]:hover,
    [data-testid="stFormSubmitButton"] > button[data-testid="stBaseButton-primaryFormSubmit"]:hover {{
        background-color: var(--sg-brand-hover) !important;
        border-color: var(--sg-brand-hover) !important;
    }}

    div.stButton > button[kind="secondary"],
    div.stButton > button[data-testid="stBaseButton-secondary"],
    [data-testid="stFormSubmitButton"] > button[kind="secondary"],
    [data-testid="stFormSubmitButton"] > button[data-testid="stBaseButton-secondaryFormSubmit"],
    [data-testid="stLinkButton"] > a,
    [data-testid="stPopover"] > div > button {{
        background-color: var(--sg-bg-surface) !important;
        color: var(--sg-text-primary) !important;
        border: var(--sg-bw) solid var(--sg-border-default) !important;
    }}
    div.stButton > button[kind="secondary"] *,
    div.stButton > button[data-testid="stBaseButton-secondary"] *,
    [data-testid="stFormSubmitButton"] > button[kind="secondary"] *,
    [data-testid="stFormSubmitButton"] > button[data-testid="stBaseButton-secondaryFormSubmit"] *,
    [data-testid="stLinkButton"] > a *,
    [data-testid="stPopover"] > div > button * {{
        color: var(--sg-text-primary) !important;
        font-weight: 600 !important;
    }}
    div.stButton > button[kind="secondary"]:hover,
    div.stButton > button[data-testid="stBaseButton-secondary"]:hover,
    [data-testid="stLinkButton"] > a:hover {{
        background-color: var(--sg-brand-soft) !important;
        border-color: var(--sg-brand) !important;
    }}
    div.stButton > button[kind="secondary"]:hover *,
    div.stButton > button[data-testid="stBaseButton-secondary"]:hover *,
    [data-testid="stLinkButton"] > a:hover * {{
        color: var(--sg-on-brand-soft) !important;
    }}

    div.stButton > button[kind="tertiary"],
    div.stButton > button[data-testid="stBaseButton-tertiary"] {{
        min-height: 44px !important;
        color: var(--sg-text-secondary) !important;
        border: var(--sg-bw) solid var(--sg-border-subtle) !important;
        background: var(--sg-bg-surface) !important;
        padding: 0 14px !important;
    }}
    div.stButton > button[kind="tertiary"] *,
    div.stButton > button[data-testid="stBaseButton-tertiary"] * {{
        color: var(--sg-text-secondary) !important;
    }}

    /* Ẩn dòng 'Press Enter to submit form / apply' mặc định của Streamlit để không đè lên chữ trên mobile */
    [data-testid="InputInstructions"] {{
        display: none !important;
    }}

    /* Ô nhập liệu & Selectbox tương phản cao cho cả Dark Mode & Easy View */
    [data-testid="stTextInput"] input,
    [data-testid="stNumberInput"] input,
    [data-testid="stTextArea"] textarea,
    [data-testid="stDateInput"] input,
    [data-testid="stTimeInput"] input,
    [data-baseweb="select"] > div {{
        background-color: var(--sg-bg-subtle) !important;
        color: var(--sg-text-primary) !important;
        border: var(--sg-bw) solid var(--sg-border-default) !important;
        border-radius: 10px !important;
        min-height: var(--sg-touch-min) !important;
        font-family: var(--sg-font) !important;
        font-size: var(--sg-body-size) !important;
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
    }}
    [data-baseweb="popover"] li:hover {{
        background-color: var(--sg-brand-soft) !important;
    }}

    /* Radio / Tabs / Segmented control: CHỈ áp dụng dạng viên thuốc cho mục chọn trong [role="radiogroup"], KHÔNG đụng tiêu đề widget */
    [data-testid="stRadio"] [role="radiogroup"] {{
        gap: var(--sg-gap) 12px !important;
    }}
    [data-testid="stRadio"] [role="radiogroup"] label {{
        background-color: var(--sg-bg-surface) !important;
        border: var(--sg-bw) solid var(--sg-border-subtle) !important;
        border-radius: 999px !important;
        padding: 8px 16px !important;
        min-height: 44px !important;
        display: inline-flex !important;
        align-items: center !important;
        cursor: pointer !important;
    }}
    [data-testid="stRadio"] [role="radiogroup"] label p {{
        color: var(--sg-text-primary) !important;
        font-size: var(--sg-body-size) !important;
        margin: 0 !important;
    }}
    [data-testid="stRadio"] [role="radiogroup"] label[data-checked="true"],
    [data-testid="stRadio"] [role="radiogroup"] label:has(input:checked) {{
        background-color: var(--sg-brand-soft) !important;
        border-color: var(--sg-brand) !important;
    }}
    [data-testid="stRadio"] [role="radiogroup"] label[data-checked="true"] p,
    [data-testid="stRadio"] [role="radiogroup"] label:has(input:checked) p {{
        color: var(--sg-on-brand-soft) !important;
        font-weight: 700 !important;
    }}

    /* Checkbox label giữ chữ rõ, không bị đóng khung */
    [data-testid="stCheckbox"] label p {{
        color: var(--sg-text-primary) !important;
        font-size: var(--sg-body-size) !important;
    }}

    [data-testid="stTabs"] button[role="tab"] {{
        min-height: var(--sg-touch-min) !important;
        font-family: var(--sg-font) !important;
        font-size: var(--sg-body-size) !important;
        font-weight: 600 !important;
        color: var(--sg-text-secondary) !important;
    }}
    [data-testid="stTabs"] button[role="tab"][aria-selected="true"] {{
        color: var(--sg-brand) !important;
        border-bottom-color: var(--sg-brand) !important;
        font-weight: 700 !important;
    }}

    [data-testid="stSegmentedControl"] button {{
        min-height: var(--sg-touch-min) !important;
        font-family: var(--sg-font) !important;
        font-size: var(--sg-body-size) !important;
        background-color: var(--sg-bg-surface) !important;
        color: var(--sg-text-primary) !important;
        border-color: var(--sg-border-default) !important;
    }}
    [data-testid="stSegmentedControl"] button[aria-pressed="true"],
    [data-testid="stSegmentedControl"] button[aria-selected="true"] {{
        background-color: var(--sg-brand-soft) !important;
        color: var(--sg-on-brand-soft) !important;
        border-color: var(--sg-brand) !important;
        font-weight: 700 !important;
    }}

    /* Thông báo ngữ nghĩa (Semantic Alerts) đúng chuẩn tương phản AAA */
    [data-testid="stAlert"] {{
        border-radius: 12px !important;
        border-width: var(--sg-bw) !important;
    }}

    /* Bản đồ Folium bo góc mềm */
    [data-testid="stElementContainer"] iframe[title*="folium"] {{
        border-radius: var(--sg-radius) !important;
        border: var(--sg-bw) solid var(--sg-border-subtle) !important;
    }}

    /* Thành phần thương hiệu & thẻ hành trình dùng chung */
    .st-key-sg_top_header {{
        background: var(--sg-bg-surface) !important;
        border: var(--sg-bw) solid var(--sg-border-subtle) !important;
        border-radius: var(--sg-radius) !important;
        padding: 14px 18px !important;
        margin-bottom: 10px !important;
    }}
    .sg-header-divider {{
        height: 1px;
        background: var(--sg-border-subtle);
        margin: 2px 0;
    }}
    .sg-brand-bar {{
        display: flex;
        align-items: center;
        gap: 14px;
        padding: 2px 0;
        background: transparent;
        border: none;
        margin-bottom: 0;
    }}
    .sg-brand-mark {{
        display: grid;
        place-items: center;
        width: 48px;
        height: 48px;
        border-radius: 14px;
        background: var(--sg-brand);
        color: var(--sg-on-brand);
        font-weight: 800;
        font-size: 20px;
        letter-spacing: -0.5px;
        flex-shrink: 0;
    }}
    .sg-brand-title {{
        font-size: var(--sg-heading-size);
        font-weight: 800;
        color: var(--sg-text-primary);
        line-height: 1.25;
    }}
    .sg-brand-sub {{
        font-size: var(--sg-caption-size);
        color: var(--sg-text-secondary);
        margin-top: 2px;
    }}

    .journey-head {{
        padding: 18px 20px;
        border: var(--sg-bw) solid var(--sg-border-default);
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
        line-height: 1.25;
    }}
    .sg-meta-row {{
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        margin: 6px 0 12px;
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
        border: 1px solid var(--sg-success-text);
        border-radius: 999px;
        padding: 2px 10px;
        font-size: 13px;
        font-weight: 700;
    }}
    .sg-src-pill {{
        display: inline-flex;
        align-items: center;
        gap: 5px;
        background: var(--sg-brand-soft);
        color: var(--sg-on-brand-soft);
        border-radius: 999px;
        padding: 3px 10px;
        font-size: 13px;
        font-weight: 600;
    }}
    .sg-src-pill.est {{
        background: var(--sg-bg-subtle);
        color: var(--sg-text-secondary);
        border: 1px solid var(--sg-border-subtle);
    }}

    .sg-coach-card {{
        background: var(--sg-info-bg);
        color: var(--sg-info-text);
        border: var(--sg-bw) solid var(--sg-border-default);
        border-left: 5px solid var(--sg-brand);
        border-radius: var(--sg-radius);
        padding: 15px 18px;
        margin: 8px 0 12px;
        font-variant-numeric: tabular-nums;
    }}
    .sg-opt-card {{
        border-radius: var(--sg-radius);
        padding: 12px 14px;
        margin-bottom: 8px;
        background: var(--sg-bg-surface);
        border: var(--sg-bw) solid var(--sg-border-subtle);
        color: var(--sg-text-primary);
        font-variant-numeric: tabular-nums;
    }}
    .sg-opt-card.active {{
        border: 2px solid var(--sg-brand);
        background: var(--sg-brand-soft);
        color: var(--sg-on-brand-soft);
    }}
    .st-key-sg_opt_cards div.stButton > button {{
        white-space: normal !important;
        text-align: left !important;
        justify-content: flex-start !important;
        align-items: flex-start !important;
        height: auto !important;
        padding: 12px 14px !important;
        border-radius: var(--sg-radius) !important;
        line-height: 1.4 !important;
    }}
    .st-key-sg_opt_cards div.stButton > button [data-testid="stMarkdownContainer"],
    .st-key-sg_opt_cards div.stButton > button [data-testid="stMarkdownContainer"] p {{
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: clip !important;
        text-align: left !important;
        font-weight: 500 !important;
    }}
    .st-key-sg_opt_cards div.stButton > button[kind="primary"],
    .st-key-sg_opt_cards div.stButton > button[data-testid="stBaseButton-primary"] {{
        background-color: var(--sg-brand-soft) !important;
        border: 2px solid var(--sg-brand) !important;
        color: var(--sg-on-brand-soft) !important;
    }}
    .st-key-sg_opt_cards div.stButton > button[kind="primary"] *,
    .st-key-sg_opt_cards div.stButton > button[data-testid="stBaseButton-primary"] * {{
        color: var(--sg-on-brand-soft) !important;
    }}
    .st-key-sg_opt_cards div.stButton > button[kind="secondary"],
    .st-key-sg_opt_cards div.stButton > button[data-testid="stBaseButton-secondary"] {{
        background-color: var(--sg-bg-surface) !important;
        border: var(--sg-bw) solid var(--sg-border-subtle) !important;
        color: var(--sg-text-primary) !important;
    }}

    .sg-stepper {{
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 8px;
        padding: 12px 14px;
        background: var(--sg-bg-subtle);
        border: var(--sg-bw) solid var(--sg-border-subtle);
        border-radius: 12px;
        margin: 8px 0 12px;
    }}

    .sg-leg-card {{
        background: var(--sg-bg-surface);
        border: var(--sg-bw) solid var(--sg-border-subtle);
        border-radius: 12px;
        padding: 12px 14px;
        margin: 8px 0;
        color: var(--sg-text-primary);
        font-variant-numeric: tabular-nums;
    }}

    .sg-trip-banner {{
        border-radius: var(--sg-radius);
        padding: 16px 18px;
        margin-bottom: 12px;
        border: var(--sg-bw) solid var(--sg-border-default);
        font-variant-numeric: tabular-nums;
    }}

    [data-testid="stVerticalBlock"] {{
        gap: 0.78rem;
    }}

    @media (max-width: 640px) {{
        .block-container {{
            padding-left: 0.9rem !important;
            padding-right: 0.9rem !important;
        }}
        .sg-brand-bar {{
            padding: 10px 12px;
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
    - 🔊 Đọc hướng dẫn tiếng Việt (Web Speech API, không cần mạng ngoài)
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
        gap: 8px;
        align-items: center;
      }}
      button {{
        flex: 1;
        min-height: {touch};
        padding: 8px 12px;
        border-radius: 12px;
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
        transition: background 0.15s, border-color 0.15s;
      }}
      button:hover {{
        background: {c['brandPrimarySoft']};
        color: {c['brandOnPrimarySoft']};
        border-color: {c['brandPrimary']};
      }}
      button.speaking {{
        background: {c['accentWayfinding']};
        color: {c['accentOnWayfinding']};
        border-color: {c['accentWayfindingBorder']};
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
        <button id="shareBtn_{key_suffix}" type="button">📤 Gửi người thân</button>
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
