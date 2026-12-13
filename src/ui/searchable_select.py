"""Component dropdown chọn điểm có thanh tìm kiếm trực tiếp bên trong danh sách."""

from __future__ import annotations

import hashlib
import inspect
from collections.abc import Callable
from typing import Any

import streamlit as st

from src.ui.theme import get_tokens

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
  font-family: var(--ss-font, 'Be Vietnam Pro', sans-serif);
  color: var(--ss-text, #0F172A);
  box-sizing: border-box;
}
.ss-wrapper * {
  box-sizing: border-box;
}
.ss-label {
  display: block;
  font-size: var(--ss-caption-size, 14px);
  font-weight: 600;
  line-height: 1.5;
  margin-bottom: 5px;
  color: var(--ss-text, #0F172A);
}
.ss-trigger {
  width: 100%;
  min-height: var(--ss-touch-min, 48px);
  padding: 10px 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  background: var(--ss-subtle, #EBF2F0);
  color: var(--ss-text, #0F172A);
  border: var(--ss-bw, 1px) solid var(--ss-border, #64748B);
  border-radius: 10px;
  font-family: inherit;
  font-size: var(--ss-body-size, 16px);
  font-weight: 500;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
.ss-trigger:hover {
  border-color: var(--ss-brand, #00654A);
}
.ss-trigger.is-open,
.ss-trigger:focus-visible {
  outline: none;
  border-color: var(--ss-brand, #00654A);
  box-shadow: 0 0 0 2px var(--ss-brand-soft, #D8F3E8);
}
.ss-trigger-text {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.ss-chevron {
  flex-shrink: 0;
  font-size: 13px;
  opacity: 0.8;
  transition: transform 0.15s ease;
}
.ss-trigger.is-open .ss-chevron {
  transform: rotate(180deg);
}
.ss-panel {
  margin-top: 6px;
  background: var(--ss-surface, #FFFFFF);
  border: var(--ss-bw, 1px) solid var(--ss-brand, #00654A);
  border-radius: 12px;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.18);
  overflow: hidden;
}
.ss-search-row {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px;
  background: var(--ss-subtle, #EBF2F0);
  border-bottom: 1px solid var(--ss-border-subtle, #CBD5E1);
}
.ss-search-icon {
  font-size: 14px;
  opacity: 0.8;
  flex-shrink: 0;
}
.ss-search-input {
  flex: 1;
  min-width: 0;
  border: none;
  background: transparent;
  color: var(--ss-text, #0F172A);
  font-family: inherit;
  font-size: var(--ss-body-size, 16px);
  outline: none;
  padding: 4px 2px;
}
.ss-search-input::placeholder {
  color: var(--ss-muted, #475569);
  font-size: var(--ss-caption-size, 14px);
}
.ss-clear-btn {
  border: none;
  background: var(--ss-surface, #FFFFFF);
  color: var(--ss-text, #0F172A);
  border-radius: 999px;
  width: 28px;
  height: 28px;
  font-size: 13px;
  line-height: 28px;
  text-align: center;
  cursor: pointer;
  padding: 0;
  flex-shrink: 0;
}
.ss-count {
  padding: 5px 12px;
  font-size: var(--ss-caption-size, 13px);
  color: var(--ss-muted, #475569);
  background: var(--ss-surface, #FFFFFF);
  border-bottom: 1px solid var(--ss-border-subtle, #CBD5E1);
}
.ss-list {
  list-style: none;
  margin: 0;
  padding: 6px;
  max-height: 260px;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
}
.ss-option {
  padding: 10px 12px;
  border-radius: 8px;
  font-size: var(--ss-body-size, 15px);
  line-height: 1.4;
  cursor: pointer;
  min-height: var(--ss-touch-min, 44px);
  display: flex;
  align-items: center;
  color: var(--ss-text, #0F172A);
  transition: background-color 0.1s ease;
}
.ss-option:hover,
.ss-option.is-active {
  background: var(--ss-subtle, #EBF2F0);
}
.ss-option.is-selected {
  background: var(--ss-brand-soft, #D8F3E8);
  font-weight: 700;
  color: var(--ss-on-brand-soft, #004734);
}
.ss-empty {
  padding: 16px 12px;
  text-align: center;
  font-size: var(--ss-caption-size, 14px);
  color: var(--ss-muted, #475569);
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

  const theme = data?.theme;
  if (wrapper && theme) {
    Object.entries(theme).forEach(([k, v]) => wrapper.style.setProperty(k, v));
  }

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

        tk = get_tokens()
        c = tk["colors"]
        payload = {
            "label": label,
            "options": [{"value": opt, "label": format_func(opt)} for opt in options],
            "selected": selected_hint,
            "placeholder": search_placeholder,
            "theme": {
                "--ss-font": tk["font"],
                "--ss-surface": c["bgSurface"],
                "--ss-subtle": c["bgSurfaceSubtle"],
                "--ss-text": c["textPrimary"],
                "--ss-muted": c["textMuted"],
                "--ss-border": c["borderDefault"],
                "--ss-border-subtle": c["borderSubtle"],
                "--ss-brand": c["brandPrimary"],
                "--ss-brand-soft": c["brandPrimarySoft"],
                "--ss-on-brand-soft": c["brandOnPrimarySoft"],
                "--ss-touch-min": tk["ergo"]["touchTargetMin"],
                "--ss-bw": tk["ergo"]["borderWidth"],
                "--ss-body-size": tk["scale"]["body"]["size"],
                "--ss-caption-size": tk["scale"]["caption"]["size"],
            },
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
