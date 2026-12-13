"""M05: Dựng bản đồ Folium cho hành trình đa phương thức (Đi bộ / Xe buýt / Metro) có ghi nguồn."""

from __future__ import annotations

from html import escape
from typing import Any

import folium
from branca.element import MacroElement
from folium.plugins import FastMarkerCluster, Fullscreen
from jinja2 import Template

from src.services.service_hours import rows
from src.services.osm_network import OSM_CREDIT, OSM_LICENSE_URL, load_osm_routes, geometry_lines, match_leg_geometry
from src.ui.theme import get_theme_mode, get_tokens, transit_style

MODE_STYLES: dict[str, dict[str, Any]] = {
    "metro": {"color": "#B84200", "weight": 7, "opacity": 0.94, "dash_array": None, "label": "Metro số 1"},
    "bus": {"color": "#1D4ED8", "weight": 5, "opacity": 0.92, "dash_array": None, "label": "Xe buýt"},
    "walk": {"color": "#334155", "weight": 4, "opacity": 0.90, "dash_array": "3, 9", "label": "Đi bộ"},
}

HCMC_CENTER = (10.7900, 106.7300)


class LiveGPSControl(MacroElement):
    """Nút theo dõi GPS trực tiếp kiểu Google Maps / BusMap (watchPosition)."""

    _template = Template("""
        {% macro script(this, kwargs) %}
        (function() {
            var map = {{ this._parent.get_name() }};
            if (!map) return;

            if (!document.getElementById('sg-live-gps-style')) {
                var style = document.createElement('style');
                style.id = 'sg-live-gps-style';
                style.textContent = `
                    @keyframes sg-gps-pulse {
                        0% { transform: scale(0.8); opacity: 0.75; }
                        70% { transform: scale(2.4); opacity: 0; }
                        100% { transform: scale(2.4); opacity: 0; }
                    }
                    .sg-gps-dot-wrap {
                        position: relative;
                        width: 18px;
                        height: 18px;
                    }
                    .sg-gps-dot-wrap::after {
                        content: '';
                        position: absolute;
                        inset: 0;
                        border-radius: 50%;
                        background: rgba(26, 115, 232, 0.45);
                        animation: sg-gps-pulse 1.8s ease-out infinite;
                    }
                    .sg-gps-dot {
                        position: relative;
                        z-index: 2;
                        width: 18px;
                        height: 18px;
                        border-radius: 50%;
                        background: #1A73E8;
                        border: 3px solid #ffffff;
                        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.35);
                        box-sizing: border-box;
                    }
                    .sg-gps-btn {
                        width: 38px;
                        height: 38px;
                        border-radius: 50%;
                        background: #ffffff;
                        color: #3c4043;
                        border: none;
                        box-shadow: 0 2px 6px rgba(0,0,0,0.28);
                        cursor: pointer;
                        display: flex;
                        align-items: center;
                        justify-content: center;
                        transition: background 0.2s, color 0.2s, transform 0.15s;
                    }
                    .sg-gps-btn:hover { background: #f1f3f4; }
                    .sg-gps-btn:active { transform: scale(0.95); }
                    .sg-gps-btn.tracking {
                        color: #1A73E8;
                        box-shadow: 0 0 0 2px rgba(26,115,232,0.35), 0 2px 6px rgba(0,0,0,0.25);
                    }
                    .sg-gps-btn.following {
                        background: #1A73E8;
                        color: #ffffff;
                    }
                    .sg-gps-pill {
                        background: rgba(255, 255, 255, 0.94);
                        color: #202124;
                        font: 600 12px/1.3 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
                        padding: 5px 10px;
                        border-radius: 999px;
                        box-shadow: 0 2px 6px rgba(0,0,0,0.2);
                        display: none;
                        max-width: 260px;
                        white-space: nowrap;
                        overflow: hidden;
                        text-overflow: ellipsis;
                    }
                `;
                document.head.appendChild(style);
            }

            var watchId = null;
            var following = false;
            var firstFix = true;
            var gpsMarker = null;
            var gpsCircle = null;
            var lastLatLng = null;

            var gpsIcon = L.divIcon({
                className: 'sg-gps-icon',
                html: '<div class="sg-gps-dot-wrap"><div class="sg-gps-dot"></div></div>',
                iconSize: [18, 18],
                iconAnchor: [9, 9]
            });

            var statusPill = null;
            var gpsBtn = null;

            function setStatus(text, show) {
                if (!statusPill) return;
                statusPill.textContent = text || '';
                statusPill.style.display = show ? 'block' : 'none';
            }

            function updateButtonState() {
                if (!gpsBtn) return;
                gpsBtn.classList.remove('tracking', 'following');
                if (watchId !== null) {
                    gpsBtn.classList.add(following ? 'following' : 'tracking');
                    gpsBtn.title = following
                        ? 'GPS đang bám theo vị trí (nhấn để tắt)'
                        : 'GPS đang bật (nhấn để đưa bản đồ về vị trí của bạn)';
                } else {
                    gpsBtn.title = 'Bật GPS theo dõi vị trí trực tiếp';
                }
            }

            function onPosition(pos) {
                var lat = pos.coords.latitude;
                var lng = pos.coords.longitude;
                var acc = Math.round(pos.coords.accuracy || 0);
                var speedKmh = (typeof pos.coords.speed === 'number' && pos.coords.speed > 0.3)
                    ? ' · ' + Math.round(pos.coords.speed * 3.6) + ' km/h'
                    : '';
                lastLatLng = [lat, lng];

                var popupText = '<b>Vị trí của bạn</b><br>Sai số khoảng ±' + acc + ' m' + speedKmh;
                if (!gpsMarker) {
                    gpsMarker = L.marker(lastLatLng, { icon: gpsIcon, zIndexOffset: 1200 })
                        .bindPopup(popupText)
                        .addTo(map);
                } else {
                    gpsMarker.setLatLng(lastLatLng).setPopupContent(popupText);
                }

                if (!gpsCircle) {
                    gpsCircle = L.circle(lastLatLng, {
                        radius: Math.min(acc, 500),
                        color: '#1A73E8',
                        weight: 1,
                        fillColor: '#1A73E8',
                        fillOpacity: 0.14,
                        interactive: false
                    }).addTo(map);
                } else {
                    gpsCircle.setLatLng(lastLatLng).setRadius(Math.min(acc, 500));
                }

                if (following) {
                    if (firstFix) {
                        map.flyTo(lastLatLng, Math.max(map.getZoom(), 16), { duration: 0.7 });
                    } else {
                        map.panTo(lastLatLng, { animate: true, duration: 0.5 });
                    }
                    setStatus('🟢 GPS đang bám theo (±' + acc + ' m)' + speedKmh, true);
                } else {
                    setStatus('🔵 GPS trực tiếp (±' + acc + ' m)' + speedKmh, true);
                }
                firstFix = false;
                updateButtonState();
            }

            function onError(err) {
                var msg = '⚠️ Không lấy được GPS';
                if (!window.isSecureContext) {
                    msg = '⚠️ GPS cần mở qua localhost hoặc HTTPS';
                } else if (err && err.code === 1) {
                    msg = '⚠️ Bạn chưa cấp quyền vị trí cho trình duyệt';
                } else if (err && err.code === 2) {
                    msg = '⚠️ Chưa tìm thấy tín hiệu GPS';
                } else if (err && err.code === 3) {
                    msg = '⚠️ Hết thời gian chờ tín hiệu GPS';
                }
                setStatus(msg, true);
                if (err && err.code === 1) {
                    stopWatch();
                }
            }

            function startWatch(shouldFollow) {
                if (!navigator.geolocation) {
                    setStatus('⚠️ Trình duyệt không hỗ trợ GPS', true);
                    return;
                }
                following = !!shouldFollow;
                if (watchId === null) {
                    firstFix = true;
                    if (following) setStatus('⏳ Đang định vị GPS...', true);
                    watchId = navigator.geolocation.watchPosition(onPosition, onError, {
                        enableHighAccuracy: true,
                        maximumAge: 1000,
                        timeout: 15000
                    });
                } else if (following && lastLatLng) {
                    map.flyTo(lastLatLng, Math.max(map.getZoom(), 16), { duration: 0.6 });
                    setStatus('🟢 GPS đang bám theo', true);
                }
                updateButtonState();
            }

            function stopWatch() {
                if (watchId !== null) {
                    navigator.geolocation.clearWatch(watchId);
                    watchId = null;
                }
                following = false;
                if (gpsMarker) { map.removeLayer(gpsMarker); gpsMarker = null; }
                if (gpsCircle) { map.removeLayer(gpsCircle); gpsCircle = null; }
                lastLatLng = null;
                setStatus('', false);
                updateButtonState();
            }

            map.on('dragstart', function() {
                if (following) {
                    following = false;
                    updateButtonState();
                    setStatus('🔵 GPS trực tiếp · chạm 🎯 để bám theo', true);
                }
            });

            var GpsButtonControl = L.Control.extend({
                options: { position: 'bottomright' },
                onAdd: function() {
                    var container = L.DomUtil.create('div', 'leaflet-bar');
                    container.style.border = 'none';
                    container.style.boxShadow = 'none';
                    container.style.marginBottom = '10px';
                    gpsBtn = L.DomUtil.create('button', 'sg-gps-btn', container);
                    gpsBtn.type = 'button';
                    gpsBtn.title = 'Bật GPS theo dõi vị trí trực tiếp';
                    gpsBtn.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"></circle><path d="M12 2v3m0 14v3M2 12h3m14 0h3"></path><circle cx="12" cy="12" r="7"></circle></svg>';
                    L.DomEvent.disableClickPropagation(container);
                    L.DomEvent.on(gpsBtn, 'click', function(e) {
                        L.DomEvent.preventDefault(e);
                        if (watchId === null) {
                            startWatch(true);
                        } else if (!following) {
                            startWatch(true);
                        } else {
                            stopWatch();
                        }
                    });
                    return container;
                }
            });

            var GpsStatusControl = L.Control.extend({
                options: { position: 'bottomleft' },
                onAdd: function() {
                    statusPill = L.DomUtil.create('div', 'sg-gps-pill');
                    L.DomEvent.disableClickPropagation(statusPill);
                    return statusPill;
                }
            });

            map.addControl(new GpsButtonControl());
            map.addControl(new GpsStatusControl());

            // Tự động hiện chấm xanh GPS nếu trình duyệt đã cấp quyền sẵn (không cướp khung nhìn lộ trình)
            if (navigator.permissions && navigator.permissions.query) {
                navigator.permissions.query({ name: 'geolocation' }).then(function(res) {
                    if (res.state === 'granted') {
                        startWatch(false);
                    }
                }).catch(function() {});
            }

            window.addEventListener('beforeunload', function() {
                if (watchId !== null && navigator.geolocation) {
                    navigator.geolocation.clearWatch(watchId);
                }
            });
        })();
        {% endmacro %}
    """)

    def __init__(self) -> None:
        super().__init__()
        self._name = "LiveGPSControl"


