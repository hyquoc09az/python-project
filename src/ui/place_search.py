"""Component nhập địa chỉ có đếm ký tự (0/180), nút đảo chiều cạnh bên, dải địa điểm quen và gợi ý vị trí thật."""

from __future__ import annotations

from typing import Any

import streamlit as st

from src.services.walking import GEOCODER, _places
from src.ui.theme import get_tokens

_HTML = """
<div class="ps-root">
  <div class="ps-card">
    <div class="ps-inputs-row">
      <div class="ps-fields"></div>
      <button type="button" class="ps-swap-btn" title="Đảo chiều điểm đi và điểm đến" aria-label="Đảo chiều" hidden>
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M7 16V4m0 0L3 8m4-4l4 4"/>
          <path d="M17 8v12m0 0l4-4m-4 4l-4-4"/>
        </svg>
      </button>
    </div>
    <div class="ps-fav-pills" hidden></div>
    <div class="ps-online-wrap" hidden>
      <label class="ps-check-row">
        <input type="checkbox" class="ps-online-check" />
        <span class="ps-check-text">Tìm trên map online</span>
      </label>
    </div>
    <button type="button" class="ps-submit-btn"></button>
  </div>
</div>
"""

_CSS = """
.ps-root {
  width: 100%;
  font-family: var(--ps-font, 'Be Vietnam Pro', sans-serif);
  color: var(--ps-text, #0F172A);
  box-sizing: border-box;
}
.ps-root * {
  box-sizing: border-box;
}
.ps-card.is-bordered {
  background: var(--ps-surface, #FFFFFF);
  border: var(--ps-bw, 1.5px) solid var(--ps-border-subtle, #CBD5C9);
  border-radius: var(--ps-radius, 12px);
  padding: 16px;
}
.ps-inputs-row {
  display: flex;
  align-items: center;
  gap: 10px;
}
.ps-fields {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.ps-swap-btn {
  width: 48px;
  height: 48px;
  margin-top: 20px;
  border-radius: 10px;
  border: var(--ps-bw, 1.5px) solid var(--ps-border, #70826E);
  background: var(--ps-canvas, #F5F6F1);
  color: var(--ps-text, #162019);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
  transition: background-color 0.14s ease, border-color 0.14s ease, color 0.14s ease;
}
.ps-swap-btn:hover {
  background: var(--ps-brand-soft, #E8F5EC);
  border-color: var(--ps-brand, #1B6B3A);
  color: var(--ps-on-brand-soft, #14532D);
}
.ps-swap-btn[hidden] {
  display: none !important;
}
.ps-field {
  position: relative;
}
.ps-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 4px;
}
.ps-label-actions {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}
.ps-gps-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 11px;
  min-height: 32px;
  border-radius: 8px;
  border: var(--ps-bw, 1.5px) solid var(--ps-brand, #1B6B3A);
  background: var(--ps-brand-soft, #E8F5EC);
  color: var(--ps-on-brand-soft, #14532D);
  font-family: inherit;
  font-size: 12.5px;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
  transition: background-color 0.14s ease, border-color 0.14s ease, color 0.14s ease;
}
.ps-gps-btn:hover {
  background: var(--ps-brand, #1B6B3A);
  border-color: var(--ps-brand, #1B6B3A);
  color: var(--ps-on-brand, #FFFFFF);
}
.ps-gps-status {
  margin-top: 5px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ps-muted, #435247);
}
.ps-gps-status[hidden] {
  display: none !important;
}
.ps-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--ps-text, #0F172A);
  line-height: 1.35;
}
.ps-counter {
  font-size: 12px;
  font-weight: 600;
  color: var(--ps-muted, #475569);
  font-variant-numeric: tabular-nums;
  flex-shrink: 0;
}
.ps-counter.is-full {
  color: #B45309;
}
.ps-input-box {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: var(--ps-touch-min, 48px);
  padding: 4px 12px;
  background: var(--ps-surface, #FFFFFF);
  border: var(--ps-bw, 1.5px) solid var(--ps-border, #70826E);
  border-radius: 10px;
  transition: border-color 0.14s ease, box-shadow 0.14s ease;
}
.ps-input-box:focus-within {
  border-color: var(--ps-brand, #1B6B3A);
  box-shadow: 0 0 0 3px rgba(27, 107, 58, 0.22);
}
.ps-input {
  flex: 1;
  min-width: 0;
  border: none;
  background: transparent;
  color: var(--ps-text, #0F172A);
  font-family: inherit;
  font-size: var(--ps-body-size, 16px);
  font-weight: 500;
  line-height: 1.35;
  padding: 6px 0;
  outline: none;
}
.ps-input::placeholder {
  color: var(--ps-muted, #475569);
  opacity: 0.85;
}
.ps-clear-btn {
  width: 28px;
  height: 28px;
  border: none;
  border-radius: 999px;
  background: var(--ps-surface, #FFFFFF);
  color: var(--ps-muted, #475569);
  font-size: 13px;
  line-height: 28px;
  text-align: center;
  padding: 0;
  cursor: pointer;
  flex-shrink: 0;
}
.ps-clear-btn:hover {
  color: var(--ps-text, #0F172A);
}
.ps-fav-pills {
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
  padding-bottom: 2px;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
  scrollbar-width: thin;
}
.ps-fav-pills[hidden] {
  display: none !important;
}
.ps-fav-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 42px;
  padding: 6px 13px;
  border-radius: 10px;
  border: var(--ps-bw, 1.5px) solid var(--ps-border-subtle, #CBD5C9);
  background: var(--ps-canvas, #F5F6F1);
  color: var(--ps-text, #162019);
  font-family: inherit;
  font-size: 14px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  flex-shrink: 0;
  transition: background-color 0.14s ease, border-color 0.14s ease, color 0.14s ease;
}
.ps-fav-pill:hover {
  background: var(--ps-brand-soft, #E8F5EC);
  border-color: var(--ps-brand, #1B6B3A);
  color: var(--ps-on-brand-soft, #14532D);
}
.ps-fav-pill.is-add {
  background: var(--ps-harvest-bg, #FEF7DC);
  border-color: var(--ps-harvest, #EAB308);
  color: var(--ps-harvest-text, #78350F);
}
.ps-dropdown {
  margin-top: 6px;
  background: var(--ps-surface, #FFFFFF);
  border: 2px solid var(--ps-brand, #1B6B3A);
  border-radius: 12px;
  box-shadow: 0 4px 14px rgba(22, 32, 25, 0.10);
  overflow: hidden;
  z-index: 40;
}
.ps-dd-list {
  list-style: none;
  margin: 0;
  padding: 4px;
  max-height: 240px;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
}
.ps-dd-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 9px 10px;
  border-radius: 8px;
  cursor: pointer;
  min-height: 44px;
  transition: background-color 0.1s ease;
}
.ps-dd-item:hover,
.ps-dd-item.is-active {
  background: var(--ps-brand-soft, #D8F3E8);
}
.ps-dd-icon {
  font-size: 15px;
  line-height: 1.4;
  flex-shrink: 0;
}
.ps-dd-body {
  flex: 1;
  min-width: 0;
}
.ps-dd-title {
  font-size: 14.5px;
  font-weight: 600;
  color: var(--ps-text, #0F172A);
  line-height: 1.35;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.ps-dd-sub {
  font-size: 12.5px;
  color: var(--ps-muted, #475569);
  line-height: 1.35;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.ps-dd-empty {
  padding: 10px 12px;
  font-size: 13px;
  color: var(--ps-muted, #475569);
  text-align: center;
}
.ps-online-wrap {
  margin-top: 12px;
}
.ps-online-wrap[hidden] {
  display: none !important;
}
.ps-check-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  cursor: pointer;
}
.ps-online-check {
  width: 18px;
  height: 18px;
  margin-top: 2px;
  accent-color: var(--ps-brand, #00654A);
  flex-shrink: 0;
  cursor: pointer;
}
.ps-check-text {
  font-size: var(--ps-body-size, 15.5px);
  font-weight: 600;
  color: var(--ps-text, #0F172A);
  line-height: 1.4;
}
.ps-submit-btn {
  margin-top: 14px;
  width: 100%;
  min-height: var(--ps-cta-height, 52px);
  padding: 12px 18px;
  border-radius: 10px;
  font-family: inherit;
  font-size: var(--ps-body-size, 16px);
  font-weight: 700;
  cursor: pointer;
  transition: background-color 0.14s ease, border-color 0.14s ease;
}
.ps-submit-btn.is-primary {
  background: var(--ps-accent, #C2410C);
  color: var(--ps-on-accent, #FFFFFF);
  border: 2px solid var(--ps-accent, #C2410C);
}
.ps-submit-btn.is-primary:hover {
  background: var(--ps-accent-hover, #9A3412);
  border-color: var(--ps-accent-hover, #9A3412);
}
.ps-submit-btn.is-secondary {
  min-height: var(--ps-touch-min, 48px);
  background: var(--ps-brand, #1B6B3A);
  color: var(--ps-on-brand, #FFFFFF);
  border: 2px solid var(--ps-brand, #1B6B3A);
}
.ps-submit-btn.is-secondary:hover {
  background: var(--ps-brand-hover, #14532D);
  color: var(--ps-on-brand, #FFFFFF);
  border-color: var(--ps-brand-hover, #14532D);
}
"""

