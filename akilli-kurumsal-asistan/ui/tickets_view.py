import streamlit as st
from core.security import escape_markdown
from repositories.tenant_repo import TenantRepository, STATUSES
from ui.common import badge, empty_state, flash, guide_ref_badge, section_heading, show_flash

PAGE_SIZE = 15
_PRIO_TONE = {"Yüksek": "err", "Orta": "warn", "Düşük": "guide"}
_STATUS_TONE = {"Açık": "warn", "İşlemde": "info", "Çözüldü": "guide"}


def _fmt_ts(ts: str) -> str:
    raw = (ts or "").replace("T", " ").replace("Z", "")
    return f"{raw[:16]} UTC" if len(raw) >= 16 else (raw or "-")


def _short(text: str, limit: int = 60) -> str:
    s = (text or "").strip()
    return s if len(s) <= limit else f"{s[:limit - 1]}…"


def render_tickets_tab(user: dict, repo: TenantRepository):
    show_flash("tickets")
    role = user["role"]
    is_staff = role in ("Uzman", "Yönetici")

    if is_staff:
        section_heading(
            "Uzman Destek Kuyruğu",
            "Acil kayıtlar üstte listelenir. Durum ve uzman atayabilir, kalıcı çözümleri bilgi bankasına önerebilirsiniz.",
        )
    else:
        section_heading(
            "Destek Kayıtlarım",
            "Açtığınız taleplerin durumunu, uzman yanıtlarını ve eklediğiniz görselleri buradan takip edebilirsiniz.",
        )

    all_visible = repo.get_tickets(only_open=False)
    cnt_open = sum(1 for x in all_visible if x["status"] == "Açık")
    cnt_prog = sum(1 for x in all_visible if x["status"] == "İşlemde")
    cnt_done = sum(1 for x in all_visible if x["status"] == "Çözüldü")
    st.markdown(
        f"""
        <div class="stat-grid">
            <div class="stat-card"><div class="stat-label">Toplam Kayıt</div><div class="stat-value">{len(all_visible)}</div></div>
            <div class="stat-card"><div class="stat-label">Açık</div><div class="stat-value">{cnt_open}</div></div>
            <div class="stat-card"><div class="stat-label">İşlemde</div><div class="stat-value">{cnt_prog}</div></div>
            <div class="stat-card"><div class="stat-label">Çözüldü</div><div class="stat-value">{cnt_done}</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not all_visible:
        empty_state(
            "🎫",
            "Henüz Destek Kaydı Yok",
            "Asistan sekmesinde çözülmedi olarak aktarılan veya kapatılan kayıtlar burada görünür.",
        )
        return

    status_options = ["Açık ve İşlemde", "Tümü", *STATUSES]
    f1, f2, f3 = st.columns([1.8, 1.0, 1.2], gap="small")
    f_search = f1.text_input(
        "Ara",
        placeholder="Kayıt no, özet, kullanıcı veya kategori...",
        key="tk_search",
    )
    f_prio = f2.selectbox("Öncelik", ["Tümü", "Yüksek", "Orta", "Düşük"], key="tk_prio")
    f_stat = f3.selectbox(
        "Durum",
        status_options,
        index=0 if is_staff else 1,
        key="tk_stat",
    )

    q = f_search.strip().lower()
    tickets = []
    for t in all_visible:
        if f_stat == "Açık ve İşlemde" and t["status"] == "Çözüldü":
            continue
        if f_stat not in ("Tümü", "Açık ve İşlemde") and t["status"] != f_stat:
            continue
        if f_prio != "Tümü" and t["priority"] != f_prio:
            continue
        if q:
            hay = " ".join([
                f"#{t['id']}",
                str(t.get("error_summary") or ""),
                str(t.get("user_note") or ""),
                str(t.get("created_by") or ""),
                str(t.get("assigned_to") or ""),
                str(t.get("category") or ""),
            ]).lower()
            if q not in hay:
                continue
        tickets.append(t)

    if not tickets:
        empty_state(
            "🔎",
            "Filtreyle Eşleşen Kayıt Yok",
            "Durum filtresini 'Tümü' yapabilir veya arama metnini temizleyebilirsiniz.",
        )
        return

    pages = max(1, -(-len(tickets) // PAGE_SIZE))
    page = st.number_input("Sayfa", min_value=1, max_value=pages, value=1, step=1, key="tk_page") if pages > 1 else 1
    st.caption(f"Gösterilen: {len(tickets)} kayıt · Sayfa {page} / {pages}")

    staff = [""]
    if is_staff:
        staff += [u["username"] for u in repo.list_users() if u["role"] in ("Uzman", "Yönetici") and u["is_active"]]

    for t in tickets[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]:
        with st.container(border=True):
            chip_parts = [
                badge(f"#{t['id']}", "neutral"),
                badge(t["status"], _STATUS_TONE.get(t["status"], "neutral")),
                badge(f"Öncelik: {t['priority']}", _PRIO_TONE.get(t["priority"], "warn")),
                badge(t["category"], "info"),
            ]
            g_ref = (t.get("guide_ref") or "").strip()
            if g_ref:
                chip_parts.append(guide_ref_badge(_short(g_ref, 56)))
            if t.get("user_feedback"):
                fb_txt = "👍 Faydalı" if t["user_feedback"] == "up" else "👎 Yetersiz"
                chip_parts.append(badge(fb_txt, "guide" if t["user_feedback"] == "up" else "err"))

            st.markdown(
                f'<div style="display:flex; flex-wrap:wrap; gap:0.35rem; margin-bottom:0.45rem;">{" ".join(chip_parts)}</div>',
                unsafe_allow_html=True,
            )

            def _render_ticket_body():
                st.markdown(f"**{escape_markdown(t['error_summary'])}**")
                st.caption(
                    f"Bildiren: {escape_markdown(t['created_by'])} · "
                    f"Uzman: {escape_markdown(t['assigned_to'] or 'Atanmadı')} · "
                    f"{_fmt_ts(t.get('created_at', ''))}"
                )
                if t.get("user_note"):
                    st.markdown(f"> *Kullanıcı notu:* {escape_markdown(t['user_note'])}")

            if is_staff:
                c1, c2 = st.columns([2.9, 1.25], gap="medium")
                with c1:
                    _render_ticket_body()
                with c2:
                    cur_status_idx = list(STATUSES).index(t["status"]) if t["status"] in STATUSES else 0
                    new_st = st.selectbox("Durum", list(STATUSES), index=cur_status_idx, key=f"st_{t['id']}")
                    cur_ass = t["assigned_to"] if t["assigned_to"] in staff else ""
                    new_ass = st.selectbox("Atanan Uzman", staff, index=staff.index(cur_ass), key=f"as_{t['id']}")
                    if new_st != t["status"] or new_ass != cur_ass:
                        try:
                            repo.update_ticket(
                                t["id"],
                                new_status=new_st if new_st != t["status"] else None,
                                assigned_to=new_ass if new_ass != cur_ass else None,
                            )
                            flash("success", f"#{t['id']} numaralı kayıt güncellendi.", scope="tickets")
                            st.rerun()
                        except (ValueError, LookupError) as exc:
                            st.error(str(exc))
            else:
                _render_ticket_body()

            ai_sol = (t.get("ai_solution") or "").strip()
            if ai_sol:
                with st.expander("🤖 Asistanın İlk Önerisi", expanded=False):
                    for line in ai_sol.splitlines():
                        if line.strip():
                            st.markdown(f"- {escape_markdown(line.strip())}")

            if t.get("has_image"):
                with st.expander("🖼️ Ekli Ekran Görüntüsü", expanded=False):
                    img = repo.get_ticket_image(t["id"])
                    if img:
                        st.image(img, width="stretch")

            comments = repo.get_ticket_comments(t["id"])
            with st.expander(f"💬 Yorumlar ve Yanıtlar ({len(comments)})", expanded=False):
                if not comments:
                    st.caption("Henüz yorum yazılmadı.")
                for cm in comments:
                    st.markdown(
                        f"**{escape_markdown(cm['author'])}** "
                        f"*({_fmt_ts(cm.get('created_at', ''))})*: {escape_markdown(cm['comment'])}"
                    )
                with st.form(f"cm_form_{t['id']}", clear_on_submit=True):
                    new_cm = st.text_input(
                        "Yeni yorum",
                        key=f"cm_{t['id']}",
                        max_chars=2000,
                        placeholder="Not veya çözüm yanıtı yazın...",
                    )
                    if st.form_submit_button("Yorum Gönder", key=f"cm_btn_{t['id']}") and new_cm.strip():
                        try:
                            repo.add_ticket_comment(t["id"], new_cm)
                            flash("success", f"#{t['id']} kaydına yorum eklendi.", scope="tickets")
                            st.rerun()
                        except (ValueError, LookupError) as exc:
                            st.error(str(exc))

            if is_staff:
                with st.expander("🧠 Çözümü Bilgi Bankasına Öner", expanded=False):
                    st.caption("Öneriniz önce Yönetim → Onay Bekleyen Çözümler listesine düşer.")
                    with st.form(f"prop_form_{t['id']}", clear_on_submit=True):
                        prop = st.text_area(
                            "Kalıcı Çözüm Adımları",
                            key=f"prop_{t['id']}",
                            placeholder="Aynı sorun tekrar yaşandığında uygulanacak net adımları yazın...",
                        )
                        if st.form_submit_button("📤 Onaya Gönder", key=f"prop_btn_{t['id']}") and prop.strip():
                            rule = (
                                f"[UZMAN-COZUMU-#{t['id']}] KATEGORI: {t['category']} | "
                                f"SORUN: {t['error_summary']}\nCOZUM: {prop.strip()}"
                            )
                            try:
                                repo.propose_knowledge_from_ticket(t["id"], rule)
                                st.success("Öneri eklendi. Onaylamak için: Yönetim → Onay Bekleyen Çözümler.")
                            except (ValueError, LookupError) as exc:
                                st.error(str(exc))