def _map_text(value: str) -> str:
    return escape(value).replace("`", "&#96;").replace("$", "&#36;").replace("\\", "&#92;")


def _base_map(center: tuple[float, float], zoom: int, theme_mode: str | None = None) -> folium.Map:
    active_mode = theme_mode or get_theme_mode()
    is_dark = active_mode == "nightCommuteDark"
    fmap = folium.Map(
        location=center,
        zoom_start=zoom,
        tiles=None,
        control_scale=True,
        prefer_canvas=True,
    )
    osm_credit = f'<a href="{OSM_LICENSE_URL}">{OSM_CREDIT}</a>'
    folium.TileLayer(
        tiles="https://mt{s}.google.com/vt/lyrs=m&x={x}&y={y}&z={z}&hl=vi",
        attr=f"Google Maps · {osm_credit}",
        name="Google Maps (Đường phố)",
        subdomains=["0", "1", "2", "3"],
        max_zoom=20,
        show=not is_dark,
    ).add_to(fmap)
    folium.TileLayer(
        tiles="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
        attr=f"&copy; CARTO Dark · {osm_credit}",
        name="Bản đồ tối (Dịu mắt ban đêm)",
        max_zoom=20,
        show=is_dark,
    ).add_to(fmap)
    folium.TileLayer(
        tiles="https://mt{s}.google.com/vt/lyrs=y&x={x}&y={y}&z={z}&hl=vi",
        attr=f"Google Satellite · {osm_credit}",
        name="Google Vệ tinh",
        subdomains=["0", "1", "2", "3"],
        max_zoom=20,
        show=False,
    ).add_to(fmap)
    folium.TileLayer(
        tiles="https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png",
        attr=f"&copy; CARTO · {osm_credit}",
        name="Bản đồ sáng (Voyager)",
        max_zoom=20,
        show=False,
    ).add_to(fmap)
    folium.TileLayer(
        tiles="OpenStreetMap",
        attr=osm_credit,
        name="OpenStreetMap",
        show=False,
    ).add_to(fmap)

    folium.LayerControl(position="topright", collapsed=True).add_to(fmap)
    Fullscreen(position="topright", title="Toàn màn hình", title_cancel="Thu nhỏ").add_to(fmap)
    LiveGPSControl().add_to(fmap)
    return fmap


