import pandas as pd
import plotly.express as px
import streamlit as st
from core.security import escape_markdown
from repositories.tenant_repo import TenantRepository


def render_analytics_tab(user: dict, repo: TenantRepository):
    st.subheader("📊 Kurumsal Performans ve Token Raporu")
    stats = repo.get_kpi_stats()
    if stats["total"] == 0 and stats["total_ai_calls"] == 0:
        st.info("Henüz analiz edilecek veri yok.")
        return

    m = st.columns(4)
    m[0].metric("Toplam Vaka", stats["total"])
    m[1].metric("YZ ile Çözülen", f"%{stats['ai_rate']}", f"{stats['ai_resolved']} vaka")
    m[2].metric("Açık / İşlemde", stats["open_tickets"])
    m[3].metric("Ort. Çözüm Süresi", f"{stats['avg_resolution_min']} dk")
    m2 = st.columns(4)
    m2[0].metric("Toplam Token", f"{stats['total_tokens']:,}")
    m2[1].metric("Önbellek Oranı", f"%{stats['cache_hit_rate']}", f"{stats['cache_hits']} istek")
    m2[2].metric("Ort. Token / API Çağrısı", stats["avg_tokens_per_api_call"])
    m2[3].metric("Geri Bildirim", f"👍 {stats['feedback_up']} / 👎 {stats['feedback_down']}")

    c1, c2 = st.columns(2)
    with c1:
        if stats["category_counts"]:
            fig = px.pie(pd.DataFrame(stats["category_counts"]), values="count", names="category", hole=0.45,
                         title="Kategori Dağılımı", color_discrete_sequence=px.colors.qualitative.Safe)
            st.plotly_chart(fig, use_container_width=True)
    with c2:
        if stats["daily_trend"]:
            fig2 = px.bar(pd.DataFrame(stats["daily_trend"]), x="day", y="count", title="Günlük Vaka Trendi",
                          color_discrete_sequence=["#136F63"])
            st.plotly_chart(fig2, use_container_width=True)

    if stats["top_guides"]:
        st.markdown("#### 🔁 En Sık Başvurulan Kılavuz Maddeleri")
        for ref, cnt in stats["top_guides"]:
            st.markdown(f"- `{escape_markdown(ref)}` — {cnt} vaka")

    tickets = repo.get_tickets(limit=5000)
    if tickets:
        csv = pd.DataFrame([
            {"id": t["id"], "olusturma_utc": t["created_at"], "kategori": t["category"], "oncelik": t["priority"],
             "durum": t["status"], "atanan": t["assigned_to"], "yz_cozumu": t["resolved_by_ai"], "geri_bildirim": t["user_feedback"]}
            for t in tickets
        ]).to_csv(index=False).encode("utf-8-sig")
        st.download_button("⬇️ Vaka Özetini CSV İndir (kişisel içerik hariç)", csv, "vaka_ozeti.csv", "text/csv")
