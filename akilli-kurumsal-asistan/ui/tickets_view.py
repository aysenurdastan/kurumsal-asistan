import streamlit as st
from core.security import escape_markdown
from repositories.tenant_repo import TenantRepository, STATUSES

PAGE_SIZE = 15
_BADGE = {"Yüksek": "🔴 Yüksek", "Orta": "🟠 Orta", "Düşük": "🟢 Düşük"}


def render_tickets_tab(user: dict, repo: TenantRepository):
    role = user["role"]
    is_staff = role in ("Uzman", "Yönetici")
    if is_staff:
        st.subheader("🛠️ Kurum İçi Uzman Destek Kuyruğu")
    else:
        st.subheader("🎫 Kendi Destek Kayıtlarım")
        st.caption("Güvenlik politikası gereği yalnızca kendi oluşturduğunuz kayıtları görürsünüz.")

    f1, f2, f3 = st.columns(3)
    f_prio = f1.selectbox("Öncelik", ["Tümü", "Yüksek", "Orta", "Düşük"])
    f_stat = f2.selectbox("Durum", ["Tümü", *STATUSES])
    only_open = f3.checkbox("Yalnızca açık / işlemdeki kayıtlar", value=is_staff)

    tickets = [
        t for t in repo.get_tickets(only_open=only_open)
        if (f_prio == "Tümü" or t["priority"] == f_prio) and (f_stat == "Tümü" or t["status"] == f_stat)
    ]
    if not tickets:
        st.info("Görüntülenecek destek kaydı bulunmuyor.")
        return

    pages = max(1, -(-len(tickets) // PAGE_SIZE))
    page = st.number_input("Sayfa", min_value=1, max_value=pages, value=1, step=1) if pages > 1 else 1
    st.caption(f"{len(tickets)} kayıt • sayfa {page}/{pages}")

    staff = [""]
    if is_staff:
        staff += [u["username"] for u in repo.list_users() if u["role"] in ("Uzman", "Yönetici") and u["is_active"]]

    for t in tickets[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]:
        with st.container(border=True):
            c1, c2, c3 = st.columns([2.8, 1.2, 1.5])
            with c1:
                st.markdown(f"**#{t['id']} — {escape_markdown(t['error_summary'])}**")
                st.caption(
                    f"Bildiren: {t['created_by']} | Atanan: {t['assigned_to'] or 'Atanmadı'} | "
                    f"Kategori: {t['category']} | UTC: {t['created_at']}"
                )
                if t["user_note"]:
                    st.markdown(f"> *Kullanıcı notu:* {escape_markdown(t['user_note'])}")
            with c2:
                st.markdown(f"**Öncelik:** {_BADGE.get(t['priority'], t['priority'])}")
                st.markdown(f"**Durum:** `{t['status']}`")
                if t["user_feedback"]:
                    st.caption(f"Geri bildirim: {'👍' if t['user_feedback'] == 'up' else '👎'}")
            with c3:
                if is_staff:
                    new_st = st.selectbox("Durum", list(STATUSES), index=list(STATUSES).index(t["status"]), key=f"st_{t['id']}")
                    cur_ass = t["assigned_to"] if t["assigned_to"] in staff else ""
                    new_ass = st.selectbox("Atanan", staff, index=staff.index(cur_ass), key=f"as_{t['id']}")
                    if new_st != t["status"] or new_ass != cur_ass:
                        try:
                            repo.update_ticket(
                                t["id"],
                                new_status=new_st if new_st != t["status"] else None,
                                assigned_to=new_ass if new_ass != cur_ass else None,
                            )
                            st.rerun()
                        except (ValueError, LookupError) as exc:
                            st.error(str(exc))

            if t["has_image"]:
                with st.expander("🖼️ Ekli şifreli ekran görüntüsü"):
                    img = repo.get_ticket_image(t["id"])
                    if img:
                        st.image(img, use_container_width=True)

            with st.expander("💬 Yorumlar ve işlem geçmişi"):
                for cm in repo.get_ticket_comments(t["id"]):
                    st.markdown(f"**{escape_markdown(cm['author'])}** *(UTC {cm['created_at']})*: {escape_markdown(cm['comment'])}")
                new_cm = st.text_input("Yeni yorum", key=f"cm_{t['id']}", max_chars=2000)
                if st.button("Yorum Gönder", key=f"btn_cm_{t['id']}") and new_cm.strip():
                    try:
                        repo.add_ticket_comment(t["id"], new_cm)
                        st.rerun()
                    except (ValueError, LookupError) as exc:
                        st.error(str(exc))

            if is_staff:
                with st.expander("🧠 Çözümü yönetici onayına gönder (bilgi bankası önerisi)"):
                    prop = st.text_area("Kalıcı çözüm adımları", key=f"prop_{t['id']}", placeholder="Bu sorun nasıl çözüldü?")
                    if st.button("Onaya Gönder", key=f"btn_prop_{t['id']}") and prop.strip():
                        rule = f"[UZMAN-COZUMU-#{t['id']}] KATEGORI: {t['category']} | SORUN: {t['error_summary']}\nCOZUM: {prop.strip()}"
                        try:
                            repo.propose_knowledge_from_ticket(t["id"], rule)
                            st.success("Çözüm önerisi yönetici onay kuyruğuna iletildi.")
                        except (ValueError, LookupError) as exc:
                            st.error(str(exc))