def _fit_map(fmap: folium.Map, coords: list[tuple[float, float]]) -> None:
    lats, lons = zip(*coords)
    bounds = [(min(lats), min(lons)), (max(lats), max(lons))]
    fmap.fit_bounds(bounds, padding=(40, 40), max_zoom=17)


def build_network_map(
    routes: list[dict],
    mode: str,
    show_stops: bool = True,
    theme_mode: str | None = None,
) -> folium.Map:
    """Hiển thị nguyên hình học tuyến OSM theo bảng màu an toàn mù màu."""
    active_mode = theme_mode or get_theme_mode()
    fmap = _base_map(HCMC_CENTER, 11, theme_mode=active_mode)
    bounds = []
    for route in routes:
        ref = route.get("ref") or ("M1" if mode == "metro" else None)
        ts = transit_style(mode, ref, active_mode)
        color = ts["fill"]
        weight = int(ts["weight"])
        label = _map_text(f"[{ts['prefix']}] " + (route["n"] or route["ref"] or "Tuyến buýt"))
        lines = geometry_lines(route)
        if lines:
            folium.PolyLine(
                locations=lines, tooltip=label, color=color,
                weight=weight if show_stops else 2,
                opacity=0.92 if show_stops else 0.45,
            ).add_to(fmap)
            bounds.extend(point for line in lines for point in line)
        if show_stops:
            for order, (lon, lat, name) in enumerate(route.get("s", []), start=1):
                folium.CircleMarker(
                    [lat, lon], radius=4, color=color, fill=True,
                    fill_color="#FFFFFF", fill_opacity=0.95,
                    tooltip=f"{order}. {_map_text(name or 'Trạm chưa có tên')}",
                ).add_to(fmap)
                bounds.append((lat, lon))
    if bounds:
        _fit_map(fmap, bounds)
    return fmap


