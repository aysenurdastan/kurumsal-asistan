import streamlit as st
from repositories.tenant_repo import TenantRepository, ROLES
from core.security import validate_uploaded_doc_bytes, escape_markdown
from services.rag_service import extract_text_from_doc_bytes, smart_chunk_document
from services.notify_service import validate_webhook_url
from ui.common import flash, show_flash


def render_knowledge_tab(user: dict, repo: TenantRepository):
    show_flash()
    st.subheader("⚙️ Kurum Yönetimi ve Bilgi Bankası")
    t_docs, t_pending, t_staff, t_ai, t_audit = st.tabs(
        ["📚 Kurumsal Dokümanlar", "🧠 Onay Bekleyen Çözümler", "👥 Personel", "🤖 AI ve Bildirim Ayarları", "🧾 Denetim Kayıtları"]
    )

    with t_docs:
        st.caption("Aynı dosya adıyla yeniden yükleme, eski sürümün bloklarını **değiştirir** (bayat bilgi kalmaz).")
        files = st.file_uploader("PDF, DOCX, TXT veya MD yükleyin", type=["pdf", "docx", "txt", "md"], accept_multiple_files=True)
        if st.button("📥 Şifrele ve Bilgi Bankasına Aktar", type="primary") and files:
            with st.spinner("İşleniyor, parçalanıyor ve şifreleniyor..."):
                for f in files:
                    raw = f.getvalue()
                    ok, msg = validate_uploaded_doc_bytes(f.name, raw)
                    if not ok:
                        st.error(f"❌ {f.name}: {msg}")
                        continue
                    text, warn = extract_text_from_doc_bytes(f.name, raw)
                    if warn:
                        st.warning(f"⚠️ {f.name}: {warn}")
                    if not text.strip():
                        continue
                    count = repo.add_knowledge_chunks(f.name, smart_chunk_document(text))
                    st.success(f"✅ {f.name}: {count} yeni blok eklendi.") if count else st.info(f"ℹ️ {f.name}: yeni blok yok (zaten kayıtlı olabilir).")
        sources = repo.get_sources_summary()
        if sources:
            st.markdown("#### Kayıtlı Kaynaklar")
            for s in sources:
                c1, c2 = st.columns([4, 1])
                c1.markdown(f"📄 **{escape_markdown(s['source_name'])}** — v{s['version']} • {s['chunk_count']} blok • {s['last_updated']}")
                if c2.button("🗑️ Sil", key=f"del_src_{s['source_name']}"):
                    n = repo.delete_knowledge_source(s["source_name"])
                    flash("success", f"{s['source_name']}: {n} blok silindi.")
                    st.rerun()
        else:
            st.info("Henüz doküman yüklenmedi.")

    with t_pending:
        pend = repo.list_pending_knowledge()
        if not pend:
            st.info("Onay bekleyen öneri yok.")
        for p in pend:
            with st.container(border=True):
                st.caption(f"Öneren: {p['proposed_by']} • Ticket #{p['ticket_id']}")
                st.code(p["content"], language=None)
                a, b = st.columns(2)
                if a.button("✅ Onayla", key=f"ap_{p['id']}"):
                    repo.review_pending_knowledge(p["id"], True)
                    st.rerun()
                if b.button("❌ Reddet", key=f"rj_{p['id']}"):
                    repo.review_pending_knowledge(p["id"], False)
                    st.rerun()

    with t_staff:
        users = repo.list_users()
        st.dataframe(
            [{"Kullanıcı": u["username"], "Ad Soyad": u["full_name"], "Rol": u["role"],
              "Aktif": bool(u["is_active"]), "Kilitli": bool(u["is_locked"]), "Parola değişimi bekliyor": bool(u["must_change_password"])}
             for u in users],
            use_container_width=True, hide_index=True,
        )
        with st.form("add_user_form", clear_on_submit=True):
            st.markdown("**➕ Yeni Personel**")
            c1, c2 = st.columns(2)
            nu = c1.text_input("Kullanıcı Adı")
            nf = c2.text_input("Ad Soyad")
            nr = c1.selectbox("Rol", list(ROLES))
            npw = c2.text_input("Geçici Parola", type="password")
            if st.form_submit_button("Personeli Ekle"):
                ok, msg = repo.create_user(nu, nf, nr, npw)
                (st.success if ok else st.error)(msg)

        st.markdown("**🛠️ Mevcut Personeli Yönet**")
        names = [u["username"] for u in users]
        target = st.selectbox("Kullanıcı seç", names) if names else None
        if target:
            cur = next(u for u in users if u["username"] == target)
            m1, m2, m3 = st.columns(3)
            new_role = m1.selectbox("Rol", list(ROLES), index=list(ROLES).index(cur["role"]), key="mng_role")
            new_active = m2.checkbox("Hesap aktif", value=bool(cur["is_active"]), key="mng_active")
            if m3.button("Kaydet", key="mng_save"):
                try:
                    repo.update_user_status_or_role(target, new_role=new_role, is_active=int(new_active))
                    flash("success", "Kullanıcı güncellendi.")
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
            r1, r2, r3 = st.columns(3)
            if r1.button("🔓 Kilidi Aç", key="mng_unlock"):
                repo.unlock_user(target)
                flash("success", "Kilit açıldı.")
                st.rerun()
            tmp = r2.text_input("Yeni geçici parola", type="password", key="mng_tmp")
            if r3.button("🔑 Parolayı Sıfırla", key="mng_reset"):
                ok, msg = repo.admin_reset_password(target, tmp)
                (st.success if ok else st.error)(msg)
            with st.expander("🗑️ KVKK: Kullanıcıyı Sil ve Verilerini Anonimleştir"):
                st.caption("Hesap silinir; kayıtlardaki not, görsel ve metinler temizlenir, KPI sayıları korunur.")
                if st.checkbox(f"{target} kullanıcısının silinmesini onaylıyorum", key="mng_del_ok") and st.button("Kalıcı Olarak Sil", key="mng_del"):
                    try:
                        repo.delete_user_data_kvkk(target)
                        if target == user["username"]:
                            st.session_state.clear()
                        else:
                            flash("success", "Kullanıcı silindi ve veriler anonimleştirildi.")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))

    with t_ai:
        cfg = repo.get_org_ai_settings()
        st.caption("Kurumunuz kendi Gemini API anahtarını tanımlayabilir; boş bırakılırsa platform anahtarı (varsa) kullanılır.")
        st.markdown(f"Kayıtlı anahtar: **{cfg['api_key_hint'] or 'Tanımlı değil'}**")
        with st.form("org_ai_form"):
            new_key = st.text_input("Yeni Gemini API Anahtarı (boş = değiştirme)", type="password")
            clear_key = st.checkbox("Kayıtlı anahtarı sil")
            quota = st.number_input("Günlük AI İstek Kotası", min_value=1, max_value=100000, value=int(cfg["daily_quota"]))
            if st.form_submit_button("Ayarları Kaydet"):
                repo.update_org_ai_settings(new_key, int(quota), clear_key=clear_key)
                st.success("Ayarlar güncellendi.")
        st.caption(f"Bugünkü istek sayısı: {repo.get_today_request_count()} / {cfg['daily_quota']}")
        st.divider()
        st.markdown("**🔔 Yeni uzman kaydı bildirimi (Slack/Teams/genel webhook)**")
        st.caption("Yalnızca https ve herkese açık adresler kabul edilir. Bildirimde kayıt no, kategori ve öncelik bulunur; kayıt içeriği gönderilmez.")
        with st.form("webhook_form"):
            wh = st.text_input("Webhook URL (boş = kapalı)", value=repo.get_webhook_url(), type="password")
            if st.form_submit_button("Webhook'u Kaydet"):
                ok, msg = validate_webhook_url(wh)
                if not ok:
                    st.error(msg)
                else:
                    repo.set_webhook_url(wh)
                    st.success("Webhook ayarı güncellendi.")

    with t_audit:
        logs = repo.get_audit_logs(150)
        st.dataframe(logs, use_container_width=True, hide_index=True) if logs else st.info("Kayıt yok.")