_JS = """
export default function(component) {
  const { data, parentElement, setStateValue, setTriggerValue } = component;
  const root = parentElement.querySelector(".ps-root");
  const card = parentElement.querySelector(".ps-card");
  const fieldsContainer = parentElement.querySelector(".ps-fields");
  const swapBtn = parentElement.querySelector(".ps-swap-btn");
  const favPillsEl = parentElement.querySelector(".ps-fav-pills");
  const onlineWrap = parentElement.querySelector(".ps-online-wrap");
  const onlineCheck = parentElement.querySelector(".ps-online-check");
  const submitBtn = parentElement.querySelector(".ps-submit-btn");

  const theme = data?.theme || {};
  Object.entries(theme).forEach(([k, v]) => root.style.setProperty(k, v));

  function stripAccents(str) {
    return String(str || "")
      .normalize("NFD")
      .replace(/[\\u0300-\\u036f]/g, "")
      .replace(/đ/g, "d")
      .replace(/Đ/g, "D")
      .toLowerCase();
  }

  function normalizeWords(str) {
    return (stripAccents(str).match(/[a-z0-9]+/g) || []).join(" ");
  }

  function isCoordText(val) {
    return /^\\s*\\d{1,2}\\.\\d+\\s*,\\s*\\d{3}\\.\\d+\\s*$/.test(String(val || ""));
  }

  if (Array.isArray(data?.local_places) && data.local_places.length > 0) {
    window.__SG_LOCAL_PLACES__ = data.local_places.map((row) => ({
      label: String(row[0] || ""),
      norm: normalizeWords(String(row[0] || "")),
      lat: Number(row[1]),
      lon: Number(row[2]),
      priority: Number(row[3] ?? 2),
    }));
  }

  const cacheStore = (window.__SG_PS_CACHE__ = window.__SG_PS_CACHE__ || {});
  const compId = String(data?.comp_id || "default");
  const maxChars = Number(data?.max_chars || 180);
  const mode = data?.mode === "single" ? "single" : "route";
  const geocoderUrl = String(data?.geocoder_url || "https://photon.komoot.io/api/");
  const favorites = Array.isArray(data?.favorites) ? data.favorites : [];
  const serverSyncSeq = Number(data?.sync_seq || 0);

  let state = cacheStore[compId];
  if (!state || state.syncSeq !== serverSyncSeq) {
    state = {
      syncSeq: serverSyncSeq,
      values: {},
      places: {},
      online: Boolean(data?.online ?? true),
      lastFocused: "start",
    };
    const specs = Array.isArray(data?.fields) ? data.fields : [];
    specs.forEach((f) => {
      state.values[f.name] = String(f.value || "").slice(0, maxChars);
      state.places[f.name] = f.place || null;
    });
    cacheStore[compId] = state;
  } else if (typeof data?.online === "boolean" && mode === "single") {
    state.online = data.online;
  }

  card.classList.toggle("is-bordered", mode === "route");
  swapBtn.hidden = mode !== "route";
  onlineWrap.hidden = mode !== "route";
  onlineCheck.checked = Boolean(state.online);
  onlineCheck.onchange = () => {
    state.online = Boolean(onlineCheck.checked);
  };

  submitBtn.textContent = String(data?.submit_label || "Tìm trạm và lộ trình");
  submitBtn.className = "ps-submit-btn " + (data?.submit_kind === "secondary" ? "is-secondary" : "is-primary");

  const fieldSpecs = Array.isArray(data?.fields) ? data.fields : [];
  const fieldControllers = [];
  const cleanups = [];

  function matchLocal(queryText) {
    const q = normalizeWords(queryText);
    const results = [];
    const seen = new Set();

    favorites.forEach((fav) => {
      const lbl = String(fav.label || "");
      const addr = String(fav.value || "");
      const hay = normalizeWords(lbl + " " + addr);
      if (!q || hay.includes(q)) {
        const key = addr + "|" + (fav.lat || "") + "|" + (fav.lon || "");
        if (!seen.has(key)) {
          seen.add(key);
          results.push({
            icon: String(fav.icon || "⭐"),
            title: String(fav.title || addr),
            subtitle: addr,
            label: addr,
            place:
              fav.lat != null && fav.lon != null
                ? { label: addr, lat: Number(fav.lat), lon: Number(fav.lon) }
                : null,
          });
        }
      }
    });

    if (q.length >= 2 && Array.isArray(window.__SG_LOCAL_PLACES__)) {
      const boundaryMatches = [];
      const substrMatches = [];
      const paddedQ = " " + q + " ";
      for (let i = 0; i < window.__SG_LOCAL_PLACES__.length; i++) {
        const item = window.__SG_LOCAL_PLACES__[i];
        const paddedNorm = " " + item.norm + " ";
        if (paddedNorm.includes(paddedQ)) {
          boundaryMatches.push(item);
        } else if (q.length >= 3 && item.norm.includes(q)) {
          substrMatches.push(item);
        }
      }
      const pool = boundaryMatches.length > 0 ? boundaryMatches : substrMatches;
      pool.sort((a, b) => (a.priority - b.priority) || (a.label.length - b.label.length));
      for (let i = 0; i < Math.min(pool.length, 6); i++) {
        const m = pool[i];
        if (!seen.has(m.label)) {
          seen.add(m.label);
          const cleanName = m.label.replace(/^Trạm\\s+/, "");
          const parts = cleanName.split(" · ");
          const icon = m.priority === 0 ? "🚇" : (m.priority === 1 ? "🏛️" : "🚌");
          results.push({
            icon,
            title: parts[0] || cleanName,
            subtitle: parts.slice(1).join(" · ") || "Địa điểm TP.HCM",
            label: m.label,
            place: { label: m.label, lat: m.lat, lon: m.lon },
          });
        }
      }
    }
    return results;
  }

  function formatPhotonFeature(feat) {
    const coords = feat?.geometry?.coordinates;
    const props = feat?.properties || {};
    if (!Array.isArray(coords) || coords.length < 2) return null;
    const lon = Number(coords[0]);
    const lat = Number(coords[1]);
    if (!(lat >= 10.35 && lat <= 11.16 && lon >= 106.35 && lon <= 107.05)) return null;

    const street = [props.housenumber, props.street].filter(Boolean).join(" ").trim();
    const parts = [];
    [props.name, street, props.district, props.city, props.state].forEach((val) => {
      const s = String(val || "").trim();
      if (s && !parts.includes(s)) parts.push(s);
    });
    const label = parts.join(", ");
    if (!label) return null;
    const title = String(props.name || street || parts[0]);
    const subParts = parts.filter((p) => p !== title);
    return {
      icon: "📍",
      title,
      subtitle: subParts.join(", ") || "TP. Hồ Chí Minh",
      label,
      place: { label, lat, lon },
    };
  }

  function emitDraft() {
    if (mode !== "route") return;
    setStateValue("draft", {
      start: state.values.start || "",
      end: state.values.end || "",
      start_place: state.places.start || null,
      end_place: state.places.end || null,
    });
  }

  function emitSubmit() {
    if (mode === "single") {
      const addrSpec = fieldSpecs.find((f) => f.name === "addr") || fieldSpecs[0];
      const addrKey = addrSpec?.name || "addr";
      setTriggerValue("submit", {
        name: String(state.values.name ?? "").trim(),
        text: String(state.values[addrKey] || "").trim(),
        place: state.places[addrKey] || null,
        seq: Date.now(),
      });
      return;
    }
    setTriggerValue("submit", {
      start: String(state.values.start || "").trim(),
      end: String(state.values.end || "").trim(),
      start_place: state.places.start || null,
      end_place: state.places.end || null,
      online: Boolean(state.online),
      seq: Date.now(),
    });
  }

  function emitClearField(fieldName) {
    if (mode !== "route") return;
    setTriggerValue("clear_field", {
      field: fieldName,
      start: String(state.values.start || ""),
      end: String(state.values.end || ""),
      start_place: state.places.start || null,
      end_place: state.places.end || null,
      seq: Date.now(),
    });
  }

  fieldsContainer.replaceChildren();
  fieldSpecs.forEach((spec) => {
    const wrap = document.createElement("div");
    wrap.className = "ps-field";

    const labelRow = document.createElement("div");
    labelRow.className = "ps-label-row";
    const labelEl = document.createElement("label");
    labelEl.className = "ps-label";
    labelEl.textContent = spec.label || "";
    const actionsEl = document.createElement("div");
    actionsEl.className = "ps-label-actions";
    const counterEl = document.createElement("span");
    counterEl.className = "ps-counter";
    if (spec.has_gps) {
      const gpsBtn = document.createElement("button");
      gpsBtn.type = "button";
      gpsBtn.className = "ps-gps-btn";
      gpsBtn.textContent = "📍 Vị trí hiện tại";
      gpsBtn.title = "Lấy vị trí GPS hiện tại của bạn điền vào ô này";
      actionsEl.appendChild(gpsBtn);
      spec._gpsBtn = gpsBtn;
    }
    actionsEl.appendChild(counterEl);
    labelRow.append(labelEl, actionsEl);

    const fieldMax = Number(spec.max_chars || maxChars);
    const noSuggest = Boolean(spec.no_suggest);

    const inputBox = document.createElement("div");
    inputBox.className = "ps-input-box";

    const input = document.createElement("input");
    input.type = "text";
    input.className = "ps-input";
    input.maxLength = fieldMax;
    input.autocomplete = "off";
    input.spellcheck = false;
    input.placeholder = spec.placeholder || "";
    input.value = String(state.values[spec.name] || "").slice(0, fieldMax);

    const clearBtn = document.createElement("button");
    clearBtn.type = "button";
    clearBtn.className = "ps-clear-btn";
    clearBtn.title = "Xóa";
    clearBtn.textContent = "✕";

    inputBox.append(input, clearBtn);

    const dropdown = document.createElement("div");
    dropdown.className = "ps-dropdown";
    dropdown.hidden = true;
    const listEl = document.createElement("ul");
    listEl.className = "ps-dd-list";
    listEl.setAttribute("role", "listbox");
    dropdown.appendChild(listEl);

    const gpsStatusEl = document.createElement("div");
    gpsStatusEl.className = "ps-gps-status";
    gpsStatusEl.hidden = true;

    wrap.append(labelRow, inputBox, gpsStatusEl, dropdown);
    fieldsContainer.appendChild(wrap);

    let items = [];
    let activeIdx = -1;
    let debounceTimer = null;
    let abortCtrl = null;
    let pointerPicking = false;

    function syncCounter() {
      const len = input.value.length;
      counterEl.textContent = `${len}/${fieldMax}`;
      counterEl.classList.toggle("is-full", len >= fieldMax);
      clearBtn.hidden = len === 0;
    }

    function setFieldValue(textVal, placeVal) {
      const clean = String(textVal || "").slice(0, fieldMax);
      input.value = clean;
      state.values[spec.name] = clean;
      state.places[spec.name] = placeVal || null;
      syncCounter();
    }

    function closeDropdown() {
      dropdown.hidden = true;
      activeIdx = -1;
    }

    function renderDropdown(newItems, emptyMsg = "") {
      items = newItems;
      if (activeIdx >= items.length) activeIdx = items.length - 1;
      listEl.replaceChildren();

      if (items.length === 0) {
        if (!emptyMsg) {
          closeDropdown();
          return;
        }
        const emptyDiv = document.createElement("li");
        emptyDiv.className = "ps-dd-empty";
        emptyDiv.textContent = emptyMsg;
        listEl.appendChild(emptyDiv);
      } else {
        items.forEach((item, idx) => {
          const li = document.createElement("li");
          li.className = "ps-dd-item" + (idx === activeIdx ? " is-active" : "");
          li.setAttribute("role", "option");

          const iconSpan = document.createElement("span");
          iconSpan.className = "ps-dd-icon";
          iconSpan.textContent = item.icon || "📍";

          const body = document.createElement("div");
          body.className = "ps-dd-body";
          const titleDiv = document.createElement("div");
          titleDiv.className = "ps-dd-title";
          titleDiv.textContent = item.title;
          const subDiv = document.createElement("div");
          subDiv.className = "ps-dd-sub";
          subDiv.textContent = item.subtitle;
          body.append(titleDiv, subDiv);

          li.append(iconSpan, body);
          li.onpointerdown = () => {
            pointerPicking = true;
          };
          li.onclick = () => {
            pointerPicking = false;
            pickSuggestion(item);
          };
          listEl.appendChild(li);
        });
      }
      dropdown.hidden = false;
    }

    function pickSuggestion(item) {
      setFieldValue(item.label, item.place || null);
      closeDropdown();
      if (mode === "route" && spec.name === "start") {
        emitDraft();
      }
    }

    async function runSuggest() {
      if (noSuggest) {
        closeDropdown();
        return;
      }
      const raw = input.value.trim();
      if (!raw) {
        const favOnly = matchLocal("");
        if (favOnly.length > 0) {
          renderDropdown(favOnly.slice(0, 6));
        } else {
          closeDropdown();
        }
        return;
      }
      if (isCoordText(raw) || raw.length < 2) {
        closeDropdown();
        return;
      }

      const localItems = matchLocal(raw);
      if (!state.online) {
        renderDropdown(localItems.slice(0, 8), "Không có gợi ý trạm phù hợp.");
        return;
      }

      if (localItems.length > 0) {
        renderDropdown(localItems.slice(0, 8));
      } else {
        renderDropdown([], "Đang tìm…");
      }

      if (abortCtrl) abortCtrl.abort();
      abortCtrl = new AbortController();
      const params = new URLSearchParams({
        q: raw,
        lang: "default",
        bbox: "106.35,10.35,107.05,11.16",
        lat: "10.78",
        lon: "106.69",
        limit: "6",
      });
      try {
        const resp = await fetch(`${geocoderUrl}?${params.toString()}`, {
          signal: abortCtrl.signal,
          headers: { Accept: "application/json" },
        });
        if (!resp.ok) throw new Error("HTTP " + resp.status);
        const json = await resp.json();
        const remote = [];
        const seen = new Set(localItems.map((x) => x.label));
        (json?.features || []).forEach((feat) => {
          const item = formatPhotonFeature(feat);
          if (item && !seen.has(item.label)) {
            seen.add(item.label);
            remote.push(item);
          }
        });
        const merged = [...localItems.filter((x) => x.icon === "⭐"), ...remote, ...localItems.filter((x) => x.icon !== "⭐")];
        renderDropdown(merged.slice(0, 8), "Không tìm thấy địa điểm phù hợp tại TP.HCM.");
      } catch (err) {
        if (err && err.name === "AbortError") return;
        renderDropdown(localItems.slice(0, 8), localItems.length ? "" : "Không kết nối được dịch vụ địa chỉ.");
      }
    }

    input.onfocus = () => {
      state.lastFocused = spec.name;
      fieldControllers.forEach((ctrl) => {
        if (ctrl !== controller) ctrl.close();
      });
      if (noSuggest) return;
      if (!input.value.trim()) {
        const favOnly = matchLocal("");
        if (favOnly.length > 0) {
          renderDropdown(favOnly.slice(0, 6));
        }
      } else if (input.value.trim().length >= 2 && !state.places[spec.name]) {
        runSuggest();
      }
    };

    input.oninput = () => {
      const prevTrimmed = String(state.values[spec.name] || "").trim();
      state.lastFocused = spec.name;
      state.values[spec.name] = input.value;
      state.places[spec.name] = null;
      syncCounter();
      if (mode === "route" && Boolean(data?.has_query) && prevTrimmed !== "" && input.value.trim() === "") {
        if (debounceTimer) clearTimeout(debounceTimer);
        closeDropdown();
        emitClearField(spec.name);
        return;
      }
      if (debounceTimer) clearTimeout(debounceTimer);
      debounceTimer = setTimeout(runSuggest, 260);
    };

    input.onblur = () => {
      setTimeout(() => {
        if (!pointerPicking) closeDropdown();
      }, 160);
    };

    input.onkeydown = (e) => {
      if (e.key === "ArrowDown" && !dropdown.hidden && items.length > 0) {
        e.preventDefault();
        activeIdx = Math.min(items.length - 1, activeIdx + 1);
        renderDropdown(items);
      } else if (e.key === "ArrowUp" && !dropdown.hidden && items.length > 0) {
        e.preventDefault();
        activeIdx = Math.max(0, activeIdx - 1);
        renderDropdown(items);
      } else if (e.key === "Enter") {
        e.preventDefault();
        if (!dropdown.hidden && items.length > 0 && activeIdx >= 0 && items[activeIdx]) {
          pickSuggestion(items[activeIdx]);
        } else {
          closeDropdown();
          emitSubmit();
        }
      } else if (e.key === "Escape") {
        closeDropdown();
      }
    };

    clearBtn.onclick = () => {
      const hadText = String(state.values[spec.name] || "").trim() !== "";
      setFieldValue("", null);
      if (mode === "route" && Boolean(data?.has_query) && hadText) {
        closeDropdown();
        emitClearField(spec.name);
        return;
      }
      input.focus();
      runSuggest();
    };

    const controller = { name: spec.name, close: closeDropdown, setValue: setFieldValue };
    fieldControllers.push(controller);
    syncCounter();

    if (spec._gpsBtn) {
      spec._gpsBtn.onclick = () => {
        if (!navigator.geolocation) {
          gpsStatusEl.textContent = "⚠️ Trình duyệt này không hỗ trợ định vị GPS.";
          gpsStatusEl.hidden = false;
          return;
        }
        gpsStatusEl.textContent = "⏳ Đang lấy vị trí hiện tại của bạn...";
        gpsStatusEl.hidden = false;
        navigator.geolocation.getCurrentPosition(
          async (pos) => {
            const lat = Number(pos.coords.latitude);
            const lon = Number(pos.coords.longitude);
            if (!(lat >= 10.0 && lat <= 11.6 && lon >= 106.0 && lon <= 107.7)) {
              gpsStatusEl.textContent = "⚠️ Vị trí GPS hiện tại nằm ngoài khu vực TP.HCM.";
              gpsStatusEl.hidden = false;
              return;
            }
            let friendly = `Vị trí hiện tại (${lat.toFixed(4)}, ${lon.toFixed(4)})`;
            if (Array.isArray(window.__SG_LOCAL_PLACES__) && window.__SG_LOCAL_PLACES__.length > 0) {
              let best = null;
              let bestDist = Infinity;
              for (const p of window.__SG_LOCAL_PLACES__) {
                const d = Math.hypot((lat - p.lat) * 111200, (lon - p.lon) * 109300) + (p.priority || 0) * 25;
                if (d < bestDist) {
                  bestDist = d;
                  best = p;
                }
              }
              if (best && bestDist <= 1500) {
                const shortName = best.label.split(" · ")[0].trim();
                friendly = `Vị trí hiện tại (gần ${shortName})`;
              }
            }
            if (state.online) {
              try {
                const revUrl = geocoderUrl.replace(/\/api\/?$/, "/reverse");
                const r = await fetch(`${revUrl}?lat=${lat}&lon=${lon}&lang=default`);
                if (r.ok) {
                  const rj = await r.json();
                  const feat = (rj?.features || [])[0];
                  const item = feat ? formatPhotonFeature(feat) : null;
                  if (item && item.label) {
                    friendly = `Vị trí hiện tại · ${item.title}`;
                  }
                }
              } catch (e) {}
            }
            setFieldValue(friendly, { label: friendly, lat, lon });
            closeDropdown();
            gpsStatusEl.textContent = "✅ Đã điền vị trí hiện tại của bạn.";
            gpsStatusEl.hidden = false;
            emitDraft();
          },
          (err) => {
            let msg = "⚠️ Không lấy được vị trí GPS.";
            if (!window.isSecureContext) {
              msg = "⚠️ Cần mở qua localhost hoặc HTTPS để dùng GPS.";
            } else if (err && err.code === 1) {
              msg = "⚠️ Bạn chưa cho phép trình duyệt truy cập vị trí.";
            } else if (err && err.code === 3) {
              msg = "⚠️ Hết thời gian chờ tín hiệu GPS.";
            }
            gpsStatusEl.textContent = msg;
            gpsStatusEl.hidden = false;
          },
          { enableHighAccuracy: true, maximumAge: 30000, timeout: 10000 }
        );
      };
    }

    cleanups.push(() => {
      if (debounceTimer) clearTimeout(debounceTimer);
      if (abortCtrl) abortCtrl.abort();
    });
  });

  swapBtn.onclick = () => {
    const startCtrl = fieldControllers.find((c) => c.name === "start");
    const endCtrl = fieldControllers.find((c) => c.name === "end");
    if (!startCtrl || !endCtrl) return;
    const sVal = state.values.start || "";
    const eVal = state.values.end || "";
    const sPlace = state.places.start || null;
    const ePlace = state.places.end || null;
    startCtrl.setValue(eVal, ePlace);
    endCtrl.setValue(sVal, sPlace);
    fieldControllers.forEach((c) => c.close());
    setTriggerValue("swap", {
      start: eVal,
      end: sVal,
      start_place: ePlace,
      end_place: sPlace,
      seq: Date.now(),
    });
  };

  favPillsEl.replaceChildren();
  if (mode === "route") {
    favPillsEl.hidden = false;
    favorites.forEach((fav) => {
      const pill = document.createElement("button");
      pill.type = "button";
      pill.className = "ps-fav-pill";
      pill.title = String(fav.value || fav.title || "");
      pill.textContent = `${fav.icon || "📍"} ${fav.title || fav.label}`;
      pill.onclick = () => {
        let targetName = state.lastFocused === "end" ? "end" : "start";
        if (state.lastFocused !== "end" && (state.values.start || "").trim() && !(state.values.end || "").trim()) {
          targetName = "end";
        }
        const ctrl = fieldControllers.find((c) => c.name === targetName);
        if (!ctrl) return;
        const addr = String(fav.value || "");
        const pObj =
          fav.lat != null && fav.lon != null
            ? { label: addr, lat: Number(fav.lat), lon: Number(fav.lon) }
            : null;
        ctrl.setValue(addr, pObj);
        fieldControllers.forEach((c) => c.close());
        emitDraft();
      };
      favPillsEl.appendChild(pill);
    });

    const addPill = document.createElement("button");
    addPill.type = "button";
    addPill.className = "ps-fav-pill is-add";
    addPill.textContent = "📍 Thêm địa điểm quen thuộc";
    addPill.onclick = () => {
      setTriggerValue("toggle_fav", {
        start: String(state.values.start || "").trim(),
        seq: Date.now(),
      });
    };
    favPillsEl.appendChild(addPill);
  } else {
    favPillsEl.hidden = true;
  }

  submitBtn.onclick = () => {
    fieldControllers.forEach((c) => c.close());
    emitSubmit();
  };

  function onDocPointerDown(e) {
    const path = typeof e.composedPath === "function" ? e.composedPath() : [];
    if (!path.includes(root)) {
      fieldControllers.forEach((c) => c.close());
    }
  }
  document.addEventListener("pointerdown", onDocPointerDown, true);
  cleanups.push(() => document.removeEventListener("pointerdown", onDocPointerDown, true));

  return () => {
    cleanups.forEach((fn) => fn());
  };
}
"""


