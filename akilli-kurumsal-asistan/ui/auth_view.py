import re
import streamlit as st

from core import config as app_config
from core.security import escape_markdown, safe_html
from repositories.platform_repo import (
    authenticate_user,
    create_user_session,
    register_organization,
    seed_demo_environment,
)
from repositories.tenant_repo import TenantRepository
from ui.common import flash, show_flash, load_kvkk_text
from ui.theme import APP_TITLE, APP_SUBTITLE, render_theme_toggle


def _complete_login(user_data: dict):
    """Oturumu belleğe, veritabanı user_sessions tablosuna ve URL sid parametresine yazar."""
    token = create_user_session(user_data["org_id"], user_data["username"])
    st.session_state["user"] = user_data
    st.session_state["_sid"] = token
    st.query_params["sid"] = token
    st.rerun()


def render_auth_screen():
    h_left, h_right = st.columns([4.4, 1], gap="medium")
    with h_left:
        st.markdown(
            f"""
            <div class="hero-banner">
                <span class="hero-kicker">💠 Kurumsal Destek &amp; Bilgi Platformu</span>
                <h2 style="margin:0;">{safe_html(APP_TITLE)}</h2>
                <p style="margin:0.35rem 0 0 0; opacity:0.95;">{safe_html(APP_SUBTITLE)} — Kuruma özel şifreli, KVKK uyumlu yapay zeka destek merkezi</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with h_right:
        st.write("")
        render_theme_toggle("auth_dark_mode")

    show_flash()
    reg_tab_label = "🏢 Yeni Kurum Oluştur (Davet Kodu)" if app_config.REQUIRE_INVITE_CODE else "🏢 Yeni Kurum Oluştur"
    t1, t2 = st.tabs(["🔐 Kurumsal Giriş", reg_tab_label])

    with t1:
        col_l, col_r = st.columns([1.15, 1], gap="large")
        with col_l:
            with st.form("login_form"):
                st.subheader("Oturum Açın")
                st.caption("Kurum kodunuz, kullanıcı adınız ve parolanızla giriş yapın.")
                org_code = st.text_input("Kurum Kodu", placeholder="Örn: DEMO-KURUM")
                username = st.text_input("Kullanıcı Adı", placeholder="Örn: demo-yonetici")
                password = st.text_input("Parola", type="password", placeholder="Parolanızı girin")
                if st.form_submit_button("Giriş Yap", type="primary", width="stretch"):
                    user_data, msg = authenticate_user(org_code, username, password)
                    if user_data:
                        _complete_login(user_data)
                    else:
                        st.error(msg)
        with col_r:
            if app_config.DEBUG_MODE:
                st.markdown(
                    """
                    <div class="clean-card">
                        <h4>🧪 Demo Giriş Bilgileri</h4>
                        <p>Hızlı test için hazır demo hesapları:</p>
                        <ul>
                            <li><b>Kurum Kodu:</b> <code>DEMO-KURUM</code></li>
                            <li><b>Demo Yönetici:</b> <code>demo-yonetici</code> • <b>Parola:</b> <code>Demo2026!</code></li>
                            <li><b>Demo Çalışan:</b> <code>demo-calisan</code> • <b>Parola:</b> <code>Demo2026!</code></li>
                            <li><b>Test Hesapları:</b> <code>yonetici1</code> / <code>uzman1</code> / <code>calisan1</code> (<code>Demo1234</code>)</li>
                        </ul>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    """
                    <div class="clean-card">
                        <h4>🔒 Güvenli Kurumsal Mimari</h4>
                        <ul>
                            <li><b>Kurum İzolasyonu:</b> Her kurumun kılavuzları ve destek kayıtları kendi özel anahtarıyla şifrelenir.</li>
                            <li><b>Hesap Koruması:</b> 5 hatalı parola denemesinde hesap 15 dakika otomatik kilitlenir.</li>
                            <li><b>KVKK Gizliliği:</b> Görsel EXIF temizliği ve siyah kutu sansürleme yerleşik olarak sunulur.</li>
                        </ul>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        with st.container(border=True):
            st.markdown(
                "#### 🎓 Değerlendirme & Hızlı Test Rehberi (2 Dakika)\n"
                "- **Bu sistem nedir:** Kurum içi teknik arızaları ekran görüntüsü veya metinle analiz eden, "
                "şirket kılavuzlarına dayalı (RAG) yapay zekâ destek portalıdır.\n"
                "- **Adım 1 (Çalışan):** \"Çalışan Olarak Dene\" butonuna tıklayın, bir hata metni yazın veya görsel "
                "yükleyin; yapay zekâ çözümünü görüp \"Çözülmedi, Uzmana Aktar\" deyin.\n"
                "- **Adım 2 (Yönetici):** Sağ üstten çıkış yapıp \"Yönetici Olarak Dene\" ile girin; gelen kaydı "
                "\"Destek Kayıtları\"nda inceleyin, \"Bilgi Tabanı\" ve \"Analitik\" sekmelerine bakın.\n"
                "- **Adım 3 (Test & Kurum Kaydı):** İsterseniz \"🧪 Asistan Testi\" sekmesinden kılavuzları test edin "
                "veya \"Yeni Kurum Oluştur\" sekmesinden davet kodu olmadan yeni şirket açın."
            )

        if app_config.ENABLE_DEMO_MODE:
            with st.container(border=True):
                d_info, d_btn1, d_btn2 = st.columns([2.2, 1, 1], gap="medium", vertical_alignment="center")
                with d_info:
                    st.markdown(
                        "**🚀 Hızlı Demo Girişi**  \n"
                        "`DEMO-KURUM` örnek kılavuzları ve destek kayıtlarıyla parola yazmadan tek tıkla test edin."
                    )
                with d_btn1:
                    if st.button("Yönetici Olarak Dene", key="quick_demo_admin", type="primary", width="stretch"):
                        seed_demo_environment(True, include_debug_users=app_config.DEBUG_MODE)
                        demo_user, err = authenticate_user("DEMO-KURUM", "demo-yonetici", "Demo2026!")
                        if demo_user:
                            _complete_login(demo_user)
                        else:
                            st.error(err)
                with d_btn2:
                    if st.button("Çalışan Olarak Dene", key="quick_demo_emp", width="stretch"):
                        seed_demo_environment(True, include_debug_users=app_config.DEBUG_MODE)
                        demo_user, err = authenticate_user("DEMO-KURUM", "demo-calisan", "Demo2026!")
                        if demo_user:
                            _complete_login(demo_user)
                        else:
                            st.error(err)

    with t2:
        st.subheader("Yeni Kurum Çalışma Alanı Aç")
        if app_config.REQUIRE_INVITE_CODE:
            st.caption("Tek kullanımlık davet kodunuzla kurumunuza özel izole destek portalı oluşturun.")
        else:
            st.caption("Davet kodu gerekmeden kurum bilgilerinizi girerek şifreli çalışma alanınızı hemen oluşturun.")
        with st.form("register_org_form"):
            c1, c2 = st.columns(2, gap="large")
            invite = ""
            with c1:
                new_org_name = st.text_input("Kurum / Şirket Adı", placeholder="Örn: Sp Tekno A.Ş.")
                new_org_id = st.text_input(
                    "Kurum Kodu (Opsiyonel — boş bırakılırsa otomatik üretilir)",
                    placeholder="Örn: SP-TEKNO",
                )
                if app_config.REQUIRE_INVITE_CODE:
                    invite = st.text_input("Tek Kullanımlık Davet Kodu", type="password", placeholder="INV-...")
                else:
                    with st.expander("🎟️ Davet Kodu Gir (Opsiyonel)"):
                        invite = st.text_input(
                            "Davet Kodu (varsa)",
                            type="password",
                            placeholder="INV-... (zorunlu değil)",
                        )
            with c2:
                admin_name = st.text_input("Yönetici Ad Soyad", placeholder="Örn: Ayşe Yılmaz")
                admin_user = st.text_input("Yönetici Kullanıcı Adı", placeholder="Örn: ayse.yilmaz")
                admin_pwd = st.text_input(
                    "Yönetici Parolası (en az 8 karakter, büyük/küçük harf ve rakam)",
                    type="password",
                )
            with st.expander("📜 KVKK Aydınlatma Metni"):
                st.markdown(load_kvkk_text().replace("{ORG}", "kurumunuz"))
            kvkk_ok = st.checkbox(
                "KVKK Aydınlatma Metni'ni okudum; verilerin işlenmesine ve yurt dışındaki AI servisine aktarımına onay veriyorum."
            )
            if st.form_submit_button("Kurumu Oluştur ve Giriş Yap", type="primary", width="stretch"):
                if not kvkk_ok:
                    st.error("Devam etmek için KVKK onay kutusunu işaretlemelisiniz.")
                else:
                    ok, msg = register_organization(
                        new_org_id, new_org_name, invite, admin_user, admin_name, admin_pwd
                    )
                    if ok:
                        m = re.search(r"\(([A-Z0-9\-]+)\)", msg)
                        created_org = m.group(1) if m else new_org_id.strip().upper()
                        user_data, _ = authenticate_user(created_org, admin_user, admin_pwd)
                        if user_data:
                            flash("success", msg)
                            _complete_login(user_data)
                        else:
                            st.success(msg)
                    else:
                        st.error(msg)


def render_mandatory_gates(user: dict, repo: TenantRepository) -> bool:
    """Geçici parola değişikliği ve KVKK onay kapıları. Kapı açıksa False döner (uygulama durur)."""
    if user.get("must_change_password"):
        st.warning("🔑 Güvenlik politikası gereği ilk girişte geçici parolanızı değiştirmeniz zorunludur.")
        with st.form("force_pwd_change"):
            old_p = st.text_input("Geçici Parolanız", type="password")
            new_p = st.text_input("Yeni Parola (en az 8 karakter, büyük/küçük harf, rakam)", type="password")
            new_p2 = st.text_input("Yeni Parola (Tekrar)", type="password")
            if st.form_submit_button("Parolayı Güncelle", type="primary", width="stretch"):
                if new_p != new_p2:
                    st.error("Yeni parolalar eşleşmiyor.")
                else:
                    ok, msg = repo.change_own_password(old_p, new_p)
                    if ok:
                        flash("success", msg)
                        st.rerun()
                    else:
                        st.error(msg)
        return False

    if not user.get("kvkk_accepted_at") or user.get("kvkk_version") != KVKK_VERSION_CURRENT():
        st.markdown(
            f'<div class="clean-card"><h4>📜 KVKK Aydınlatma ve Açık Rıza '
            f'({safe_html(user["org_name"])})</h4>'
            f'<p style="margin:0;">Devam edebilmek için güncel aydınlatma metnini inceleyip onaylamanız gerekir.</p></div>',
            unsafe_allow_html=True,
        )
        safe_org = escape_markdown(user["org_name"].replace("{", "").replace("}", ""))
        st.markdown(load_kvkk_text().replace("{ORG}", safe_org))
        if st.button("✅ Okudum ve Onaylıyorum", type="primary"):
            repo.accept_kvkk()
            st.rerun()
        return False
    return True


def KVKK_VERSION_CURRENT() -> str:
    return app_config.KVKK_VERSION
