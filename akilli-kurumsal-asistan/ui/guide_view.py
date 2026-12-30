"""Rol bazlı adım adım kullanım kılavuzu sekmesi (Çalışan, Uzman, Yönetici)."""
import streamlit as st

from core.security import safe_html
from repositories.tenant_repo import TenantRepository
from ui.common import badge, section_heading

_ROLE_STEPS: dict[str, list[tuple[str, str]]] = {
    "Çalışan": [
        (
            "1. Sorunu veya Ekran Görüntüsünü Girin (🤖 Asistan)",
            "Açılış ekranındaki Asistan sekmesinde karşılaştığınız arızanın ekran görüntüsünü (PNG/JPG) yükleyin ve/veya "
            "hata mesajını metin alanına yazın.",
        ),
        (
            "2. KVKK Siyah Kutu Sansürleme Uygulayın",
            "Görseldeki EXIF meta verileri otomatik temizlenir. Ekranda ad, e-posta, T.C. kimlik veya müşteri verisi varsa "
            "üst/alt şerit ve özel dikdörtgen siyah kutu sansürleme araçlarıyla geri döndürülemez biçimde kapatın.",
        ),
        (
            "3. Kılavuz Destekli Yapay Zekâ Analizi Başlatın",
            "\"Sorunu Analiz Et\" butonuna tıklayın. Sistem önce kurumunuzun şifreli bilgi tabanındaki onaylı kılavuzları "
            "tarar ve resmi çözüm adımlarını kaynak etiketiyle sunar.",
        ),
        (
            "4. Çözümü Onaylayın veya Uzmana Aktarın",
            "Önerilen adımlar sorunu çözdüyse geri bildirim seçip \"Sorunum Çözüldü\" ile kapatın; sorun sürüyorsa tek tıkla "
            "\"Çözülmedi, Uzmana Aktar\" diyerek şifreli destek kaydı açın.",
        ),
        (
            "5. Destek Taleplerinizi Takip Edin (📋 Kayıtlarım)",
            "Açtığınız kayıtların durumunu (Açık, İşlemde, Çözüldü) ve uzmanların eklediği çözüm yorumlarını Kayıtlarım "
            "sekmesinden izleyin.",
        ),
    ],
    "Uzman": [
        (
            "1. Açılış Ekranında Destek Kuyruğunu İnceleyin (📋 Destek Kayıtları)",
            "Varsayılan ilk ekran olan Destek Kayıtları sekmesinde çalışanların aktardığı açık kayıtları öncelik sırasına "
            "göre görüntüleyin; şifreli hata özetini ve KVKK sansürlü ekran görüntüsünü inceleyin.",
        ),
        (
            "2. Kaydı Üstlenin ve Çalışanı Bilgilendirin (📋 Destek Kayıtları)",
            "Kaydı üzerinize atayarak durumunu \"İşlemde\" yapın, şifreli yorum alanından çalışanla iletişim kurun ve çözüm "
            "tamamlandığında \"Çözüldü\" olarak işaretleyin.",
        ),
        (
            "3. Yeni Çözümleri Bilgi Tabanına Önerin (Onaya Gönder)",
            "Sahada çözdüğünüz tekrarlayan arızalar için kayıt içinden kalıcı çözüm metnini yazıp \"Onaya Gönder\" butonuyla "
            "yönetici onay kuyruğuna iletin.",
        ),
        (
            "4. Kılavuz Yanıtlarını ve Görsel Teşhisi Test Edin (🧪 Asistan Testi)",
            "Yönetici/Uzman test alanından örnek hata metni veya KVKK siyah kutu sansürlü ekran görüntüsü göndererek "
            "yüklenen kurum içi kılavuzların yapay zekâ yanıtlarını kontrol edin.",
        ),
    ],
    "Yönetici": [
        (
            "1. Destek Sürecini ve Uzman Kuyruğunu Yönetin (📋 Destek Kayıtları)",
            "Varsayılan açılış ekranında çalışanların aktardığı talepleri, öncelik sıralamasını, uzman atamalarını ve "
            "çözüm yorumlarını uçtan uca denetleyin.",
        ),
        (
            "2. Kurumsal Kılavuzları, Onayları ve Personeli Yönetin (📚 Bilgi Tabanı)",
            "Kurum içi kılavuzları (.pdf, .docx, .txt, .md) AES-GCM şifreli ve kör indeksli bilgi tabanına yükleyin; "
            "uzman çözüm önerilerini onaylayın, personel yetkilerini ve Gemini API ayarlarını yapılandırın.",
        ),
        (
            "3. Performans ve Token Metriklerini İzleyin (📊 Analitik)",
            "Toplam vaka sayısını, yapay zekâ çözüm oranını, ortalama çözüm süresini, önbellek tasarrufunu ve en sık "
            "başvurulan kılavuz maddelerini grafik ve CSV çıktılarıyla takip edin.",
        ),
        (
            "4. Yüklenen Kılavuzların Yapay Zekâ Yanıtlarını Denetleyin (🧪 Asistan Testi)",
            "Yönetici/Uzman test alanında örnek hata metni veya KVKK siyah kutu sansürlü ekran görüntüsü girerek "
            "bilgi tabanındaki kılavuzların ürettiği yanıtları canlı olarak doğrulayın.",
        ),
    ],
}


def render_guide_tab(user: dict, repo: TenantRepository):  # noqa: ARG001
    role = user.get("role", "Çalışan")
    role_tone = "info" if role == "Yönetici" else ("guide" if role == "Uzman" else "neutral")

    section_heading(
        "📖 Adım Adım Kullanım Kılavuzu",
        f"{user.get('org_name', '')} portalında rolünüze ({role}) özel hızlı iş akışı rehberi.",
    )

    st.markdown(
        f'<div style="margin-bottom:0.65rem;">Aktif Rolünüz: {badge(role, role_tone)} '
        f'{badge("KVKK & Zarf Şifreleme Aktif", "guide")}</div>',
        unsafe_allow_html=True,
    )

    steps = _ROLE_STEPS.get(role, _ROLE_STEPS["Çalışan"])
    for title, desc in steps:
        with st.container(border=True):
            st.markdown(
                f"**{safe_html(title)}**  \n{safe_html(desc)}",
            )

    with st.expander("🔄 Uçtan Uca Kurumsal Destek Döngüsü (Tüm Roller)"):
        c1, c2, c3 = st.columns(3, gap="medium")
        with c1:
            st.markdown("**1️⃣ Yönetici — Bilgi Tabanı & Onay**")
            st.caption(
                "Kurum kılavuzlarını yükler, personeli yetkilendirir ve uzmanların önerdiği yeni çözümleri onaylayarak "
                "bilgi bankasını güncel tutar."
            )
        with c2:
            st.markdown("**2️⃣ Çalışan — KVKK Sansürlü Analiz**")
            st.caption(
                "Hata metnini veya siyah kutu ile kişisel verileri gizlenmiş ekran görüntüsünü analiz ettirir; çözülmezse "
                "tek tıkla uzmana aktarır."
            )
        with c3:
            st.markdown("**3️⃣ Uzman — Çözüm & Bilgi Üretimi**")
            st.caption(
                "Aktarılan şifreli talebi çözer, çalışanı bilgilendirir ve yeni çözüm adımlarını yönetici onayına sunar."
            )
