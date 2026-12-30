import streamlit as st
from repositories.tenant_repo import TenantRepository, ROLES
from core.security import validate_uploaded_doc_bytes, escape_markdown, safe_html
from services.ai_service import SUPPORTED_MODELS, resolve_ai_credentials, test_gemini_connection
from services.rag_service import extract_text_from_doc_bytes, smart_chunk_document
from services.notify_service import validate_webhook_url
from ui.common import flash, show_flash


def _parse_last_ai_status(raw: str) -> tuple[str, str]:
    """'OK|ts|model|msg' veya 'ERR|ts|model|msg' kaydını (durum, mesaj) olarak çözer."""
    if not raw or "|" not in raw:
        return "", ""
    parts = raw.split("|", 3)
    if len(parts) < 4:
        return "", ""
    return parts[0], parts[3]


def render_knowledge_tab(user: dict, repo: TenantRepository):
    show_flash("knowledge")
    st.subheader("⚙️ Kurum Yönetimi")
    st.caption("Kurum kılavuzlarını yükleyin, uzman çözüm önerilerini onaylayın, personel ve Gemini AI ayarlarını yönetin.")

    t_docs, t_pending, t_staff, t_ai, t_audit = st.tabs(
        ["📚 Kurumsal Dokümanlar", "🧠 Onay Bekleyen Çözümler", "👥 Personel", "🤖 AI ve Bildirim Ayarları", "🧾 Denetim Kayıtları"]
    )

    with t_docs:
        st.markdown("#### 📤 Kılavuz Yükle")
        st.caption(
            "PDF, DOCX, TXT veya MD formatındaki kılavuzlarınızı yükleyin (hızlı demo için proje içindeki `demo_kilavuzlar/` dosyalarını seçebilirsiniz). "
            "Aynı adlı dosya tekrar yüklenirse eski sürüm otomatik güncellenir."
        )
        files = st.file_uploader(
            "Kılavuz Dosyalarını Seçin (PDF, DOCX, TXT, MD — Maks. 10 MB)",
            type=["pdf", "docx", "txt", "md"],
            accept_multiple_files=True,
        )
        if st.button("📥 Şifrele ve Bilgi Bankasına Aktar", type="primary") and files:
            with st.spinner("Dokümanlar parçalanıyor ve şifreleniyor..."):
                for f in files:
                    safe_name = escape_markdown(f.name)
                    raw = f.getvalue()
                    ok, msg = validate_uploaded_doc_bytes(f.name, raw)
                    if not ok:
                        st.error(f"❌ {safe_name}: {msg}")
                        continue
                    text, warn = extract_text_from_doc_bytes(f.name, raw)
                    if warn:
                        st.warning(f"⚠️ {safe_name}: {warn}")
                    if not text.strip():
                        continue
                    count = repo.add_knowledge_chunks(f.name, smart_chunk_document(text))
                    if count:
                        st.success(f"✅ {safe_name}: {count} bilgi bloğu eklendi.")
                    else:
                        st.info(f"ℹ️ {safe_name}: değişiklik yok (içerik zaten kayıtlı).")

        sources = repo.get_sources_summary()
        if sources:
            st.markdown("#### 📁 Yüklü Kılavuzlar")
            for s in sources:
                with st.container(border=True):
                    c1, c2 = st.columns([4.4, 1])
                    c1.markdown(
                        f"📄 **{escape_markdown(s['source_name'])}**  \n"
                        f"Sürüm `v{s['version']}` • `{s['chunk_count']} blok` • Son güncelleme: `{s['last_updated']}`"
                    )
                    if c2.button("🗑️ Sil", key=f"del_src_{s['source_name']}", width="stretch"):
                        n = repo.delete_knowledge_source(s["source_name"])
                        flash("success", f"{escape_markdown(s['source_name'])}: {n} blok silindi.", scope="knowledge")
                        st.rerun()
        else:
            st.info("Henüz kurum kılavuzu yüklenmedi. Yukarıdan dosya seçip bilgi bankasına aktarabilirsiniz.")

    with t_pending:
        st.markdown("#### 🧠 Onay Bekleyen Uzman Çözümleri")
        st.caption("Uzmanların çözdükleri destek kayıtlarından gönderdiği kalıcı çözüm önerilerini inceleyin.")
        pend = repo.list_pending_knowledge()
        if not pend:
            st.info("Onay bekleyen çözüm önerisi bulunmuyor.")
        for p in pend:
            with st.container(border=True):
                st.caption(f"Öneren: {escape_markdown(p['proposed_by'])} • Kayıt #{p['ticket_id']}")
                st.code(p["content"], language=None)
                a, b = st.columns(2)
                if a.button("✅ Onayla ve Bilgi Bankasına Ekle", key=f"ap_{p['id']}", type="primary", width="stretch"):
                    repo.review_pending_knowledge(p["id"], True)
                    flash("success", f"Öneri #{p['id']} onaylandı ve bilgi bankasına eklendi.", scope="knowledge")
                    st.rerun()
                if b.button("❌ Reddet", key=f"rj_{p['id']}", width="stretch"):
                    repo.review_pending_knowledge(p["id"], False)
                    flash("info", f"Öneri #{p['id']} reddedildi.", scope="knowledge")
                    st.rerun()

    with t_staff:
        st.markdown("#### 👥 Kurum Personel Listesi")
        users = repo.list_users()
        st.dataframe(
            [
                {
                    "Kullanıcı": u["username"],
                    "Ad Soyad": u["full_name"],
                    "Rol": u["role"],
                    "Aktif": bool(u["is_active"]),
                    "Kilitli": bool(u["is_locked"]),
                    "Parola değişimi bekliyor": bool(u["must_change_password"]),
                }
                for u in users
            ],
            width="stretch",
            hide_index=True,
        )
        with st.form("add_user_form", clear_on_submit=True):
            st.markdown("**➕ Yeni Personel Ekle**")
            c1, c2 = st.columns(2)
            nu = c1.text_input("Kullanıcı Adı", placeholder="Örn: mehmet.kaya")
            nf = c2.text_input("Ad Soyad", placeholder="Örn: Mehmet Kaya")
            nr = c1.selectbox("Rol", list(ROLES))
            npw = c2.text_input("Geçici Parola", type="password", placeholder="En az 8 karakter, büyük/küçük harf ve rakam")
            if st.form_submit_button("Personeli Ekle", type="primary"):
                ok, msg = repo.create_user(nu, nf, nr, npw)
                if ok:
                    flash("success", msg, scope="knowledge")
                    st.rerun()
                else:
                    st.error(msg)

        st.markdown("#### 🛠️ Personel Yetki ve Hesap İşlemleri")
        names = [u["username"] for u in users]
        target = st.selectbox("Kullanıcı seç", names) if names else None
        if target:
            cur = next(u for u in users if u["username"] == target)
            with st.container(border=True):
                m1, m2, m3 = st.columns([1.4, 1, 1])
                new_role = m1.selectbox("Rol", list(ROLES), index=list(ROLES).index(cur["role"]), key=f"mng_role_{target}")
                with m2:
                    st.write("")
                    new_active = st.checkbox("Hesap aktif", value=bool(cur["is_active"]), key=f"mng_active_{target}")
                with m3:
                    st.write("")
                    if st.button("Kaydet", key=f"mng_save_{target}", type="primary", width="stretch"):
                        try:
                            repo.update_user_status_or_role(target, new_role=new_role, is_active=int(new_active))
                            flash("success", "Kullanıcı güncellendi.", scope="knowledge")
                            st.rerun()
                        except ValueError as exc:
                            st.error(str(exc))

                st.divider()
                r1, r2, r3 = st.columns([1, 1.4, 1])
                with r1:
                    st.write("")
                    if st.button("🔓 Kilidi Aç", key=f"mng_unlock_{target}", width="stretch"):
                        repo.unlock_user(target)
                        flash("success", "Kilit açıldı.", scope="knowledge")
                        st.rerun()
                tmp = r2.text_input("Yeni geçici parola", type="password", key=f"mng_tmp_{target}")
                with r3:
                    st.write("")
                    if st.button("🔑 Parolayı Sıfırla", key=f"mng_reset_{target}", width="stretch"):
                        ok, msg = repo.admin_reset_password(target, tmp)
                        if ok:
                            flash("success", msg, scope="knowledge")
                            st.rerun()
                        else:
                            st.error(msg)

                with st.expander("🗑️ KVKK: Kullanıcıyı Sil ve Verilerini Anonimleştir"):
                    st.caption("Hesap kalıcı silinir; tüm kayıt, görsel ve yorum içerikleri anonimleştirilir, istatistik sayıları korunur.")
                    if st.checkbox(f"{target} kullanıcısının silinmesini onaylıyorum", key=f"mng_del_ok_{target}") and st.button(
                        "Kalıcı Olarak Sil", key=f"mng_del_{target}"
                    ):
                        try:
                            repo.delete_user_data_kvkk(target)
                            if target == user["username"]:
                                st.session_state.clear()
                            else:
                                flash("success", "Kullanıcı silindi ve veriler anonimleştirildi.", scope="knowledge")
                            st.rerun()
                        except ValueError as exc:
                            st.error(str(exc))

    with t_ai:
        cfg = repo.get_org_ai_settings()
        eff_key, eff_model, key_source = resolve_ai_credentials(repo)
        eff_hint = f"…{eff_key[-4:]}" if len(eff_key) >= 8 else ("Tanımlı" if eff_key else "Yok")
        used_today = repo.get_today_request_count()

        st.markdown("#### 🤖 Gemini Yapay Zeka ve Kota Ayarları")
        st.caption(
            "API anahtarını buradan kaydedebilir veya `.env` dosyasındaki `GEMINI_API_KEY` satırına yazabilirsiniz. "
            "Boşluk ve tırnaklar otomatik temizlenir; **yeniden başlatma gerekmeden anında aktif olur**."
        )

        key_badge = f"🟢 {key_source} ({eff_hint})" if eff_key else "🟠 Tanımlı Değil (Çevrimdışı Ekstraktif Mod)"
        st.markdown(
            f"""
            <div class="clean-card">
                <p style="margin-bottom:0.35rem;"><b>Aktif Anahtar:</b> {safe_html(key_badge)} &nbsp;•&nbsp;
                <b>Aktif Multimodal Model:</b> <code>{safe_html(eff_model)}</code> &nbsp;•&nbsp;
                <b>Günlük Kota:</b> <code>{used_today} / {int(cfg['daily_quota'])}</code></p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        state, diag_msg = _parse_last_ai_status(cfg.get("last_ai_status", ""))
        if state == "ERR" and diag_msg:
            st.error(f"⚠️ Son Bağlantı Durumu: {diag_msg}")
        elif state == "OK" and diag_msg:
            st.success(f"✅ {diag_msg}")

        model_options = list(dict.fromkeys([eff_model, *SUPPORTED_MODELS]))
        with st.form("org_ai_form", clear_on_submit=True):
            new_key = st.text_input(
                "Gemini API Anahtarı (mevcut anahtarı korumak için boş bırakın)",
                type="password",
                placeholder="AI Studio API anahtarınızı buraya yapıştırın...",
            )
            c_m, c_q = st.columns([1.4, 1])
            sel_model = c_m.selectbox(
                "Gemini Modeli (Görsel + Metin Destekli)",
                model_options,
                index=model_options.index(eff_model),
            )
            quota = c_q.number_input("Günlük AI İstek Kotası", min_value=1, max_value=100000, value=int(cfg["daily_quota"]))
            clear_key = st.checkbox("Kayıtlı kurum API anahtarını sil (.env anahtarı varsa ona döner)")
            if st.form_submit_button("💾 AI Ayarlarını Kaydet ve Aktif Et", type="primary"):
                repo.update_org_ai_settings(new_key, int(quota), clear_key=clear_key, model_name=sel_model)
                flash("success", "AI ayarları kaydedildi ve anında aktif edildi.", scope="knowledge")
                st.rerun()

        if st.button("🔌 API Bağlantısını Şimdi Test Et", width="stretch"):
            with st.spinner("Gemini API bağlantısı doğrulanıyor..."):
                ok, test_msg = test_gemini_connection(repo)
            flash("success" if ok else "error", test_msg, scope="knowledge")
            st.rerun()

        st.divider()
        st.markdown("#### 🔔 Uzman Kaydı Bildirimi (Webhook)")
        st.caption("Yeni uzman kaydı açıldığında Slack / Teams adresine yalnızca kayıt numarası ve öncelik bildirilir (kişisel veri gönderilmez).")
        with st.form("webhook_form"):
            wh = st.text_input("HTTPS Webhook Adresi (kapatmak için boş bırakın)", value=repo.get_webhook_url(), type="password")
            if st.form_submit_button("Webhook Ayarını Kaydet"):
                ok, msg = validate_webhook_url(wh)
                if not ok:
                    st.error(msg)
                else:
                    repo.set_webhook_url(wh)
                    flash("success", "Webhook ayarı güncellendi.", scope="knowledge")
                    st.rerun()

    with t_audit:
        st.markdown("#### 🧾 Güvenlik ve İşlem Denetim Kayıtları")
        st.caption("Kurum içindeki son 150 giriş, doküman, destek kaydı ve yetki işlemi kronolojik olarak listelenir.")
        logs = repo.get_audit_logs(150)
        st.dataframe(logs, width="stretch", hide_index=True) if logs else st.info("Henüz denetim kaydı yok.")