def _noop() -> None:
    return None


_REGISTERED_COMPONENT: Any = (
    st.components.v2.component(
        "saigon_place_search",
        html=_HTML,
        css=_CSS,
        js=_JS,
    )
    if (hasattr(st, "components") and hasattr(st.components, "v2"))
    else None
)


def _theme_vars() -> dict[str, str]:
    tk = get_tokens()
    c = tk["colors"]
    return {
        "--ps-font": tk["font"],
        "--ps-canvas": c["bgCanvas"],
        "--ps-surface": c["bgSurface"],
        "--ps-subtle": c["bgSurfaceSubtle"],
        "--ps-text": c["textPrimary"],
        "--ps-muted": c["textMuted"],
        "--ps-border": c["borderDefault"],
        "--ps-border-subtle": c["borderSubtle"],
        "--ps-brand": c["brandPrimary"],
        "--ps-brand-hover": c["brandPrimaryHover"],
        "--ps-on-brand": c["brandOnPrimary"],
        "--ps-brand-soft": c["brandPrimarySoft"],
        "--ps-on-brand-soft": c["brandOnPrimarySoft"],
        "--ps-accent": c["accentActionOrange"],
        "--ps-accent-hover": c["accentActionOrangeHover"],
        "--ps-on-accent": c["accentOnActionOrange"],
        "--ps-harvest": c["harvestGold"],
        "--ps-harvest-bg": c["harvestBg"],
        "--ps-harvest-text": c["harvestText"],
        "--ps-touch-min": tk["ergo"]["touchTargetMin"],
        "--ps-cta-height": tk["ergo"]["ctaHeight"],
        "--ps-bw": tk["ergo"]["borderWidth"],
        "--ps-radius": tk["ergo"]["radiusCard"],
        "--ps-body-size": tk["scale"]["body"]["size"],
        "--ps-caption-size": tk["scale"]["caption"]["size"],
    }


