import logging
import time

import streamlit as st

from core.config import DEBUG_MODE, SESSION_TIMEOUT_MIN
from core.database import init_schema
from core.security import safe_html, master_key_source
from repositories.platform_repo import (
    get_active_user,
    seed_demo_data_if_debug,
    reindex_all_orgs_if_needed,
    purge_expired_data,
)
from repositories.tenant_repo import TenantRepository, AuthorizationError
from ui.auth_view import render_auth_screen, render_mandatory_gates
from ui.assistant_view import render_assistant_tab
from ui.tickets_view import render_tickets_tab
from ui.knowledge_view import render_knowledge_tab
from ui.analytics_view import render_analytics_tab
from ui.common import flash

logger = logging.getLogger("kurumsal_asistan.app")

st.set_page_config(page_title="Akıllı Kurumsal Asistan", page_icon="🛡️", layout="wide", initial_sidebar_state="collapsed")

st.markdown(
    """
    <style>
    .hero-banner { background: linear-gradient(135deg, #0F4C5C 0%, #136F63 100%); color:#fff; padding:1.4rem 1.8rem; border-radius:14px; margin-bottom:1.2rem; }
    .clean-card { background:#ffffff; color:#1f2937; border:1px solid #e5e7eb; border-radius:12px; padding:1rem 1.2rem; margin-bottom:.9rem; box-shadow:0 1px 3px rgba(0,0,0,.05); }
    .clean-card code { color:#0F4C5C; }
    @media (max-width: 640px) { .hero-banner { padding:.9rem 1rem; } .hero-banner h2 { font-size:1.15rem; } }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource(show_spinner=False)
def _bootstrap() -> bool:
    """Süreç başına bir kez: şema, (yalnızca DEBUG) demo veri, arama indeksi geçişi ve süre dolumu temizliği."""
    init_schema()
    seed_demo_data_if_debug(DEBUG_MODE)
    reindex_all_orgs_if_needed()
    purge_expired_data()
    return True


def _logout(message: str | None = None):
    st.session_state.clear()
    if message:
        flash("warning", message)
    st.rerun()


def _current_user() -> dict | None:
    """Oturumu her çalıştırmada DB'den yeniden doğrular: pasif/silinen/rolü değişen kullanıcı anında etkilenir."""
    sess = st.session_state.get("user")
    if not sess:
        return None
    now = time.time()
    if now - st.session_state.get("_last_active", now) > SESSION_TIMEOUT_MIN * 60:
        _logout("Hareketsizlik nedeniyle oturumunuz kapatıldı.")
    fresh = get_active_user(sess["org_id"], sess["username"])
    if fresh is None:
        _logout("Hesabınız pasif veya silinmiş; oturum kapatıldı.")
    st.session_state["user"] = fresh
    st.session_state["_last_active"] = now
    return fresh


def _safe(render_fn, *args):
    try:
        render_fn(*args)
    except AuthorizationError as exc:
        st.error(f"⛔ {exc}")
    except (ValueError, LookupError) as exc:
        st.error(str(exc))
    except Exception:   # noqa: BLE001 — ayrıntı kullanıcıya sızdırılmaz, sunucu loguna yazılır
        logger.exception("Beklenmeyen arayüz hatası")
        st.error("Beklenmeyen bir hata oluştu. Sorun sürerse sistem yöneticinize bildirin.")


def main():
    _bootstrap()
    user = _current_user()
    if user is None:
        render_auth_screen()
        return

    repo = TenantRepository(user["org_id"], user["username"], user["role"])
    if not render_mandatory_gates(user, repo):
        return

    c1, c2 = st.columns([5, 1])
    with c1:
        st.markdown(
            f"""
            <div class="hero-banner" style="padding:1rem 1.4rem;">
                <h3 style="margin:0;">🛡️ {safe_html(user['org_name'])}</h3>
                <p style="margin:.2rem 0 0 0; opacity:.9;">{safe_html(user['full_name'])} • {safe_html(user['role'])} • <code>{safe_html(user['org_id'])}</code></p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        if st.button("🚪 Çıkış", use_container_width=True):
            repo.log_audit("LOGOUT")
            _logout()
        with st.popover("🔑 Hesabım", use_container_width=True):
            old_p = st.text_input("Mevcut Parola", type="password", key="acc_old")
            new_p = st.text_input("Yeni Parola", type="password", key="acc_new")
            if st.button("Parolayı Değiştir", key="acc_save"):
                ok, msg = repo.change_own_password(old_p, new_p)
                (st.success if ok else st.error)(msg)

    if user["role"] == "Yönetici" and not DEBUG_MODE and master_key_source() == "file":
        st.warning(
            "⚠️ Ana şifreleme anahtarı veritabanıyla aynı diskte dosyada tutuluyor. Canlı ortamda "
            "`MASTER_ENCRYPTION_KEYS` ortam değişkenini kullanın ve anahtarın yedeğini ayrı saklayın."
        )

    if user["role"] == "Yönetici":
        tabs = st.tabs(["🤖 Asistan", "🎫 Destek Kayıtları", "📊 Raporlar", "⚙️ Yönetim"])
        _safe_tabs = [(tabs[0], render_assistant_tab), (tabs[1], render_tickets_tab),
                      (tabs[2], render_analytics_tab), (tabs[3], render_knowledge_tab)]
    elif user["role"] == "Uzman":
        tabs = st.tabs(["🤖 Asistan", "🎫 Uzman Kuyruğu", "📊 Raporlar"])
        _safe_tabs = [(tabs[0], render_assistant_tab), (tabs[1], render_tickets_tab), (tabs[2], render_analytics_tab)]
    else:
        tabs = st.tabs(["🤖 Asistan", "🎫 Kayıtlarım"])
        _safe_tabs = [(tabs[0], render_assistant_tab), (tabs[1], render_tickets_tab)]

    for tab, fn in _safe_tabs:
        with tab:
            _safe(fn, user, repo)


main()
