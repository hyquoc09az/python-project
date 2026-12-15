"""M06: Thành phần đăng nhập / đăng ký và quản lý phiên người dùng trên Streamlit."""

from __future__ import annotations

import time
from typing import Any

import streamlit as st
from sqlalchemy import Engine

from src.services.auth import (
    SESSION_TTL_SECONDS,
    _secret_demo_password,
    authenticate_user,
    create_user,
    create_session_token,
    ensure_demo_users,
    get_user_by_id,
    verify_session_token,
)
from src.ui.theme import push_action_popup, show_action_popup_now

_AUTH_STORAGE_KEY = "sg_auth_token"

_JS_PERSIST = """
export default function(component) {
  const { data, setStateValue } = component;
  const key = String(data?.key || "sg_auth_token");
  const mode = String(data?.mode || "restore");
  const token = String(data?.token || "");
  const maxAge = Number(data?.max_age || 2592000);

  function readCookie(name) {
    const prefix = name + "=";
    const parts = (document.cookie || "").split(";");
    for (let i = 0; i < parts.length; i++) {
      const part = parts[i].trim();
      if (part.startsWith(prefix)) {
        try {
          return decodeURIComponent(part.slice(prefix.length));
        } catch (e) {
          return part.slice(prefix.length);
        }
      }
    }
    return "";
  }

  function writePersist(val) {
    try {
      localStorage.setItem(key, val);
    } catch (e) {}
    document.cookie = `${key}=${encodeURIComponent(val)}; max-age=${maxAge}; path=/; SameSite=Lax`;
  }

  function clearPersist() {
    try {
      localStorage.removeItem(key);
    } catch (e) {}
    document.cookie = `${key}=; max-age=0; path=/; SameSite=Lax`;
  }

  if (mode === "set" && token) {
    window.__SG_AUTH_RESTORE_SENT__ = null;
    writePersist(token);
  } else if (mode === "clear") {
    window.__SG_AUTH_RESTORE_SENT__ = null;
    clearPersist();
  } else if (mode === "restore") {
    let saved = "";
    try {
      saved = localStorage.getItem(key) || "";
    } catch (e) {}
    if (!saved) {
      saved = readCookie(key);
    }
    if (saved && window.__SG_AUTH_RESTORE_SENT__ !== saved) {
      window.__SG_AUTH_RESTORE_SENT__ = saved;
      setStateValue("token", saved);
    }
  }
}
"""


def _noop() -> None:
    return None


_AUTH_PERSIST_COMPONENT: Any = (
    st.components.v2.component(
        "saigon_auth_persist",
        html='<div style="display:none" aria-hidden="true"></div>',
        css="",
        js=_JS_PERSIST,
    )
    if (hasattr(st, "components") and hasattr(st.components, "v2"))
    else None
)


def _mount_auth_bridge(mode: str, token: str = "", key: str = "auth_persist_bridge") -> Any:
    if _AUTH_PERSIST_COMPONENT is None:
        return None
    return _AUTH_PERSIST_COMPONENT(
        key=key,
        data={
            "key": _AUTH_STORAGE_KEY,
            "mode": mode,
            "token": token,
            "max_age": SESSION_TTL_SECONDS,
            "seq": int(time.time() * 1000) if mode in ("set", "clear") else 0,
        },
        default={"token": None},
        on_token_change=_noop,
    )


def _cookie_token() -> str | None:
    try:
        if hasattr(st, "context") and hasattr(st.context, "cookies"):
            val = st.context.cookies.get(_AUTH_STORAGE_KEY)
            return str(val) if val else None
    except Exception:
        pass
    return None


