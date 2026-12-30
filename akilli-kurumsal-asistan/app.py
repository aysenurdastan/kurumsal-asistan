import logging
import time

import streamlit as st

from core import config as app_config
from core.database import init_schema
from core.security import master_key_source, safe_html
from repositories.platform_repo import (
    delete_user_session,
    get_active_user,
    get_user_by_session_token,
    purge_expired_data,
    reindex_all_orgs_if_needed,
    seed_demo_environment,
)
from repositories.tenant_repo import AuthorizationError, TenantRepository
from ui.analytics_view import render_analytics_tab
from ui.assistant_view import render_assistant_tab
from ui.auth_view import render_auth_screen, render_mandatory_gates
from ui.common import badge, flash, show_flash
from ui.guide_view import render_guide_tab
from ui.knowledge_view import render_knowledge_tab
from ui.theme import APP_SUBTITLE, APP_TITLE, inject_theme_css, render_theme_toggle
from ui.tickets_view import render_tickets_tab

logger = logging.getLogger("kurumsal_asistan.app")

st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)


@st.cache_resource(show_spinner=False)
def _bootstrap(db_path: str) -> bool:
    """Veritabanı başına bir kez: şema, demo/debug veri, arama indeksi geçişi ve süre dolumu temizliği."""
    init_schema()
    seed_demo_environment(app_config.ENABLE_DEMO_MODE, include_debug_users=app_config.DEBUG_MODE)
    reindex_all_orgs_if_needed()
    purge_expired_data()
    return True


def _logout(message: str | None = None):
    dark = bool(st.session_state.get("dark_mode", False))
    sid = st.session_state.get("_sid") or st.query_params.get("sid")
    if isinstance(sid, list):
        sid = sid[-1] if sid else None
    if sid:
        delete_user_session(str(sid))
    st.query_params.pop("sid", None)
    st.session_state.clear()
    if dark:
        st.session_state["dark_mode"] = True
    if message:
        flash("warning", message)
    st.rerun()


def _current_user() -> dict | None:
    """Oturumu her çalıştırmada DB'den yeniden doğrular; yenilemede sid token'ı varsa oturumu geri yükler."""
    sess = st.session_state.get("user")
    now = time.time()
    if not sess:
        sid = st.query_params.get("sid")
        if isinstance(sid, list):
            sid = sid[-1] if sid else None
        if sid:
            restored = get_user_by_session_token(str(sid))
            if restored is not None:
                st.session_state["user"] = restored
                st.session_state["_sid"] = str(sid)
                st.session_state["_last_active"] = now
                return restored
            st.query_params.pop("sid", None)
        return None
    if now - st.session_state.get("_last_active", now) > app_config.SESSION_TIMEOUT_MIN * 60:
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
    except Exception:  # noqa: BLE001 — ayrıntı kullanıcıya sızdırılmaz, sunucu loguna yazılır
        logger.exception("Beklenmeyen arayüz hatası")
        st.error("Beklenmeyen bir hata oluştu. Sorun sürerse sistem yöneticinize bildirin.")


