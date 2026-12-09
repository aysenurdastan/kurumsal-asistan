import streamlit as st
from core.config import DEBUG_MODE
from core.security import safe_html
from repositories.platform_repo import authenticate_user, register_organization
from repositories.tenant_repo import TenantRepository
from ui.common import flash, show_flash, load_kvkk_text


def render_auth_screen():
    st.markdown(
        """
        <div class="hero-banner">
            <h2 style="margin:0;">🛡️ Akıllı Kurumsal Destek ve Görsel Arıza Çözüm Asistanı</h2>
            <p style="margin:0.35rem 0 0 0; opacity:0.95;">Kurum bazlı şifreli, kör indeksli ve token dostu destek platformu</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    show_flash()
    t1, t2 = st.tabs(["🔐 Kurumsal Giriş Yap", "🏢 Davet Koduyla Yeni Kurum Oluştur"])

    with t1:
        col_l, col_r = st.columns([1.2, 1], gap="large")
        with col_l:
            with st.form("login_form"):
                st.subheader("Hesabınıza Giriş Yapın")
                org_code = st.text_input("Kurum Kodu", placeholder="Örn: KURUM-KODU")
                username = st.text_input("Kullanıcı Adı", placeholder="Kullanıcı adınız")
                password = st.text_input("Parola", type="password")
                if st.form_submit_button("Giriş Yap", type="primary", use_container_width=True):
                    user_data, msg = authenticate_user(org_code, username, password)
                    if user_data:
                        st.session_state["user"] = user_data
                        st.rerun()
                    else:
                        st.error(msg)
        with col_r:
            if DEBUG_MODE:
                st.info(
                    "🧪 **DEBUG modu aktif:** `DEMO-KURUM` kurumu oluşturuldu. Roller: `calisan1`, `uzman1`, "
                    "`yonetici1` (parola: `Demo1234`). Canlı ortamda `DEBUG=false` olmalıdır."
                )
            else:
                st.markdown(
                    """
                    <div class="clean-card">
                        <h4 style="margin-top:0; color:#136F63;">🔒 Güvenlik İlkeleri</h4>
                        <ul>
                            <li>5 hatalı girişte hesap 15 dakika kilitlenir.</li>
                            <li>Her kurumun verisi yalnızca kendi şifreleme anahtarıyla açılır.</li>
                            <li>Yeni kurum açmak için platform operatöründen tek kullanımlık davet kodu alın.</li>
                        </ul>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    with t2:
        st.subheader("Yeni Kurum Çalışma Alanı Oluştur")
        with st.form("register_org_form"):
            c1, c2 = st.columns(2)
            with c1:
                invite = st.text_input("Tek Kullanımlık Davet Kodu", type="password", placeholder="INV-...")
                new_org_id = st.text_input("Benzersiz Kurum Kodu", placeholder="Örn: ABC-DESTEK")
                new_org_name = st.text_input("Kurum / Şirket Adı", placeholder="Örn: ABC Teknoloji A.Ş.")
            with c2:
                admin_name = st.text_input("Yönetici Ad Soyad")
                admin_user = st.text_input("Yönetici Kullanıcı Adı")
                admin_pwd = st.text_input("Yönetici Parolası (en az 8 karakter, büyük/küçük harf ve rakam)", type="password")
            with st.expander("📜 KVKK Aydınlatma Metni"):
                st.markdown(load_kvkk_text().replace("{ORG}", "kurumunuz"))
            kvkk_ok = st.checkbox("KVKK Aydınlatma Metni'ni okudum; verilerin işlenmesine ve yurt dışındaki AI servisine aktarımına onay veriyorum.")
            if st.form_submit_button("Kurumu Oluştur", type="primary"):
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
            if st.form_submit_button("Parolayı Güncelle", type="primary"):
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

    from core.config import KVKK_VERSION
    if not user.get("kvkk_accepted_at") or user.get("kvkk_version") != KVKK_VERSION:
        st.markdown(
            f'<div class="clean-card"><h4 style="margin-top:0; color:#136F63;">📜 KVKK Aydınlatma ve Açık Rıza '
            f'({safe_html(user["org_name"])})</h4></div>',
            unsafe_allow_html=True,
        )
        st.markdown(load_kvkk_text().replace("{ORG}", user["org_name"].replace("{", "").replace("}", "")))
        if st.button("✅ Okudum ve Onaylıyorum", type="primary"):
            repo.accept_kvkk()
            st.rerun()
        return False
    return True