def build_route_map(
    option: dict[str, Any],
    stop_map: dict[str, dict[str, Any]] | None = None,
    theme_mode: str | None = None,
) -> folium.Map:
    """Tạo bản đồ Folium mã hóa 3 lớp (màu an toàn mù màu + tiền tố B/E/M + kiểu nét đường)."""
    active_mode = theme_mode or get_theme_mode()
    tk = get_tokens(active_mode)
    c = tk["colors"]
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
        center_lat = sum(pt[0] for pt in all_coords) / len(all_coords)
        center_lon = sum(pt[1] for pt in all_coords) / len(all_coords)
        center = (center_lat, center_lon)
    else:
        center = HCMC_CENTER

    fmap = _base_map(center, 13, theme_mode=active_mode)

    nearby = option.get("nearby", [])
    for stop in nearby:
        label = _map_text(stop["name"])
        routes = _map_text(" · ".join(stop["routes"]))
        folium.Marker(stop["point"], icon=_pin("bus", c["brandPrimary"], small=True, ink=c["brandOnPrimary"]),
                      tooltip=label, popup=f"<b>{label}</b><br>{routes}").add_to(fmap)

    marked = set()
    casing_color = "#0D1317" if tk["is_dark"] else "#FFFFFF"
    for leg in legs:
        mode = leg["mode"]
        shape = leg.get("shape") or match_leg_geometry(leg)
        coords = shape or leg.get("coordinates", [])
        if len(coords) < 2:
            continue
        all_coords.extend(coords)
        ref = leg.get("bus_ref") or leg.get("route_code") or ""
        ts = transit_style(mode, ref, active_mode)
        color = ts["fill"]
        label = _map_text(f"[{ts['prefix']}] {ts['label']} {str(ref).split('_')[0]} · {leg['planned_minutes']:.0f} phút")
        if not shape:
            label += " · Nối điểm minh họa"
        dash = ("3, 9" if mode == "walk" else None) if shape else "8, 10"
        outer_w = 12 if mode == "metro" else 10
        inner_w = 5 if mode == "walk" else (7 if mode == "metro" else 6)
        folium.PolyLine(coords, color=casing_color, weight=outer_w, opacity=0.92, dash_array=dash).add_to(fmap)
        folium.PolyLine(coords, tooltip=label, color=color, weight=inner_w,
                        opacity=0.97, dash_array=dash).add_to(fmap)
        names = leg.get("stop_names", [])
        for j, (code, point) in enumerate(zip(leg["stop_codes"], leg["coordinates"])):
            name = _map_text(names[j] if j < len(names) else code)
            if code in marked or code in (option["path"][0], option["path"][-1]):
                continue
            if j in (0, len(names) - 1):
                continue
            marked.add(code)
            folium.CircleMarker(point, radius=4.5, weight=2, color=color, fill=True,
                                fill_color=casing_color, fill_opacity=1, tooltip=name, popup=name).add_to(fmap)

    # Điểm chuyển tuyến nổi bật bằng Vàng Chỉ Dẫn (#F5B800 + viền nâu đậm #78350F)
    for before, after in zip(legs, legs[1:]):
        point = after["coordinates"][0]
        title = _map_text(after["from_stop_name"])
        onward = "Đi bộ" if after["mode"] == "walk" else "Lên " + (
            "Metro 1" if after["mode"] == "metro" else "buýt " + _map_text(after.get("bus_ref") or after["route_code"]))
        info = f"<b>{title}</b><br>{onward}"
        icon_sym = "bus" if after["mode"] == "bus" else ("train" if after["mode"] == "metro" else "street-view")
        folium.Marker(
            point,
            tooltip=info,
            popup=info,
            z_index_offset=600,
            icon=_pin(icon_sym, c["accentWayfinding"], ink=c["accentOnWayfinding"], border=c["accentWayfindingBorder"]),
        ).add_to(fmap)

    if legs:
        endpoints = [
            (0, "A", c["brandPrimary"], c["brandOnPrimary"], "Điểm đi"),
            (-1, "B", c["accentActionOrange"], "#FFFFFF", "Điểm đến"),
        ]
        for index, letter, color, ink, title in endpoints:
            leg = legs[index]
            name = _map_text(leg["from_stop_name"] if index == 0 else leg["to_stop_name"])
            if leg["coordinates"]:
                folium.Marker(leg["coordinates"][index], tooltip=f"{title} · {name}",
                              popup=f"<b>{title}</b><br>{name}", z_index_offset=900,
                              icon=_pin(letter, color, ink=ink)).add_to(fmap)
    if len(all_coords) >= 2:
        _fit_map(fmap, all_coords)
    return fmap


