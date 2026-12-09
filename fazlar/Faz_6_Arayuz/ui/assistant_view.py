import streamlit as st
from core.security import (
    safe_html,
    escape_markdown,
    validate_uploaded_image_bytes,
    sanitize_and_compress_image,
    apply_solid_redaction,
    image_to_compressed_jpeg_bytes,
)
from repositories.tenant_repo import TenantRepository
from services.ai_service import analyze_incident
from services.notify_service import notify_ticket_created
from ui.common import flash, show_flash

_BADGE = {"Yüksek": "🔴 Yüksek", "Orta": "🟠 Orta", "Düşük": "🟢 Düşük"}


def _clear_result():
    for k in ("current_result", "current_note", "current_img_bytes"):
        st.session_state.pop(k, None)


def render_assistant_tab(user: dict, repo: TenantRepository):
    show_flash()
    st.info(
        "🔒 **KVKK & Görsel Gizlilik:** Görsellerin EXIF verileri otomatik silinir. Kişisel/hassas alanları "
        "analizden önce geri döndürülemez **siyah kutu** ile sansürleyin."
    )

    c_left, c_right = st.columns([1.1, 1.2], gap="large")
    with c_left:
        mode = st.radio(
            "Sorun Bildirim Yöntemi",
            ["🖼️ Ekran Görüntüsü / Fotoğraf + Not", "📝 Sadece Hata Metni / Log"],
            horizontal=True,
        )

        final_img, final_img_bytes = None, None
        if "Ekran Görüntüsü" in mode:
            up_img = st.file_uploader("Hata Görseli (PNG / JPG - Maks. 5MB)", type=["png", "jpg", "jpeg"])
            if up_img is not None:
                raw_bytes = up_img.getvalue()
                valid, msg = validate_uploaded_image_bytes(up_img.name, raw_bytes)
                if not valid:
                    st.error(msg)
                else:
                    try:
                        clean_img = sanitize_and_compress_image(raw_bytes)
                    except Exception:
                        clean_img = None
                        st.error("Görsel işlenemedi. Lütfen farklı bir PNG/JPG deneyin.")
                    if clean_img is not None:
                        with st.expander("⬛ Siyah Kutu Sansürleme (Geri Döndürülemez)", expanded=False):
                            t_pct = st.slider("Üst Şerit Sansürü (%)", 0, 35, 0)
                            b_pct = st.slider("Alt Şerit Sansürü (%)", 0, 35, 0)
                            box_coords = None
                            if st.checkbox("Orta Alanda Özel Dikdörtgen Sansür Ekle"):
                                bx1, bx2 = st.slider("Yatay Konum (%)", 0, 100, (20, 60))
                                by1, by2 = st.slider("Dikey Konum (%)", 0, 100, (30, 50))
                                box_coords = (bx1, by1, bx2, by2)
                        final_img = apply_solid_redaction(clean_img, t_pct, b_pct, box_coords)
                        final_img_bytes = image_to_compressed_jpeg_bytes(final_img)
                        st.image(final_img, caption="Analize Hazır Sansürlenmiş Görsel", use_container_width=True)

        error_note = st.text_area(
            "Hata Mesajı veya Kısa Açıklama",
            placeholder="Örn: VPN bağlanırken Hata 809 uyarısı alıyorum...",
            height=110,
            max_chars=2000,
        )

        if st.button("🚀 Kurum Bilgi Bankasıyla Analiz Et", type="primary", use_container_width=True):
            if final_img is None and not error_note.strip():
                st.warning("Lütfen en az bir görsel yükleyin veya hata metni girin.")
            else:
                with st.spinner("Şifreli kurum bilgi bankası taranıyor..."):
                    st.session_state["current_result"] = analyze_incident(repo, image=final_img, error_text=error_note)
                    st.session_state["current_note"] = error_note
                    st.session_state["current_img_bytes"] = final_img_bytes

    with c_right:
        res = st.session_state.get("current_result")
        if not res:
            st.markdown(
                f"""
                <div class="clean-card">
                    <h4 style="margin-top:0; color:#136F63;">💡 Nasıl Çalışır?</h4>
                    <p>1. Ekran görüntüsü yükleyin (gerekirse sansürleyin) veya hata metnini yapıştırın.</p>
                    <p>2. Sistem yalnızca <b>{safe_html(repo.org_id)}</b> kurumunun şifreli bilgi bankasını tarar.</p>
                    <p>3. Çözülmezse görseliyle birlikte tek tıkla kurum uzmanına aktarılır.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            return

        if res.get("from_cache"):
            st.success("⚡ **Önbellek:** Sıfır token maliyetiyle getirildi.")
        elif res.get("is_fallback"):
            st.warning("ℹ️ Ekstraktif / çevrimdışı mod (YZ çözümü olarak sayılmaz).")
        else:
            st.caption(f"🪙 Kullanılan token: `{int(res.get('tokens_used', 0))}`")

        st.markdown(
            f"""
            <div class="clean-card">
                <h4 style="margin-top:0; color:#136F63;">📋 Değerlendirme Sonucu</h4>
                <p><b>Kategori:</b> {safe_html(res.get('kategori'))} &nbsp;|&nbsp; <b>Öncelik:</b> {safe_html(_BADGE.get(res.get('oncelik'), '🟠 Orta'))}</p>
                <p><b>Referans:</b> <code>{safe_html(res.get('kilavuz_referansi'))}</code></p>
                <p><b>Tespit:</b> {safe_html(res.get('hata_ozeti'))}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if res.get("no_match"):
            st.info("Kılavuzda karşılığı bulunamadı; kaydı doğrudan uzmana aktarmanız önerilir.")

        st.markdown("#### ✅ Önerilen Adımlar")
        steps = [str(s) for s in res.get("cozum_adimlari", [])]
        for idx, step in enumerate(steps, 1):
            st.markdown(f"**{idx}.** {escape_markdown(step)}")

        fb = st.radio("Bu öneri faydalı oldu mu?", ["Seçilmedi", "👍 Faydalı", "👎 Yetersiz"], horizontal=True)
        fb_val = "up" if "Faydalı" in fb else ("down" if "Yetersiz" in fb else "")
        st.divider()
        b1, b2 = st.columns(2)
        sol_str = "\n".join(steps)
        common = dict(
            user_note=st.session_state.get("current_note", ""),
            error_summary=res.get("hata_ozeti", ""),
            category=res.get("kategori", "Süreç"),
            priority=res.get("oncelik", "Orta"),
            guide_ref=res.get("kilavuz_referansi", ""),
            ai_solution=sol_str,
            user_feedback=fb_val,
        )

        with b1:
            if st.button("✅ Sorunum Çözüldü", use_container_width=True):
                # Kullanıcı çözüldü dediyse durum HER ZAMAN 'Çözüldü'; fallback ise KPI'da 'YZ çözümü' sayılmaz.
                repo.add_ticket(**common, resolved_by_ai=0 if res.get("is_fallback") else 1, status="Çözüldü")
                if fb_val == "down" and res.get("cache_key"):
                    repo.delete_cached_response(res["cache_key"])
                _clear_result()
                flash("success", "Vaka kaydedilip kapatıldı. Teşekkürler!")
                st.rerun()
        with b2:
            if st.button("🎫 Çözülmedi, Uzmana Aktar", use_container_width=True):
                t_id = repo.add_ticket(**common, resolved_by_ai=0, status="Açık",
                                       image_bytes=st.session_state.get("current_img_bytes"))
                if fb_val == "down" and res.get("cache_key"):
                    repo.delete_cached_response(res["cache_key"])
                notify_ticket_created(repo.get_webhook_url(), repo.org_id, t_id, common["priority"], common["category"])
                _clear_result()
                flash("warning", f"Destek kaydı oluşturuldu (görsel şifreli eklendi). Kayıt No: #{t_id}")
                st.rerun()
