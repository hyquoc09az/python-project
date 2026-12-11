"""Component dropdown chọn điểm có thanh tìm kiếm trực tiếp bên trong danh sách."""

from __future__ import annotations

import hashlib
import inspect
from collections.abc import Callable
from typing import Any

import streamlit as st

_HTML = """
<div class="ss-wrapper">
  <label class="ss-label"></label>
  <button type="button" class="ss-trigger" aria-haspopup="listbox" aria-expanded="false">
    <span class="ss-trigger-text"></span>
    <span class="ss-chevron" aria-hidden="true">▾</span>
  </button>
  <div class="ss-panel" hidden>
    <div class="ss-search-row">
      <span class="ss-search-icon" aria-hidden="true">🔍</span>
      <input type="text" class="ss-search-input" autocomplete="off" spellcheck="false" />
      <button type="button" class="ss-clear-btn" title="Xóa từ khóa" hidden>✕</button>
    </div>
    <div class="ss-count"></div>
    <ul class="ss-list" role="listbox"></ul>
  </div>
</div>
"""

_CSS = """
.ss-wrapper {
  position: relative;
  width: 100%;
  font-family: var(--st-font, "Source Sans Pro", sans-serif);
  color: var(--st-text-color, #1B2621);
  box-sizing: border-box;
}
.ss-wrapper * {
  box-sizing: border-box;
}
.ss-label {
  display: block;
  font-size: 14px;
  font-weight: 400;
  line-height: 1.5;
  margin-bottom: 4px;
  color: var(--st-text-color, #1B2621);
}
.ss-trigger {
  width: 100%;
  min-height: 42px;
  padding: 8px 12px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  background: var(--st-secondary-background-color, #F4F8F5);
  color: var(--st-text-color, #1B2621);
  border: 1px solid rgba(49, 51, 63, 0.2);
  border-radius: 8px;
  font-family: inherit;
  font-size: 15px;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
.ss-trigger:hover {
  border-color: var(--st-primary-color, #2E7D32);
}
.ss-trigger.is-open,
.ss-trigger:focus-visible {
  outline: none;
  border-color: var(--st-primary-color, #2E7D32);
  box-shadow: 0 0 0 1px var(--st-primary-color, #2E7D32);
}
.ss-trigger-text {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.ss-chevron {
  flex-shrink: 0;
  font-size: 12px;
  opacity: 0.75;
  transition: transform 0.15s ease;
}
.ss-trigger.is-open .ss-chevron {
  transform: rotate(180deg);
}
.ss-panel {
  margin-top: 6px;
  background: var(--st-background-color, #FFFFFF);
  border: 1px solid rgba(46, 125, 50, 0.45);
  border-radius: 10px;
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.12);
  overflow: hidden;
}
.ss-search-row {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 10px;
  background: var(--st-secondary-background-color, #F4F8F5);
  border-bottom: 1px solid rgba(49, 51, 63, 0.12);
}
.ss-search-icon {
  font-size: 14px;
  opacity: 0.7;
  flex-shrink: 0;
}
.ss-search-input {
  flex: 1;
  min-width: 0;
  border: none;
  background: transparent;
  color: var(--st-text-color, #1B2621);
  font-family: inherit;
  font-size: 16px;
  outline: none;
  padding: 4px 2px;
}
.ss-search-input::placeholder {
  color: rgba(27, 38, 33, 0.52);
  font-size: 14px;
}
.ss-clear-btn {
  border: none;
  background: rgba(49, 51, 63, 0.1);
  color: var(--st-text-color, #1B2621);
  border-radius: 999px;
  width: 24px;
  height: 24px;
  font-size: 12px;
  line-height: 24px;
  text-align: center;
  cursor: pointer;
  padding: 0;
  flex-shrink: 0;
}
.ss-clear-btn:hover {
  background: rgba(49, 51, 63, 0.2);
}
.ss-count {
  padding: 4px 12px;
  font-size: 12px;
  color: rgba(27, 38, 33, 0.65);
  background: var(--st-background-color, #FFFFFF);
  border-bottom: 1px solid rgba(49, 51, 63, 0.06);
}
.ss-list {
  list-style: none;
  margin: 0;
  padding: 4px;
  max-height: 250px;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
}
.ss-option {
  padding: 9px 10px;
  border-radius: 6px;
  font-size: 14px;
  line-height: 1.35;
  cursor: pointer;
  min-height: 40px;
  display: flex;
  align-items: center;
  transition: background-color 0.1s ease;
}
.ss-option:hover,
.ss-option.is-active {
  background: rgba(46, 125, 50, 0.1);
}
.ss-option.is-selected {
  background: rgba(46, 125, 50, 0.16);
  font-weight: 600;
  color: #1B5E20;
}
.ss-empty {
  padding: 14px 12px;
  text-align: center;
  font-size: 13px;
  color: rgba(27, 38, 33, 0.6);
}
"""

