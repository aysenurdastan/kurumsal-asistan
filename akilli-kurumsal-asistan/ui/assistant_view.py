from functools import partial
import hashlib
import logging
import streamlit as st
from core.security import (
    safe_html,
    escape_markdown,
    validate_uploaded_image_bytes,
    sanitize_and_compress_image,
    apply_solid_redaction,
    apply_ai_box_redaction,
    apply_pen_strokes_redaction,
    image_to_compressed_jpeg_bytes,
)
from repositories.tenant_repo import TenantRepository
from services.ai_service import analyze_incident, detect_sensitive_boxes
from services.notify_service import notify_ticket_created
from ui.common import (
    badge,
    empty_state,
    flash,
    guide_ref_badge,
    section_heading,
    show_flash,
)
from ui.theme import is_dark_mode

logger = logging.getLogger("kurumsal_asistan.assistant_ui")

_PRIO_TONE = {"Yüksek": "err", "Orta": "warn", "Düşük": "guide"}
_PRIO_LABEL = {"Yüksek": "● Yüksek Öncelik", "Orta": "● Orta Öncelik", "Düşük": "● Düşük Öncelik"}


def _clear_image_redaction_state():
    for k in (
        "asst_img_hash",
        "asst_ai_boxes",
        "asst_pen_strokes",
        "asst_redacted_img",
        "asst_redacted_img_bytes",
        "asst_ai_redact_msg",
    ):
        st.session_state.pop(k, None)


def _clear_result():
    for k in ("current_result", "current_note", "current_img_bytes", "asst_fb"):
        st.session_state.pop(k, None)


def _sync_canvas_strokes(canvas_key: str):
    comp_val = st.session_state.get(canvas_key)
    if isinstance(comp_val, dict) and isinstance(comp_val.get("strokes"), list):
        st.session_state["asst_pen_strokes"] = comp_val["strokes"]


def _compose_redacted_image(clean_img, ai_boxes, t_pct: int, b_pct: int, box_coords, pen_strokes):
    """AI kutuları + manuel şerit/dikdörtgen + kalem çizimlerini tek görsel üzerinde kalıcı birleştirir."""
    stage_img, _ = apply_ai_box_redaction(clean_img, ai_boxes, padding_px=6)
    stage_img = apply_solid_redaction(stage_img, t_pct, b_pct, box_coords)
    final_img = apply_pen_strokes_redaction(stage_img, pen_strokes)
    return stage_img, final_img


def _clean_summary(text: str) -> str:
    return (text or "").strip().replace(").).", ").").replace("..)", ".)")