def _pin(symbol, color, small=False, ink="#FFFFFF", border="#FFFFFF"):
    size = 24 if small else 34
    value = symbol if symbol in ("A", "B", "M", "E", "B1") else f'<i class="fa fa-{symbol}" aria-hidden="true"></i>'
    html = (f'<div style="display:grid;place-items:center;width:{size}px;height:{size}px;'
            f'background:{color};color:{ink};border:2.5px solid {border};border-radius:50%;'
            f'font:800 {size // 2}px \'Be Vietnam Pro\',Arial;box-shadow:0 2px 6px rgba(15,23,42,0.38)">{value}</div>')
    return folium.DivIcon(html=html, class_name="transit-pin", icon_size=(size, size),
                          icon_anchor=(size // 2, size // 2))


def city_map(theme_mode: str | None = None):
    """Nhóm trạm đang khai thác trên trình duyệt theo bộ màu Urban Eco-Wayfinding."""
    active_mode = theme_mode or get_theme_mode()
    tk = get_tokens(active_mode)
    c = tk["colors"]
    bus_fill = c["brandPrimary"]
    bus_ink = c["brandOnPrimary"]
    metro_fill = c["transitModes"]["metro"]["fill"]
    metro_ink = c["transitModes"]["metro"]["ink"]

    fmap = _base_map((10.778, 106.696), 13, theme_mode=active_mode)
    data = [
        [float(r["Lat"]), float(r["Lng"]), _map_text(r["Name"]), _map_text(r["Routes"]), _map_text(r["Street"])]
        for r in rows("stops.csv")
        if (r.get("Status") or "").strip() == "Đang khai thác"
    ]
    callback = f"""
    function (row) {{
        const badge = L.divIcon({{className:'stop-dot',iconSize:[26,26],iconAnchor:[13,13],
            html:'<div style="background:{bus_fill};color:{bus_ink};border:2px solid white;box-shadow:0 2px 5px rgba(15,23,42,0.35);border-radius:50%;text-align:center;line-height:22px"><i class="fa fa-bus"></i></div>'}});
        return L.marker([row[0],row[1]], {{icon:badge,title:row[2]}})
            .bindTooltip(row[2])
            .bindPopup('<b>'+row[2]+'</b><br>'+row[4]+'<br><b style="color:{bus_fill}">'+row[3]+'</b>');
    }}
    """
    cluster = f"""function (group) {{
        return L.divIcon({{className:'stop-count',iconSize:[36,36],
          html:'<div style="height:36px;line-height:30px;background:{bus_fill};color:{bus_ink};font-weight:800;text-align:center;border:3px solid {c["brandPrimarySoft"]};border-radius:50%">'+group.getChildCount()+'</div>'}});
    }}"""
    FastMarkerCluster(data, callback=callback, icon_create_function=cluster, max_cluster_radius=48,
                      show_coverage_on_hover=False).add_to(fmap)
    for route in load_osm_routes("metro")[:1]:
        folium.PolyLine(geometry_lines(route), color="#FFFFFF", weight=9, opacity=0.9).add_to(fmap)
        folium.PolyLine(geometry_lines(route), color=metro_fill, weight=5, tooltip="[M] Metro số 1").add_to(fmap)
    from src.services.city_planner import network
    points, names, *_ = network()
    for code in points:
        if code.startswith("M1-"):
            folium.Marker(points[code], icon=_pin("train", metro_fill, ink=metro_ink), tooltip="[M] " + names[code],
                          popup="<b>Metro số 1</b><br>" + names[code]).add_to(fmap)
    return fmap