_JS = """
export default function(component) {
  const { data, parentElement, setStateValue } = component;
  const wrapper = parentElement.querySelector(".ss-wrapper");
  const labelEl = parentElement.querySelector(".ss-label");
  const trigger = parentElement.querySelector(".ss-trigger");
  const triggerText = parentElement.querySelector(".ss-trigger-text");
  const panel = parentElement.querySelector(".ss-panel");
  const searchInput = parentElement.querySelector(".ss-search-input");
  const clearBtn = parentElement.querySelector(".ss-clear-btn");
  const countEl = parentElement.querySelector(".ss-count");
  const listEl = parentElement.querySelector(".ss-list");

  const options = Array.isArray(data?.options) ? data.options : [];
  let selectedValue = data?.selected ?? (options[0]?.value ?? null);
  let activeIdx = -1;
  let filtered = options.slice();

  function stripAccents(str) {
    return String(str || "")
      .normalize("NFD")
      .replace(/[\\u0300-\\u036f]/g, "")
      .replace(/đ/g, "d")
      .replace(/Đ/g, "D")
      .toLowerCase();
  }

  function hasDiacritics(str) {
    const raw = String(str || "");
    return raw !== raw.normalize("NFD").replace(/[\\u0300-\\u036f]/g, "") || /[đĐ]/.test(raw);
  }

  function updateTriggerLabel() {
    const found = options.find((opt) => opt.value === selectedValue);
    triggerText.textContent = found ? found.label : (options[0]?.label || "");
  }

  function filterOptions(query) {
    const qRaw = String(query || "").trim().toLowerCase();
    if (!qRaw) {
      return options.slice();
    }
    const useExactAccents = hasDiacritics(qRaw);
    const qNorm = stripAccents(qRaw);
    return options.filter((opt) => {
      const text = String(opt.label || "");
      if (useExactAccents) {
        return text.toLowerCase().includes(qRaw);
      }
      return stripAccents(text).includes(qNorm);
    });
  }

  function renderList() {
    const query = searchInput.value;
    filtered = filterOptions(query);
    clearBtn.hidden = !query;

    if (query.trim()) {
      countEl.textContent = `Tìm thấy ${filtered.length} / ${options.length} điểm`;
    } else {
      countEl.textContent = `Tất cả ${options.length} điểm — nhập để lọc`;
    }

    if (activeIdx >= filtered.length) {
      activeIdx = filtered.length - 1;
    }

    const nodes = [];
    if (filtered.length === 0) {
      const emptyLi = document.createElement("li");
      emptyLi.className = "ss-empty";
      emptyLi.textContent = "Không tìm thấy điểm nào trùng khớp.";
      nodes.push(emptyLi);
    } else {
      filtered.forEach((opt, idx) => {
        const li = document.createElement("li");
        li.className = "ss-option";
        if (opt.value === selectedValue) li.classList.add("is-selected");
        if (idx === activeIdx) li.classList.add("is-active");
        li.setAttribute("role", "option");
        li.setAttribute("aria-selected", opt.value === selectedValue ? "true" : "false");
        li.textContent = opt.label;
        li.onmousedown = (e) => {
          e.preventDefault();
          selectOption(opt);
        };
        nodes.push(li);
      });
    }
    listEl.replaceChildren(...nodes);
  }

  function openPanel() {
    panel.hidden = false;
    trigger.classList.add("is-open");
    trigger.setAttribute("aria-expanded", "true");
    searchInput.value = "";
    activeIdx = -1;
    renderList();
    setTimeout(() => {
      searchInput.focus();
    }, 20);
  }

  function closePanel() {
    panel.hidden = true;
    trigger.classList.remove("is-open");
    trigger.setAttribute("aria-expanded", "false");
  }

  function selectOption(opt) {
    const changed = opt.value !== selectedValue;
    selectedValue = opt.value;
    updateTriggerLabel();
    closePanel();
    if (changed) {
      setStateValue("value", opt.value);
    }
  }

  labelEl.textContent = data?.label || "";
  searchInput.placeholder = data?.placeholder || "Tìm theo tên hoặc mã trạm...";
  updateTriggerLabel();

  trigger.onclick = () => {
    if (panel.hidden) {
      openPanel();
    } else {
      closePanel();
    }
  };

  searchInput.oninput = () => {
    activeIdx = 0;
    renderList();
  };

  searchInput.onkeydown = (e) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (filtered.length > 0) {
        activeIdx = Math.min(filtered.length - 1, activeIdx + 1);
        renderList();
        const activeEl = listEl.children[activeIdx];
        if (activeEl) activeEl.scrollIntoView({ block: "nearest" });
      }
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (filtered.length > 0) {
        activeIdx = Math.max(0, activeIdx - 1);
        renderList();
        const activeEl = listEl.children[activeIdx];
        if (activeEl) activeEl.scrollIntoView({ block: "nearest" });
      }
    } else if (e.key === "Enter") {
      e.preventDefault();
      const target = filtered[activeIdx >= 0 ? activeIdx : 0];
      if (target) selectOption(target);
    } else if (e.key === "Escape") {
      e.preventDefault();
      closePanel();
      trigger.focus();
    }
  };

  clearBtn.onclick = () => {
    searchInput.value = "";
    activeIdx = -1;
    renderList();
    searchInput.focus();
  };

  function onDocClick(e) {
    if (panel.hidden) return;
    const path = typeof e.composedPath === "function" ? e.composedPath() : [];
    if (!path.includes(wrapper)) {
      closePanel();
    }
  }

  document.addEventListener("click", onDocClick, true);
  return () => {
    document.removeEventListener("click", onDocClick, true);
  };
}
"""


