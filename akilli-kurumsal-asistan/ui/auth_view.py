import streamlit as st
from core.config import DEBUG_MODE, KVKK_VERSION
from core.security import escape_markdown, safe_html
from repositories.platform_repo import authenticate_user, register_organization
from repositories.tenant_repo import TenantRepository
from ui.common import flash, show_flash, load_kvkk_text
from ui.theme import APP_TITLE, APP_SUBTITLE, render_theme_toggle


def render_auth_screen():
    h_left, h_right = st.columns([4.4, 1], gap="medium")
    with h_left:
        st.markdown(
            f"""
            <div class="hero-banner">
                <span class="hero-kicker">💠 Kurumsal Destek & Bilgi Platformu</span>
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
    t1, t2 = st.tabs(["🔐 Kurumsal Giriş", "🏢 Yeni Kurum Kaydı (Davet Kodu)"])

    with t1:
        col_l, col_r = st.columns([1.15, 1], gap="large")
        with col_l:
            with st.form("login_form"):
                st.subheader("Oturum Açın")
                st.caption("Kurum kodunuz, kullanıcı adınız ve parolanızla giriş yapın.")
                org_code = st.text_input("Kurum Kodu", placeholder="Örn: DEMO-KURUM")
                username = st.text_input("Kullanıcı Adı", placeholder="Örn: yonetici1")
                password = st.text_input("Parola", type="password", placeholder="Parolanızı girin")
                if st.form_submit_button("Giriş Yap", type="primary", width="stretch"):
                    user_data, msg = authenticate_user(org_code, username, password)
                    if user_data:
                        st.session_state["user"] = user_data
                        st.rerun()
                    else:
                        st.error(msg)
        with col_r:
            if DEBUG_MODE:
                st.markdown(
                    """
                    <div class="clean-card">
                        <h4>🧪 Demo Giriş Bilgileri</h4>
                        <p>Hızlı test için hazır demo hesapları:</p>
                        <ul>
                            <li><b>Kurum Kodu:</b> <code>DEMO-KURUM</code></li>
                            <li><b>Yönetici:</b> <code>yonetici1</code> • <b>Parola:</b> <code>Demo1234</code></li>
                            <li><b>Uzman:</b> <code>uzman1</code> • <b>Parola:</b> <code>Demo1234</code></li>
                            <li><b>Çalışan:</b> <code>calisan1</code> • <b>Parola:</b> <code>Demo1234</code></li>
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

    with t2:
        st.subheader("Yeni Kurum Çalışma Alanı Aç")
        st.caption("Tek kullanımlık davet kodunuzla kurumunuza özel izole destek portalı oluşturun.")
        with st.form("register_org_form"):
            c1, c2 = st.columns(2, gap="large")
            with c1:
                invite = st.text_input("Tek Kullanımlık Davet Kodu", type="password", placeholder="INV-...")
                new_org_id = st.text_input("Kurum Kodu", placeholder="Örn: SP-TEKNO")
                new_org_name = st.text_input("Kurum / Şirket Adı", placeholder="Örn: Sp Tekno A.Ş.")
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
            if st.form_submit_button("Kurumu Oluştur", type="primary", width="stretch"):
                if not kvkk_ok:
                    st.error("Devam etmek için KVKK onay kutusunu işaretlemelisiniz.")
                else:
                    ok, msg = register_organization(new_org_id, new_org_name, invite, admin_user, admin_name, admin_pwd)
                    (st.success if ok else st.error)(msg)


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

    if not user.get("kvkk_accepted_at") or user.get("kvkk_version") != KVKK_VERSION:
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