def _render_top_bar(user: dict, repo: TenantRepository):
    role_tone = "info" if user["role"] == "Yönetici" else ("guide" if user["role"] == "Uzman" else "neutral")
    c_brand, c_guide, c_theme, c_refresh, c_acc, c_out = st.columns(
        [4.2, 0.95, 0.9, 0.85, 1.05, 0.85],
        gap="small",
        vertical_alignment="center",
    )
    with c_brand:
        badges_html = f'{badge(user["role"], role_tone)} {badge(user["org_id"], "neutral")}'
        st.markdown(
            f"""
            <div class="app-brand">
                <div class="app-logo">🛡️</div>
                <div class="app-brand-text">
                    <div class="app-brand-title-row">
                        <span class="app-org-name">{safe_html(user['org_name'])}</span>
                        {badges_html}
                    </div>
                    <div class="app-portal-sub">{safe_html(APP_TITLE)} · {safe_html(user['full_name'])}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c_guide:
        with st.popover("❓ Kılavuz", width="stretch"):
            st.markdown(
                """
                <div class="guide-list">
                    <div class="guide-item"><b>1. Sorunu Bildir:</b> Hata görseli veya metnini Asistan sekmesine girin; kişisel alanları siyah kutu ile sansürleyin.</div>
                    <div class="guide-item"><b>2. Kılavuz &amp; YZ Analizi:</b> Önce kurum içi onaylı kılavuzlar taranır, eşleşme yoksa genel öneri şeffaf etiketle sunulur.</div>
                    <div class="guide-item"><b>3. Uzmana Aktar:</b> Sorun çözülmezse tek tıkla şifreli kayıt açıp Destek Kayıtları sekmesinden takip edin.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    with c_theme:
        render_theme_toggle(key="hdr_dark_mode")
    with c_refresh:
        if st.button("🔄 Yenile", key="hdr_refresh", width="stretch", help="Verileri yenile"):
            st.rerun()
    with c_acc:
        with st.popover("👤 Hesabım", width="stretch"):
            kvkk_raw = str(user.get("kvkk_accepted_at") or "").replace("T", " ").replace("Z", "")
            kvkk_status = f"Alındı ({kvkk_raw[:16]})" if len(kvkk_raw) >= 16 else ("Alındı" if kvkk_raw else "Bekliyor")
            quota_text = "-"
            for attr_name in ("get_quota_status", "get_token_quota_status", "get_daily_quota_status"):
                if hasattr(repo, attr_name):
                    try:
                        qs = getattr(repo, attr_name)()
                        if isinstance(qs, dict):
                            quota_text = f"{int(qs.get('used', 0)):,} / {int(qs.get('limit', 0)):,} token"
                            break
                    except Exception:
                        pass
            if quota_text == "-":
                limit_val = getattr(
                    app_config,
                    "DAILY_TOKEN_QUOTA",
                    getattr(app_config, "ORG_DAILY_TOKEN_QUOTA", getattr(app_config, "DAILY_TOKEN_LIMIT", 100000)),
                )
                used_val = 0
                for u_attr in ("get_daily_token_usage", "get_today_tokens"):
                    if hasattr(repo, u_attr):
                        try:
                            used_val = int(getattr(repo, u_attr)())
                            break
                        except Exception:
                            pass
                quota_text = f"{used_val:,} / {int(limit_val):,} token"
            st.markdown(
                f"""
                <div class="sec-head"><p class="sec-head-title">Hesap Bilgilerim</p></div>
                <div class="profile-card">
                    <div class="profile-row"><span class="profile-label">Ad Soyad</span><span class="profile-val">{safe_html(user['full_name'])}</span></div>
                    <div class="profile-row"><span class="profile-label">Kullanıcı</span><span class="profile-val">@{safe_html(user['username'])}</span></div>
                    <div class="profile-row"><span class="profile-label">Rol</span><span class="profile-val">{safe_html(user['role'])}</span></div>
                    <div class="profile-row"><span class="profile-label">Kurum</span><span class="profile-val">{safe_html(user['org_name'])} ({safe_html(user['org_id'])})</span></div>
                    <div class="profile-row"><span class="profile-label">KVKK Onayı</span><span class="profile-val">{safe_html(kvkk_status)}</span></div>
                    <div class="profile-row"><span class="profile-label">Oturum Zaman Aşımı</span><span class="profile-val">{int(app_config.SESSION_TIMEOUT_MIN)} dk</span></div>
                    <div class="profile-row"><span class="profile-label">Kurum Günlük AI Kotası</span><span class="profile-val">{safe_html(quota_text)}</span></div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            old_p = st.text_input("Mevcut Parola", type="password", key="acc_old")
            new_p = st.text_input("Yeni Parola", type="password", key="acc_new")
            if st.button("Parolayı Değiştir", key="acc_save", type="primary", width="stretch"):
                ok, msg = repo.change_own_password(old_p, new_p)
                (st.success if ok else st.error)(msg)
    with c_out:
        if st.button("🚪 Çıkış", key="hdr_logout", width="stretch"):
            repo.log_audit("LOGOUT")
            _logout()

    st.markdown('<div class="app-header-line"></div>', unsafe_allow_html=True)


def _render_assistant_test_tab(user: dict, repo: TenantRepository):
    st.info(
        "🧪 Yönetici/Uzman Test Alanı: Yüklenen kılavuzların yapay zekâ yanıtlarını buradan kontrol edebilirsiniz."
    )
    render_assistant_tab(user, repo)


def main():
    inject_theme_css()
    _bootstrap(str(app_config.DB_PATH))
    show_flash("global")

    user = _current_user()
    if user is None:
        render_auth_screen()
        return

    repo = TenantRepository(user["org_id"], user["username"], user["role"])
    if not render_mandatory_gates(user, repo):
        return

    _render_top_bar(user, repo)

    if user["role"] == "Yönetici" and not app_config.DEBUG_MODE and master_key_source() == "file":
        st.warning(
            "⚠️ Ana şifreleme anahtarı veritabanıyla aynı diskte dosyada tutuluyor. Canlı ortamda "
            "`MASTER_ENCRYPTION_KEYS` ortam değişkenini kullanın ve anahtarın yedeğini ayrı saklayın."
        )

    if user["role"] == "Yönetici":
        tabs = st.tabs(
            [
                "📋 Destek Kayıtları",
                "📚 Bilgi Tabanı",
                "📊 Analitik",
                "🧪 Asistan Testi",
                "📖 Nasıl Kullanılır?",
            ]
        )
        _safe_tabs = [
            (tabs[0], render_tickets_tab),
            (tabs[1], render_knowledge_tab),
            (tabs[2], render_analytics_tab),
            (tabs[3], _render_assistant_test_tab),
            (tabs[4], render_guide_tab),
        ]
    elif user["role"] == "Uzman":
        tabs = st.tabs(
            [
                "📋 Destek Kayıtları",
                "🧪 Asistan Testi",
                "📖 Nasıl Kullanılır?",
            ]
        )
        _safe_tabs = [
            (tabs[0], render_tickets_tab),
            (tabs[1], _render_assistant_test_tab),
            (tabs[2], render_guide_tab),
        ]
    else:
        tabs = st.tabs(["🤖 Asistan", "📋 Kayıtlarım", "📖 Nasıl Kullanılır?"])
        _safe_tabs = [
            (tabs[0], render_assistant_tab),
            (tabs[1], render_tickets_tab),
            (tabs[2], render_guide_tab),
        ]

    for tab, fn in _safe_tabs:
        with tab:
            _safe(fn, user, repo)

    st.markdown(
        f"""
        <div class="slim-footer">
            🔒 <b>KVKK &amp; Kurumsal Güvenlik:</b> {safe_html(APP_SUBTITLE)} · Hassas veriler AES-GCM ile şifrelenir, görsel EXIF verileri otomatik temizlenir.
        </div>
        """,
        unsafe_allow_html=True,
    )


main()