def _token_needs_refresh(token: str) -> bool:
    try:
        exp_ts = int(token.split(".", 2)[1])
        return (exp_ts - int(time.time())) < (SESSION_TTL_SECONDS // 2)
    except Exception:
        return False


def _activate_user_session(engine: Engine, user_id: int) -> None:
    st.session_state.pop("auth_logged_out", None)
    st.session_state.pop("_auth_bad_ls_token", None)
    st.session_state["auth_user_id"] = int(user_id)
    tok = create_session_token(engine, int(user_id))
    if tok:
        st.session_state["auth_persist_action"] = {
            "mode": "set",
            "token": tok,
            "seq": int(time.time() * 1000),
        }


def restore_authenticated_user(engine: Engine) -> dict[str, Any] | None:
    """
    Kiểm tra phiên hiện tại hoặc khôi phục đăng nhập 30 ngày qua cookie / localStorage
    mà chưa vẽ form đăng nhập (giúp phần tiêu đề phía trên hiển thị ngay thông tin người dùng).
    """
    ensure_demo_users(engine)

    user_id = st.session_state.get("auth_user_id")
    if user_id is not None:
        user = get_user_by_id(engine, int(user_id))
        if user is not None:
            action = st.session_state.pop("auth_persist_action", None)
            if isinstance(action, dict) and action.get("mode") == "set" and action.get("token"):
                _mount_auth_bridge(mode="set", token=str(action["token"]))
            return user
        st.session_state.pop("auth_user_id", None)

    logged_out = bool(st.session_state.get("auth_logged_out", False))
    if not logged_out:
        c_tok = _cookie_token()
        if c_tok:
            restored = verify_session_token(engine, c_tok)
            if restored is not None:
                st.session_state["auth_user_id"] = restored["id"]
                if _token_needs_refresh(c_tok):
                    refreshed = create_session_token(engine, restored["id"])
                    if refreshed:
                        _mount_auth_bridge(mode="set", token=refreshed)
                return restored

        res = _mount_auth_bridge(mode="restore")
        ls_tok = getattr(res, "token", None) if res is not None else None
        if isinstance(ls_tok, str) and ls_tok and ls_tok != st.session_state.get("_auth_bad_ls_token"):
            restored = verify_session_token(engine, ls_tok)
            if restored is not None:
                _activate_user_session(engine, restored["id"])
                st.rerun()
            else:
                st.session_state["_auth_bad_ls_token"] = ls_tok
                _mount_auth_bridge(mode="clear", key="auth_persist_clear_invalid")
    else:
        _mount_auth_bridge(mode="clear")

    return None


def render_auth_forms(engine: Engine) -> None:
    """Hiển thị màn hình đăng nhập / tạo tài khoản mới theo phong cách Đồng Xanh Minh Bạch."""
    _, center_col, _ = st.columns([1, 2.6, 1])
    with center_col:
        st.markdown(
            """
            <div class="sg-auth-banner">
                <div style="font-size:1.15rem;font-weight:800;line-height:1.3">🔐 Đăng nhập Sài Gòn – Di Chuyển Xanh</div>
                <div style="font-size:14px;margin-top:4px;line-height:1.48">
                    Mỗi tài khoản lưu riêng hành trình quen thuộc, nhật ký chuyến và thống kê.
                    Phiên đăng nhập tự động ghi nhớ <b>30 ngày</b>.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        tab_login, tab_register = st.tabs(["Đăng nhập", "Tạo tài khoản mới"])

        with tab_login:
            with st.form("login_form", clear_on_submit=False):
                username = st.text_input("Tên đăng nhập", placeholder="Ví dụ: huy hoặc hoang")
                password = st.text_input("Mật khẩu hoặc mã PIN", type="password", placeholder="Nhập mật khẩu / mã PIN")
                submitted = st.form_submit_button("Đăng nhập", type="primary", width="stretch")
                if submitted:
                    user = authenticate_user(engine, username, password)
                    if user is None:
                        show_action_popup_now(
                            "error",
                            "Sai tên đăng nhập hoặc mật khẩu. Hãy kiểm tra lại chữ hoa/chữ thường.",
                            title="❌ Đăng nhập chưa thành công",
                        )
                    else:
                        _activate_user_session(engine, user["id"])
                        push_action_popup("success", f"Xin chào {user['display_name']}!", title="👋 Đăng nhập thành công")
                        st.rerun()

            with st.expander("❓ Quên mật khẩu hoặc cần hỗ trợ đăng nhập?", expanded=False):
                st.write(
                    "Ứng dụng lưu mật khẩu dạng mã hóa an toàn để bảo vệ nhật ký chuyến đi của bạn nên không tự đọc lại được mật khẩu cũ. "
                    "Nếu bạn quên mật khẩu hoặc mã PIN, bạn có thể chuyển sang tab **Tạo tài khoản mới** để tạo nhanh tài khoản mới bằng số điện thoại hoặc tên quen thuộc."
                )

            huy_pw = _secret_demo_password("huy_password", "DEMO_HUY_PASSWORD", "huy123")
            hoang_pw = _secret_demo_password("hoang_password", "DEMO_HOANG_PASSWORD", "hoang123")
            if huy_pw == "huy123" and hoang_pw == "hoang123":
                st.markdown(
                    '<div class="sg-harvest-tip">💡 <b>Tài khoản thử nghiệm mặc định:</b> '
                    '<code>huy</code> / <code>huy123</code> và <code>hoang</code> / <code>hoang123</code>.</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    '<div class="sg-harvest-tip">💡 <b>Tài khoản thử nghiệm:</b> '
                    '<code>huy</code> và <code>hoang</code> (mật khẩu đang dùng theo cấu hình <code>.env</code> / <code>secrets.toml</code>).</div>',
                    unsafe_allow_html=True,
                )

        with tab_register:
            with st.form("register_form", clear_on_submit=True):
                new_user = st.text_input("Tên đăng nhập mới (viết liền, không dấu)", placeholder="vd: bacba hoặc minhanh")
                new_name = st.text_input("Tên hiển thị", placeholder="vd: Bác Ba hoặc Cô Minh Anh")
                new_pw = st.text_input(
                    "Mật khẩu hoặc mã PIN (tối thiểu 4 ký tự)",
                    type="password",
                    placeholder="Ví dụ: 4 số dễ nhớ hoặc mật khẩu",
                )
                reg_btn = st.form_submit_button("Đăng ký tài khoản", type="primary", width="stretch")
                if reg_btn:
                    try:
                        created = create_user(engine, new_user, new_name, new_pw)
                        _activate_user_session(engine, created["id"])
                        push_action_popup(
                            "success",
                            f"Đã tạo tài khoản {created['display_name']} thành công! Chào mừng bạn đến với Sài Gòn – Di Chuyển Xanh.",
                            title="🎉 Tạo tài khoản thành công",
                        )
                        st.rerun()
                    except ValueError as exc:
                        show_action_popup_now("error", str(exc), title="⚠️ Không thể tạo tài khoản")


def render_auth_gate(engine: Engine) -> dict[str, Any] | None:
    """
    Hiển thị màn hình đăng nhập nếu người dùng chưa xác thực.
    Khi đã đăng nhập, trả về dict thông tin người dùng (kèm user_id trong PostgreSQL).
    """
    user = restore_authenticated_user(engine)
    if user is not None:
        return user
    render_auth_forms(engine)
    return None