def _session_local_places_once() -> list[list[Any]] | None:
    if st.session_state.get("_sg_local_places_sent"):
        return None
    st.session_state["_sg_local_places_sent"] = True
    return [[label, round(float(pt[0]), 5), round(float(pt[1]), 5), priority] for _, label, pt, priority in _places()]


def _format_favorites_for_js(fav_places: list[dict[str, Any]], icons: dict[str, str]) -> list[dict[str, Any]]:
    return [
        {
            "icon": icons.get(fp.get("category", "other"), "📍"),
            "title": fp["label"],
            "label": f"{icons.get(fp.get('category', 'other'), '📍')} {fp['label']}",
            "value": fp["address_text"],
            "lat": fp.get("lat"),
            "lon": fp.get("lon"),
        }
        for fp in fav_places
    ]


def address_search_box(
    start_value: str,
    end_value: str,
    online: bool,
    sync_seq: int,
    favorites: list[dict[str, Any]],
    category_icons: dict[str, str],
    start_place: dict[str, Any] | None = None,
    end_place: dict[str, Any] | None = None,
    has_query: bool = False,
    key: str = "addr_search_box",
) -> tuple[
    dict[str, Any] | None,
    dict[str, Any] | None,
    dict[str, Any] | None,
    dict[str, Any] | None,
    dict[str, Any] | None,
]:
    """
    Khung tìm Điểm đi / Điểm đến kèm nút đảo chiều ở cạnh bên, dải địa điểm quen và gợi ý thật.
    Trả về (submit_payload, draft_payload, swap_payload, toggle_fav_payload, clear_field_payload).
    """
    if _REGISTERED_COMPONENT is None:
        return None, None, None, None, None

    payload = {
        "comp_id": key,
        "mode": "route",
        "max_chars": 180,
        "sync_seq": sync_seq,
        "online": online,
        "has_query": bool(has_query),
        "geocoder_url": GEOCODER,
        "submit_label": "Tìm trạm và lộ trình",
        "submit_kind": "primary",
        "favorites": _format_favorites_for_js(favorites, category_icons),
        "local_places": _session_local_places_once(),
        "theme": _theme_vars(),
        "fields": [
            {
                "name": "start",
                "label": "Điểm đi",
                "placeholder": "Nhập địa điểm hoặc địa chỉ",
                "value": start_value,
                "place": start_place,
                "has_gps": True,
            },
            {
                "name": "end",
                "label": "Điểm đến",
                "placeholder": "Nhập địa điểm hoặc địa chỉ",
                "value": end_value,
                "place": end_place,
            },
        ],
    }
    res = _REGISTERED_COMPONENT(
        key=key,
        data=payload,
        default={"draft": None},
        width="stretch",
        on_draft_change=_noop,
        on_submit_change=_noop,
        on_swap_change=_noop,
        on_toggle_fav_change=_noop,
        on_clear_field_change=_noop,
    )
    submit_val = getattr(res, "submit", None)
    draft_val = getattr(res, "draft", None)
    swap_val = getattr(res, "swap", None)
    toggle_fav_val = getattr(res, "toggle_fav", None)
    clear_field_val = getattr(res, "clear_field", None)
    return (
        submit_val if isinstance(submit_val, dict) else None,
        draft_val if isinstance(draft_val, dict) else None,
        swap_val if isinstance(swap_val, dict) else None,
        toggle_fav_val if isinstance(toggle_fav_val, dict) else None,
        clear_field_val if isinstance(clear_field_val, dict) else None,
    )