def render_assistant_tab(user: dict, repo: TenantRepository):
    show_flash("assistant")

    c_left, c_right = st.columns([1.05, 1.2], gap="large")
    with c_left:
        with st.container(border=True):
            section_heading(
                "Sorun Bildirimi",
                "Hata ekran görüntüsü yükleyin veya yaşadığınız sorunu kısaca yazın.",
            )
            mode = st.radio(
                "Bildirim Türü",
                ["🖼️ Ekran Görüntüsü + Not", "📝 Sadece Hata Metni / Log"],
                horizontal=True,
                key="asst_mode",
            )

            final_img, final_img_bytes = None, None
            if "Ekran" in mode:
                up_img = st.file_uploader(
                    "Hata Görseli (PNG / JPG · Maks. 5 MB)",
                    type=["png", "jpg", "jpeg"],
                    key="asst_img_up",
                )
                st.caption("🔒 Yüklenen görsellerin gizli EXIF meta verileri otomatik temizlenir.")
                if up_img is None:
                    _clear_image_redaction_state()
                else:
                    raw_bytes = up_img.getvalue()
                    valid, msg = validate_uploaded_image_bytes(up_img.name, raw_bytes)
                    if not valid:
                        _clear_image_redaction_state()
                        st.error(msg)
                    else:
                        try:
                            clean_img = sanitize_and_compress_image(raw_bytes)
                        except Exception:
                            clean_img = None
                            _clear_image_redaction_state()
                            st.error("Görsel işlenemedi. Lütfen farklı bir PNG/JPG dosyası deneyin.")
                        if clean_img is not None:
                            img_hash = hashlib.sha256(raw_bytes).hexdigest()[:16]
                            if st.session_state.get("asst_img_hash") != img_hash:
                                st.session_state["asst_img_hash"] = img_hash
                                st.session_state["asst_ai_boxes"] = []
                                st.session_state["asst_pen_strokes"] = []
                                st.session_state.pop("asst_ai_redact_msg", None)
                                st.session_state["asst_reset_seq"] = int(st.session_state.get("asst_reset_seq", 0)) + 1

                            btn_ai_col, btn_rst_col = st.columns([1.55, 1.0], gap="small")
                            with btn_ai_col:
                                ai_redact_clicked = st.button(
                                    "✨ Hassas Bilgileri Otomatik Gizle (AI)",
                                    width="stretch",
                                    key="asst_ai_redact",
                                )
                            with btn_rst_col:
                                clear_redact_clicked = st.button(
                                    "🔄 Orijinale Dön / Temizle",
                                    width="stretch",
                                    key="asst_clear_redact",
                                )

                            if clear_redact_clicked:
                                st.session_state["asst_ai_boxes"] = []
                                st.session_state["asst_pen_strokes"] = []
                                st.session_state["asst_top"] = 0
                                st.session_state["asst_bot"] = 0
                                st.session_state["asst_rect_chk"] = False
                                st.session_state.pop("asst_ai_redact_msg", None)
                                st.session_state["asst_reset_seq"] = int(st.session_state.get("asst_reset_seq", 0)) + 1
                                st.rerun()

                            if ai_redact_clicked:
                                cur_top = int(st.session_state.get("asst_top", 0) or 0)
                                cur_bot = int(st.session_state.get("asst_bot", 0) or 0)
                                cur_box = None
                                if st.session_state.get("asst_rect_chk"):
                                    bx = st.session_state.get("asst_bx", (20, 60))
                                    by = st.session_state.get("asst_by", (30, 50))
                                    cur_box = (bx[0], by[0], bx[1], by[1])
                                _, pre_ai_img = _compose_redacted_image(
                                    clean_img,
                                    st.session_state.get("asst_ai_boxes", []),
                                    cur_top,
                                    cur_bot,
                                    cur_box,
                                    st.session_state.get("asst_pen_strokes", []),
                                )
                                with st.spinner("Görseldeki hassas bilgiler tespit edilip gizleniyor..."):
                                    ai_res = detect_sensitive_boxes(repo, pre_ai_img)
                                if not ai_res.get("ok"):
                                    st.session_state["asst_ai_redact_msg"] = (
                                        "warning",
                                        str(ai_res.get("message") or "Otomatik gizleme şu an kullanılamıyor."),
                                    )
                                else:
                                    found_boxes = ai_res.get("boxes") or []
                                    if not found_boxes:
                                        st.session_state["asst_ai_redact_msg"] = (
                                            "info",
                                            "Görselde hassas bilgi tespit edilemedi.",
                                        )
                                    else:
                                        existing_boxes = list(st.session_state.get("asst_ai_boxes", []))
                                        existing_boxes.extend(found_boxes)
                                        st.session_state["asst_ai_boxes"] = existing_boxes
                                        st.session_state["asst_ai_redact_msg"] = (
                                            "success",
                                            f"✨ {len(found_boxes)} hassas bilgi alanı otomatik tespit edilip siyah kutuyla gizlendi.",
                                        )

                            redact_notice = st.session_state.get("asst_ai_redact_msg")
                            if isinstance(redact_notice, tuple) and len(redact_notice) == 2:
                                level, txt = redact_notice
                                if level == "success":
                                    st.success(txt)
                                elif level == "info":
                                    st.info(txt)
                                else:
                                    st.warning(txt)

                            pen_thickness = st.radio(
                                "🖊️ Siyah Kalem Kalınlığı (Görsel üzerinde fareyle çizerek gizleyin)",
                                ["İnce", "Orta", "Kalın"],
                                index=1,
                                horizontal=True,
                                key="asst_pen_size",
                            )

                            # Kalem tuvali uyumluluk kontrolü: herhangi bir sorun varsa otomatik manuel kutuya düş
                            canvas_supported = True
                            try:
                                from ui.redaction_canvas import render_black_pen_canvas
                            except Exception as exc:  # noqa: BLE001
                                logger.warning("Kalem bileşeni yüklenemedi, manuel kutuya düşülüyor: %s", exc)
                                canvas_supported = False
                                render_black_pen_canvas = None  # type: ignore[assignment]

                            with st.expander(
                                "⬛ KVKK Siyah Kutu Sansürleme (Geri Döndürülemez)",
                                expanded=not canvas_supported,
                            ):
                                st.caption("İsim, TC kimlik, e-posta veya IP bilgilerini analizden önce kalıcı olarak kapatın.")
                                t_pct = st.slider("Üst Şerit (%)", 0, 35, 0, key="asst_top")
                                b_pct = st.slider("Alt Şerit (%)", 0, 35, 0, key="asst_bot")
                                box_coords = None
                                if st.checkbox("Özel Dikdörtgen Sansür Alanı Kapat", key="asst_rect_chk"):
                                    bx1, bx2 = st.slider("Yatay Konum (%)", 0, 100, (20, 60), key="asst_bx")
                                    by1, by2 = st.slider("Dikey Konum (%)", 0, 100, (30, 50), key="asst_by")
                                    box_coords = (bx1, by1, bx2, by2)

                            ai_boxes = list(st.session_state.get("asst_ai_boxes", []))
                            pen_strokes = list(st.session_state.get("asst_pen_strokes", []))
                            stage_img, _ = _compose_redacted_image(
                                clean_img, ai_boxes, t_pct, b_pct, box_coords, []
                            )

                            reset_seq = int(st.session_state.get("asst_reset_seq", 0))
                            canvas_key = f"asst_pen_canvas_{img_hash}_{reset_seq}"
                            sync_token = f"{img_hash}:{reset_seq}"
                            has_any_redaction = bool(ai_boxes or pen_strokes or t_pct or b_pct or box_coords)
                            redacted_note = " · Sansür uygulandı" if has_any_redaction else ""
                            preview_caption = (
                                f"Analize hazır önizleme (EXIF temizlendi{redacted_note}) — "
                                "Fareyle siyah kalemle çizebilirsiniz"
                            )

                            canvas_rendered = False
                            if canvas_supported and render_black_pen_canvas is not None:
                                try:
                                    canvas_rendered, updated_strokes = render_black_pen_canvas(
                                        stage_img,
                                        initial_strokes=pen_strokes,
                                        thickness_label=pen_thickness,
                                        dark_mode=is_dark_mode(),
                                        sync_token=sync_token,
                                        caption=preview_caption,
                                        key=canvas_key,
                                        on_change_callback=partial(_sync_canvas_strokes, canvas_key),
                                    )
                                    if canvas_rendered and isinstance(updated_strokes, list):
                                        pen_strokes = updated_strokes
                                        st.session_state["asst_pen_strokes"] = pen_strokes
                                except Exception as exc:  # noqa: BLE001
                                    logger.warning("Kalem tuvali çalışma hatası, manuel moda düşülüyor: %s", exc)
                                    canvas_rendered = False

                            _, final_img = _compose_redacted_image(
                                clean_img, ai_boxes, t_pct, b_pct, box_coords, pen_strokes
                            )
                            final_img_bytes = image_to_compressed_jpeg_bytes(final_img)
                            st.session_state["asst_redacted_img"] = final_img
                            st.session_state["asst_redacted_img_bytes"] = final_img_bytes

                            if not canvas_rendered:
                                st.caption("ℹ️ Kalem tuvali bu ortamda devre dışı; yukarıdaki manuel siyah kutu kontrolleri aktiftir.")
                                st.image(
                                    final_img,
                                    caption=f"Analize hazır önizleme (EXIF temizlendi{redacted_note})",
                                    alt="Analize hazır sansürlenmiş hata ekran görüntüsü",
                                    width="stretch",
                                )

            error_note = st.text_area(
                "Hata Mesajı veya Açıklama",
                placeholder="Örn: VPN bağlanırken Hata 809 alıyorum veya Teams toplantısında mikrofonum görünmüyor...",
                height=115,
                max_chars=2000,
                key="asst_note",
            )

            if st.button("🔍 Sorunu Analiz Et", type="primary", width="stretch", key="asst_analyze"):
                send_img = st.session_state.get("asst_redacted_img") if final_img is not None else None
                send_bytes = st.session_state.get("asst_redacted_img_bytes") if final_img_bytes is not None else None
                if send_img is None:
                    send_img = final_img
                if send_bytes is None:
                    send_bytes = final_img_bytes
                if send_img is None and not error_note.strip():
                    st.warning("Lütfen en az bir görsel yükleyin veya hata metni girin.")
                else:
                    with st.spinner("Kılavuzlar taranıyor ve analiz ediliyor..."):
                        st.session_state["current_result"] = analyze_incident(
                            repo, image=send_img, error_text=error_note
                        )
                        st.session_state["current_note"] = error_note
                        st.session_state["current_img_bytes"] = send_bytes
                        st.session_state.pop("asst_fb", None)

    with c_right:
        res = st.session_state.get("current_result")
        if not res:
            empty_state(
                "🤖",
                "Nasıl Çalışır?",
                f"Önce {repo.org_id} kurum kılavuzları taranır. Eşleşme yoksa genel BT bilgisiyle şeffaf etiketli öneri sunulur; çözülmezse tek tıkla uzmana aktarabilirsiniz.",
            )
            st.markdown(
                """
                <div class="clean-card" style="margin-top:0.75rem;">
                    <div class="guide-list">
                        <div class="guide-item"><b>📘 Kurum Kılavuzu:</b> Şirket içi onaylı prosedür varsa çözüm yalnızca o dokümandan üretilir.</div>
                        <div class="guide-item"><b>✨ Genel YZ Önerisi:</b> Kılavuzda karşılığı olmayan sorunlar ayrı renkle etiketlenir ve güvenli adımlar verilir.</div>
                        <div class="guide-item"><b>🎫 Uzmana Aktarım:</b> Çözülmezse sansürlü görsel şifreli eklenerek destek kuyruğuna iletilir.</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            return

        ref_text = str(res.get("kilavuz_referansi") or "")
        is_fallback = bool(res.get("is_fallback"))
        no_match = bool(res.get("no_match"))
        from_cache = bool(res.get("from_cache"))
        is_general_ai = (not is_fallback) and (
            "genel yapay zeka" in ref_text.lower() or "kılavuzunda yok" in ref_text.lower()
        )

        # Üst başlık + tek tıkla temizleme
        h_left, h_right = st.columns([3.2, 1.0], vertical_alignment="center")
        with h_left:
            st.markdown("### Analiz Sonucu")
        with h_right:
            if st.button("✕ Yeni Sorgu", key="asst_reset", width="stretch"):
                _clear_result()
                st.rerun()

        # Durum şeridi (çelişkisiz tek bildirim)
        if from_cache:
            st.success("⚡ **Önbellekten getirildi** — Daha önce çözülen benzer sorgu (0 token).")
        elif is_fallback and no_match:
            st.error("Yapay zeka servisine şu an ulaşılamadı ve kılavuzlarda doğrudan eşleşme bulunamadı. Aşağıdan uzman kaydı açabilirsiniz.")
        elif is_fallback:
            st.warning("Yapay zeka servisi geçici olarak kullanılamıyor; bilgi bankasındaki en yakın kayıt gösteriliyor.")
        elif is_general_ai:
            st.info(
                f"Kurum kılavuzunda eşleşme bulunamadı; genel BT bilgisiyle öneri üretildi (Token: {int(res.get('tokens_used', 0))})."
            )
        else:
            st.caption(f"📘 Kurum kılavuzuyla analiz tamamlandı · Kullanılan token: {int(res.get('tokens_used', 0))}")

        # Rozetler + özet + çözüm adımları tek kompakt kartta
        cat = str(res.get("kategori") or "Süreç")
        prio = str(res.get("oncelik") or "Orta")
        summary = _clean_summary(str(res.get("hata_ozeti") or ""))
        steps = [str(s).strip() for s in res.get("cozum_adimlari", []) if str(s).strip()]

        badges_html = " ".join([
            badge(cat, "info"),
            badge(_PRIO_LABEL.get(prio, prio), _PRIO_TONE.get(prio, "warn")),
            guide_ref_badge(ref_text, is_fallback=is_fallback, no_match=no_match),
        ])
        if steps:
            items_html = "".join(f"<li>{safe_html(step)}</li>" for step in steps)
            steps_block = f'<ol style="margin:0.35rem 0 0 0; padding-left:1.25rem;">{items_html}</ol>'
        else:
            steps_block = "<p style='margin:0.25rem 0 0 0;'>Çözüm adımı üretilemedi; lütfen uzmana aktarın.</p>"

        st.markdown(
            f"""
            <div class="clean-card">
                <div style="display:flex; flex-wrap:wrap; gap:0.4rem; margin-bottom:0.65rem;">{badges_html}</div>
                <p style="margin:0 0 0.7rem 0;"><b>Özet:</b> {safe_html(summary)}</p>
                <div style="border-top:1px solid rgba(148,163,184,0.28); padding-top:0.65rem;">
                    <div style="font-weight:700; font-size:0.9rem; margin-bottom:0.2rem;">Önerilen Çözüm Adımları</div>
                    {steps_block}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        fb = st.radio(
            "Bu öneri faydalı oldu mu?",
            ["Seçilmedi", "👍 Faydalı", "👎 Yetersiz"],
            horizontal=True,
            key="asst_fb",
        )
        fb_val = "up" if "Faydalı" in fb else ("down" if "Yetersiz" in fb else "")

        b1, b2 = st.columns(2, gap="small")
        sol_str = "\n".join(steps)
        common = dict(
            user_note=st.session_state.get("current_note", ""),
            error_summary=summary,
            category=cat,
            priority=prio,
            guide_ref=ref_text,
            ai_solution=sol_str,
            user_feedback=fb_val,
        )

        with b1:
            if st.button("✅ Sorunum Çözüldü", type="primary", width="stretch", key="asst_solved"):
                repo.add_ticket(**common, resolved_by_ai=0 if is_fallback else 1, status="Çözüldü")
                if fb_val == "down" and res.get("cache_key"):
                    repo.delete_cached_response(res["cache_key"])
                _clear_result()
                flash("success", "Kayıt çözüldü olarak kaydedildi. Teşekkürler!", scope="assistant")
                st.rerun()
        with b2:
            if st.button("🎫 Çözülmedi, Uzmana Aktar", width="stretch", key="asst_escalate"):
                img_bytes = st.session_state.get("current_img_bytes")
                t_id = repo.add_ticket(**common, resolved_by_ai=0, status="Açık", image_bytes=img_bytes)
                if fb_val == "down" and res.get("cache_key"):
                    repo.delete_cached_response(res["cache_key"])
                notify_ticket_created(repo.get_webhook_url(), repo.org_id, t_id, common["priority"], common["category"])
                _clear_result()
                img_note = " (sansürlü görsel şifreli eklendi)" if img_bytes else ""
                flash("warning", f"Uzman destek kaydı açıldı{img_note}. Kayıt No: #{t_id}", scope="assistant")
                st.rerun()
                