def _noop() -> None:
    return None


# Đăng ký một lần ở mức module nếu runtime hỗ trợ (tránh cảnh báo đăng ký trùng)
_REGISTERED_COMPONENT: Any = (
    st.components.v2.component(
        "saigon_searchable_select",
        html=_HTML,
        css=_CSS,
        js=_JS,
    )
    if (hasattr(st, "components") and hasattr(st.components, "v2"))
    else None
)


def searchable_select(
    label: str,
    options: list[str],
    index: int = 0,
    format_func: Callable[[str], str] = str,
    key: str | None = None,
    search_placeholder: str = "Nhập tên hoặc mã trạm để lọc...",
) -> str:
    """
    Dropdown chọn điểm có thanh tìm kiếm text trực tiếp bên trong danh sách.
    Tự động fallback sang st.selectbox(filter_mode='contains') trên Streamlit cũ hơn.
    """
    if not options:
        raise ValueError("options không được rỗng.")

    safe_idx = index if 0 <= index < len(options) else 0
    default_val = options[safe_idx]
    comp_key = key or f"searchable_select_{hashlib.md5(label.encode('utf-8')).hexdigest()[:8]}"

    if _REGISTERED_COMPONENT is not None:
        prev_state = st.session_state.get(comp_key)
        prev_val = (
            prev_state.get("value")
            if isinstance(prev_state, dict)
            else getattr(prev_state, "value", None)
        )
        selected_hint = prev_val if prev_val in options else default_val

        payload = {
            "label": label,
            "options": [{"value": opt, "label": format_func(opt)} for opt in options],
            "selected": selected_hint,
            "placeholder": search_placeholder,
        }
        res = _REGISTERED_COMPONENT(
            key=comp_key,
            data=payload,
            default={"value": default_val},
            width="stretch",
            on_value_change=_noop,
        )
        chosen = getattr(res, "value", None)
        return chosen if chosen in options else default_val

    kwargs: dict[str, Any] = {
        "options": options,
        "index": safe_idx,
        "format_func": format_func,
        "key": comp_key,
    }
    if "filter_mode" in inspect.signature(st.selectbox).parameters:
        kwargs["filter_mode"] = "contains"
    return st.selectbox(label, **kwargs)