def place_picker_box(
    label: str,
    value: str,
    online: bool,
    sync_seq: int,
    favorites: list[dict[str, Any]],
    category_icons: dict[str, str],
    name_value: str = "",
    name_label: str = "Tên gọi",
    name_placeholder: str = "Nhập tên địa điểm (vd: Quán cà phê, Bệnh viện...)",
    placeholder: str = "Ví dụ: 280 An Dương Vương, Quận 5",
    submit_label: str = "💾 Lưu địa điểm",
    key: str = "new_fp_addr_box",
) -> dict[str, Any] | None:
    """Ô nhập tên + địa chỉ có đếm ký tự, gợi ý vị trí thật và nút lưu liền kề."""
    if _REGISTERED_COMPONENT is None:
        return None

    payload = {
        "comp_id": key,
        "mode": "single",
        "max_chars": 180,
        "sync_seq": sync_seq,
        "online": online,
        "geocoder_url": GEOCODER,
        "submit_label": submit_label,
        "submit_kind": "secondary",
        "favorites": _format_favorites_for_js(favorites, category_icons),
        "local_places": _session_local_places_once(),
        "theme": _theme_vars(),
        "fields": [
            {
                "name": "name",
                "label": name_label,
                "placeholder": name_placeholder,
                "value": name_value,
                "max_chars": 64,
                "no_suggest": True,
                "place": None,
            },
            {
                "name": "addr",
                "label": label,
                "placeholder": placeholder,
                "value": value,
                "max_chars": 180,
                "place": None,
                "has_gps": True,
            },
        ],
    }
    res = _REGISTERED_COMPONENT(
        key=key,
        data=payload,
        default={"draft": None},
        width="stretch",
        on_draft_change=_noop,
        on_submit_change=_noop,
    )
    submit_val = getattr(res, "submit", None)
    return submit_val if isinstance(submit_val, dict) else None
