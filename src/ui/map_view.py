"""M05: Dựng bản đồ Folium cho hành trình đa phương thức (Đi bộ / Xe buýt / Metro) có ghi nguồn."""

from __future__ import annotations

from html import escape
from typing import Any

import folium

from src.services.osm_network import OSM_CREDIT, OSM_LICENSE_URL, geometry_lines, match_leg_geometry

MODE_STYLES: dict[str, dict[str, Any]] = {
    "metro": {"color": "#1565C0", "weight": 6, "opacity": 0.9, "dash_array": None, "label": "Metro số 1"},
    "bus": {"color": "#2E7D32", "weight": 5, "opacity": 0.88, "dash_array": None, "label": "Xe buýt"},
    "walk": {"color": "#EF6C00", "weight": 4, "opacity": 0.85, "dash_array": "6, 8", "label": "Đi bộ"},
}

HCMC_CENTER = (10.7900, 106.7300)


def _map_text(value: str) -> str:
    return escape(value).replace("`", "&#96;").replace("$", "&#36;").replace("\\", "&#92;")


def _base_map(center: tuple[float, float], zoom: int) -> folium.Map:
    return folium.Map(
        location=center,
        zoom_start=zoom,
        tiles="OpenStreetMap",
        attr=f'<a href="{OSM_LICENSE_URL}">{OSM_CREDIT}</a>',
        control_scale=True,
    )


def _fit_map(fmap: folium.Map, coords: list[tuple[float, float]]) -> None:
    lats, lons = zip(*coords)
    bounds = [(min(lats), min(lons)), (max(lats), max(lons))]
    fmap.fit_bounds(bounds, padding=(25, 25), max_zoom=15)


def build_network_map(routes: list[dict], mode: str, show_stops: bool = True) -> folium.Map:
    """Hiển thị nguyên hình học tuyến OSM, kể cả các phần đường rời."""
    fmap = _base_map(HCMC_CENTER, 11)
    style = MODE_STYLES[mode]
    bounds = []
    for route in routes:
        label = _map_text(route["n"] or route["ref"] or "Tuyến buýt")
        lines = geometry_lines(route)
        if lines:
            folium.PolyLine(
                locations=lines, tooltip=label, color=style["color"],
                weight=style["weight"] if show_stops else 2,
                opacity=0.9 if show_stops else 0.45,
            ).add_to(fmap)
            bounds.extend(point for line in lines for point in line)
        if show_stops:
            for order, (lon, lat, name) in enumerate(route.get("s", []), start=1):
                folium.CircleMarker(
                    [lat, lon], radius=4, color=style["color"], fill=True,
                    fill_opacity=0.95, tooltip=f"{order}. {_map_text(name or 'Trạm chưa có tên')}",
                ).add_to(fmap)
                bounds.append((lat, lon))
    if bounds:
        _fit_map(fmap, bounds)
    return fmap


def build_route_map(
    option: dict[str, Any],
    stop_map: dict[str, dict[str, Any]] | None = None,
) -> folium.Map:
    """Tạo bản đồ Folium hiển thị các chặng và ga/trạm của phương án đã chọn."""
    legs = option.get("legs", [])
    all_coords: list[tuple[float, float]] = []
    for leg in legs:
        for pt in leg.get("coordinates", []):
            all_coords.append((float(pt[0]), float(pt[1])))

    if not all_coords and stop_map:
        for code in option.get("path", []):
            s = stop_map.get(code)
            if s and s.get("lat") is not None and s.get("lon") is not None:
                all_coords.append((float(s["lat"]), float(s["lon"])))

    if all_coords:
        center_lat = sum(c[0] for c in all_coords) / len(all_coords)
        center_lon = sum(c[1] for c in all_coords) / len(all_coords)
        center = (center_lat, center_lon)
    else:
        center = HCMC_CENTER

    fmap = _base_map(center, 13)

    # Giữ riêng tọa độ trạm và đường chạy để marker không bị gắn lên đỉnh hình học.
    for leg in legs:
        shape = match_leg_geometry(leg)
        coords = shape or leg.get("coordinates", [])
        if len(coords) < 2:
            continue
        all_coords.extend(coords)
        mode = leg.get("mode", "bus")
        style = MODE_STYLES.get(mode, MODE_STYLES["bus"])
        route_txt = f" ({_map_text(leg['route_code'])})" if leg.get("route_code") else ""
        source = "Hình học OpenStreetMap" if shape else "Nối trạm minh họa"
        tooltip = (
            f"Chặng {leg['leg_order']}: {style['label']}{route_txt} — "
            f"{_map_text(leg['from_stop_name'])} → {_map_text(leg['to_stop_name'])} "
            f"({leg['planned_minutes']:.1f} phút) · {source}"
        )
        poly_kwargs: dict[str, Any] = {
            "color": style["color"],
            "weight": style["weight"],
            "opacity": style["opacity"],
            "tooltip": tooltip,
        }
        if not shape:
            poly_kwargs["dash_array"] = style["dash_array"] or "3, 7"
        folium.PolyLine(locations=coords, **poly_kwargs).add_to(fmap)

    # Vẽ marker điểm bắt đầu, các điểm chuyển tuyến và điểm kết thúc
    drawn_stops: set[str] = set()
    path = option.get("path", [])
    start_code = path[0] if path else None
    goal_code = path[-1] if path else None

    for leg in legs:
        for idx_s, code in enumerate(leg.get("stop_codes", [])):
            if code in drawn_stops:
                continue
            stop = (stop_map or {}).get(code, {})
            lat, lon = stop.get("lat"), stop.get("lon")
            if lat is None or lon is None:
                coords_list = leg.get("coordinates", [])
                if len(coords_list) != len(leg["stop_codes"]):
                    continue
                lat, lon = coords_list[idx_s]
            names = leg.get("stop_names", [])
            name = _map_text(names[idx_s] if idx_s < len(names) else code)
            marker_code = _map_text(code)
            drawn_stops.add(code)

            if code == start_code:
                icon = folium.Icon(color="green", icon="play", prefix="fa")
                popup = f"<b>Điểm đi:</b> {name} ({marker_code})"
                folium.Marker([lat, lon], popup=popup, tooltip=f"Điểm đi: {name}", icon=icon).add_to(fmap)
            elif code == goal_code:
                icon = folium.Icon(color="red", icon="flag-checkered", prefix="fa")
                popup = f"<b>Điểm đến:</b> {name} ({marker_code})"
                folium.Marker([lat, lon], popup=popup, tooltip=f"Điểm đến: {name}", icon=icon).add_to(fmap)
            elif idx_s == 0 or idx_s == len(leg["stop_codes"]) - 1:
                folium.CircleMarker(
                    location=[lat, lon],
                    radius=6,
                    color="#E65100",
                    fill=True,
                    fill_color="#FFB300",
                    fill_opacity=0.95,
                    tooltip=f"Điểm nối / dừng: {name} ({marker_code})",
                ).add_to(fmap)
            else:
                folium.CircleMarker(
                    location=[lat, lon],
                    radius=4,
                    color="#37474F",
                    fill=True,
                    fill_color="#FFFFFF",
                    fill_opacity=0.9,
                    tooltip=f"{name} ({marker_code})",
                ).add_to(fmap)

    if len(all_coords) >= 2:
        _fit_map(fmap, all_coords)

    return fmap
