"""Streamlit AppTest ile arayüz duman ve Faz 6 kabul testleri (gerçek tarayıcı gerektirmez)."""
import io
import json
import os
import pytest
from PIL import Image
from streamlit.testing.v1 import AppTest

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")


def _login(org, user, pwd):
    at = AppTest.from_file(APP, default_timeout=90).run()
    assert not at.exception
    at.text_input[0].set_value(org)
    at.text_input[1].set_value(user)
    at.text_input[2].set_value(pwd)
    at.button[0].click().run()
    return at


def _make_exif_png(size=(200, 200), color=(220, 40, 40)) -> bytes:
    img = Image.new("RGB", size, color)
    exif = Image.Exif()
    exif[271] = "TestCamera"
    exif[315] = "Gizli Kullanici Adi"
    buf = io.BytesIO()
    img.save(buf, format="PNG", exif=exif)
    return buf.getvalue()


def test_login_screen_renders_and_rejects_bad_login():
    at = _login("DEMO-KURUM", "calisan1", "yanlis-parola")
    assert not at.exception and any("hatalı" in e.value for e in at.error)
    auth_md = " ".join(m.value for m in at.markdown)
    assert "🎓 Değerlendirme & Hızlı Test Rehberi (2 Dakika)" in auth_md
    assert "Adım 1 (Çalışan)" in auth_md
    assert "Adım 2 (Yönetici)" in auth_md
    assert "Adım 3 (Test & Kurum Kaydı)" in auth_md


@pytest.mark.parametrize("user,expected_tabs", [("calisan1", 3), ("uzman1", 3), ("yonetici1", 5)])
def test_roles_see_correct_tabs_without_exceptions(user, expected_tabs):
    at = _login("DEMO-KURUM", user, "Demo1234")
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.tabs) >= expected_tabs


def test_role_based_tab_labels_and_authorization():
    from core.config import DB_PATH
    from repositories.tenant_repo import AuthorizationError, TenantRepository

    emp_at = _login("DEMO-KURUM", "calisan1", "Demo1234")
    assert not emp_at.exception
    emp_tab_list = [t.label for t in emp_at.tabs]
    assert emp_tab_list == ["🤖 Asistan", "📋 Kayıtlarım", "📖 Nasıl Kullanılır?"]
    assert "📊 Analitik" not in emp_tab_list
    assert "📚 Bilgi Tabanı" not in emp_tab_list
    assert "🧪 Asistan Testi" not in emp_tab_list

    exp_at = _login("DEMO-KURUM", "uzman1", "Demo1234")
    assert not exp_at.exception
    exp_tab_list = [t.label for t in exp_at.tabs]
    assert exp_tab_list == ["📋 Destek Kayıtları", "🧪 Asistan Testi", "📖 Nasıl Kullanılır?"]
    assert "📚 Bilgi Tabanı" not in exp_tab_list
    assert "📊 Analitik" not in exp_tab_list
    exp_test_tab = next(t for t in exp_at.tabs if t.label == "🧪 Asistan Testi")
    assert any(
        "Yönetici/Uzman Test Alanı: Yüklenen kılavuzların yapay zekâ yanıtlarını buradan kontrol edebilirsiniz." in i.value
        for i in exp_test_tab.info
    )

    adm_at = _login("DEMO-KURUM", "yonetici1", "Demo1234")
    assert not adm_at.exception
    kb_subtabs = {
        "📚 Kurumsal Dokümanlar",
        "🧠 Onay Bekleyen Çözümler",
        "👥 Personel",
        "🤖 AI ve Bildirim Ayarları",
        "🧾 Denetim Kayıtları",
    }
    adm_all_labels = [t.label for t in adm_at.tabs]
    adm_top_tabs = [lbl for lbl in adm_all_labels if lbl not in kb_subtabs]
    assert adm_top_tabs == [
        "📋 Destek Kayıtları",
        "📚 Bilgi Tabanı",
        "📊 Analitik",
        "🧪 Asistan Testi",
        "📖 Nasıl Kullanılır?",
    ]
    assert kb_subtabs.issubset(set(adm_all_labels))
    adm_test_tab = next(t for t in adm_at.tabs if t.label == "🧪 Asistan Testi")
    assert any(
        "Yönetici/Uzman Test Alanı: Yüklenen kılavuzların yapay zekâ yanıtlarını buradan kontrol edebilirsiniz." in i.value
        for i in adm_test_tab.info
    )

    # Backend RBAC da arayüz yetkilendirmesiyle uyumlu olmalı
    emp_repo = TenantRepository("DEMO-KURUM", "calisan1", "Çalışan", db_path=DB_PATH)
    exp_repo = TenantRepository("DEMO-KURUM", "uzman1", "Uzman", db_path=DB_PATH)
    with pytest.raises(AuthorizationError):
        emp_repo.get_kpi_stats()
    with pytest.raises(AuthorizationError):
        emp_repo.get_audit_logs()
    with pytest.raises(AuthorizationError):
        exp_repo.list_pending_knowledge()


def test_employee_only_sees_own_tickets_in_ui():
    at = _login("DEMO-KURUM", "calisan1", "Demo1234")
    text = " ".join(m.value for m in at.markdown)
    assert "VPN istemcisinde Hata 809" in text or "403" in text
    assert not at.exception


def _btn(at, needle):
    return next(b for b in at.button if needle in b.label)


def test_employee_flow_fallback_solved_closes_ticket_and_escalation_opens_one():
    from core.config import DB_PATH
    from repositories.tenant_repo import TenantRepository
    at = _login("DEMO-KURUM", "calisan1", "Demo1234")
    repo = TenantRepository("DEMO-KURUM", "calisan1", "Çalışan", db_path=DB_PATH)
    before = len(repo.get_tickets())

    at.radio[0].set_value("📝 Sadece Hata Metni / Log")
    at.text_area[0].set_value("VPN bağlanmıyor ve Hata 809 görüyorum")
    _btn(at, "Analiz Et").click().run()
    assert not at.exception and "current_result" in at.session_state
    assert at.session_state["current_result"]["is_fallback"]          # API anahtarı yok → ekstraktif mod
    _btn(at, "Sorunum Çözüldü").click().run()
    assert not at.exception
    newest = repo.get_tickets()[0]
    assert len(repo.get_tickets()) == before + 1
    assert newest["status"] == "Çözüldü" and newest["resolved_by_ai"] == 0

    at.radio[0].set_value("📝 Sadece Hata Metni / Log")
    at.text_area[0].set_value("VPN bağlanmıyor ve Hata 809 görüyorum")
    _btn(at, "Analiz Et").click().run()
    _btn(at, "Uzmana Aktar").click().run()
    assert not at.exception
    assert repo.get_tickets()[0]["status"] == "Açık"


def test_three_step_assistant_validation_guide_and_cache_feedback_invalidation():
    from core.config import DB_PATH
    from core.security import compute_query_hash
    from repositories.tenant_repo import TenantRepository

    at = _login("DEMO-KURUM", "calisan1", "Demo1234")
    # Adım 1 başlangıç rehberi görünür; boş analiz uyarısı verir
    initial_md = " ".join(m.value for m in at.markdown)
    assert "Nasıl Çalışır?" in initial_md and "DEMO-KURUM" in initial_md
    at.radio[0].set_value("📝 Sadece Hata Metni / Log")
    at.text_area[0].set_value("   ")
    _btn(at, "Analiz Et").click().run()
    assert not at.exception
    assert any("en az bir görsel" in w.value for w in at.warning)

    # Önbellekten gelen yanıtta 👎 Yetersiz seçilip kapatıldığında cache silinir
    query = "VPN Hata 809 test onbellek sorgusu"
    repo = TenantRepository("DEMO-KURUM", "calisan1", "Çalışan", db_path=DB_PATH)
    ckey = compute_query_hash("DEMO-KURUM", query)
    cached_payload = json.dumps({
        "hata_ozeti": "VPN 809 önbellek tespiti",
        "kategori": "Ağ",
        "oncelik": "Yüksek",
        "kilavuz_referansi": "[KILAVUZ-01]",
        "cozum_adimlari": ["İstemciyi yönetici olarak başlatın."],
    }, ensure_ascii=False)
    repo.save_cached_response(ckey, cached_payload)

    at.radio[0].set_value("📝 Sadece Hata Metni / Log")
    at.text_area[0].set_value(query)
    _btn(at, "Analiz Et").click().run()
    assert not at.exception
    assert any("Önbellek" in s.value for s in at.success)

    fb_radio = next(r for r in at.radio if "faydalı" in r.label.lower())
    fb_radio.set_value("👎 Yetersiz")
    _btn(at, "Sorunum Çözüldü").click().run()
    assert not at.exception
    assert repo.get_cached_response(ckey) is None
    newest = repo.get_tickets()[0]
    assert newest["status"] == "Çözüldü" and newest["resolved_by_ai"] == 1 and newest["user_feedback"] == "down"


def test_ui_image_upload_irreversible_black_box_redaction_and_escalation():
    from core.config import DB_PATH
    from repositories.tenant_repo import TenantRepository

    at = _login("DEMO-KURUM", "calisan1", "Demo1234")
    repo = TenantRepository("DEMO-KURUM", "calisan1", "Çalışan", db_path=DB_PATH)

    # Geçersiz görsel reddedilir ve uygulama çökmez
    at.file_uploader[0].set_value(("sahte.png", b"bu-bir-png-degil", "image/png")).run()
    assert not at.exception
    assert any("Geçersiz dosya içeriği" in e.value for e in at.error)

    # EXIF içeren renkli görsel yüklenir; üst/alt şerit ve orta kutu siyah sansür uygulanır
    raw_png = _make_exif_png(size=(200, 200), color=(220, 40, 40))
    at.file_uploader[0].set_value(("hata.png", raw_png, "image/png")).run()
    assert not at.exception

    top_slider = next(s for s in at.slider if "Üst Şerit" in s.label)
    bot_slider = next(s for s in at.slider if "Alt Şerit" in s.label)
    box_chk = next(c for c in at.checkbox if "Özel Dikdörtgen Sansür" in c.label)
    top_slider.set_value(20)
    bot_slider.set_value(15)
    box_chk.set_value(True).run()
    assert not at.exception

    horiz_slider = next(s for s in at.slider if "Yatay Konum" in s.label)
    vert_slider = next(s for s in at.slider if "Dikey Konum" in s.label)
    horiz_slider.set_value((25, 75))
    vert_slider.set_value((35, 65))
    at.text_area[0].set_value("VPN bağlanmıyor Hata 809 ekran görüntüsü")
    _btn(at, "Analiz Et").click().run()
    assert not at.exception and at.session_state["current_img_bytes"]

    _btn(at, "Uzmana Aktar").click().run()
    assert not at.exception
    newest = repo.get_tickets()[0]
    assert newest["has_image"] is True and newest["status"] == "Açık"

    saved_bytes = repo.get_ticket_image(newest["id"])
    assert saved_bytes is not None
    saved_img = Image.open(io.BytesIO(saved_bytes))
    assert len(saved_img.getexif()) == 0

    # Geri döndürülemez siyah kutu kontrolü (JPEG sıkıştırma toleransı ile <15 koyu siyah)
    for pt in [(100, 10), (100, 190), (100, 100)]:  # üst şerit, alt şerit, orta kutu
        r, g, b = saved_img.getpixel(pt)
        assert max(r, g, b) < 15, f"Sansürlenen piksel {pt} siyah değil: {(r, g, b)}"

    # Sansürlenmemiş alan orijinal kırmızı rengini korur
    ur, ug, ub = saved_img.getpixel((10, 100))
    assert ur > 170 and ug < 80 and ub < 80


def test_analytics_view_kpi_and_token_reports():
    from core.config import DB_PATH
    from repositories.tenant_repo import TenantRepository

    admin_repo = TenantRepository("DEMO-KURUM", "yonetici1", "Yönetici", db_path=DB_PATH)
    admin_repo.log_token_usage("gemini-2.5-flash", 320, 180, from_cache=False)
    admin_repo.log_token_usage("gemini-2.5-flash", 0, 0, from_cache=True)
    stats = admin_repo.get_kpi_stats()

    at = _login("DEMO-KURUM", "yonetici1", "Demo1234")
    assert not at.exception, [e.value for e in at.exception]

    reports_tab = next(t for t in at.tabs if t.label == "📊 Analitik")
    metrics = {m.label: m.value for m in reports_tab.metric}
    assert metrics["Toplam Vaka"] == str(stats["total"])
    assert metrics["YZ ile Çözülen"] == f"%{stats['ai_rate']}"
    assert metrics["Açık / İşlemde"] == str(stats["open_tickets"])
    assert metrics["Ort. Çözüm Süresi"] == f"{stats['avg_resolution_min']} dk"
    assert metrics["Toplam Token"] == f"{stats['total_tokens']:,}"
    assert metrics["Önbellek Oranı"] == f"%{stats['cache_hit_rate']}"
    assert metrics["Ort. Token / API Çağrısı"] == str(stats["avg_tokens_per_api_call"])
    assert metrics["Geri Bildirim"] == f"👍 {stats['feedback_up']} / 👎 {stats['feedback_down']}"

    assert any("Vaka Özetini CSV İndir" in d.label for d in reports_tab.download_button)
    assert any("En Sık Başvurulan Kılavuz Maddeleri" in m.value for m in reports_tab.markdown)


def test_analytics_empty_org_and_mandatory_gates():
    from core.config import DB_PATH
    from repositories.platform_repo import create_invite_code, register_organization
    from repositories.tenant_repo import TenantRepository

    code = create_invite_code(db_path=DB_PATH)
    ok, msg = register_organization("BOS-KURUM", "Boş Test Kurumu", code, "bosadmin", "Boş Yönetici", "GucluSifre1", db_path=DB_PATH)
    assert ok, msg

    # Boş kurumda analitik sekmesi hatasız bilgilendirme mesajı gösterir
    at_empty = _login("BOS-KURUM", "bosadmin", "GucluSifre1")
    assert not at_empty.exception
    reports_tab = next(t for t in at_empty.tabs if t.label == "📊 Analitik")
    assert any("Henüz analiz edilecek veri yok" in i.value for i in reports_tab.info)

    # Yeni personel ilk girişte geçici parola değiştirme ve KVKK onay kapılarından geçer
    bos_repo = TenantRepository("BOS-KURUM", "bosadmin", "Yönetici", db_path=DB_PATH)
    assert bos_repo.create_user("yeni1", "Yeni Çalışan", "Çalışan", "Gecici1234")[0]

    at_emp = _login("BOS-KURUM", "yeni1", "Gecici1234")
    assert not at_emp.exception
    assert any("geçici parolanızı değiştirmeniz" in w.value for w in at_emp.warning)
    assert len(at_emp.tabs) == 0

    at_emp.text_input[0].set_value("Gecici1234")
    at_emp.text_input[1].set_value("KaliciSifre1")
    at_emp.text_input[2].set_value("KaliciSifre1")
    _btn(at_emp, "Parolayı Güncelle").click().run()
    assert not at_emp.exception
    assert any("KVKK Aydınlatma ve Açık Rıza" in m.value for m in at_emp.markdown)
    assert len(at_emp.tabs) == 0

    _btn(at_emp, "Okudum ve Onaylıyorum").click().run()
    assert not at_emp.exception
    assert [t.label for t in at_emp.tabs] == ["🤖 Asistan", "📋 Kayıtlarım", "📖 Nasıl Kullanılır?"]


def test_deactivated_user_is_logged_out_on_next_run():
    from core.config import DB_PATH
    from repositories.tenant_repo import TenantRepository
    admin = TenantRepository("DEMO-KURUM", "yonetici1", "Yönetici", db_path=DB_PATH)
    admin.update_user_status_or_role("uzman1", is_active=0)
    try:
        at = AppTest.from_file(APP, default_timeout=90)
        at.session_state["user"] = {"org_id": "DEMO-KURUM", "username": "uzman1", "role": "Yönetici"}   # sahte/eski oturum
        at.run()
        assert "user" not in at.session_state or not at.session_state["user"]
    finally:
        admin.update_user_status_or_role("uzman1", is_active=1)


def test_admin_user_selector_updates_role_state_and_scoped_flash():
    at = _login("DEMO-KURUM", "yonetici1", "Demo1234")
    assert not at.exception, [e.value for e in at.exception]

    staff_tab = next(t for t in at.tabs if t.label == "👥 Personel")
    user_sel = next(s for s in staff_tab.selectbox if s.label == "Kullanıcı seç")
    user_sel.set_value("calisan1").run()
    assert not at.exception
    staff_tab = next(t for t in at.tabs if t.label == "👥 Personel")
    role_calisan = next(s for s in staff_tab.selectbox if s.key == "mng_role_calisan1")
    assert role_calisan.value == "Çalışan"

    user_sel = next(s for s in staff_tab.selectbox if s.label == "Kullanıcı seç")
    user_sel.set_value("yonetici1").run()
    assert not at.exception
    staff_tab = next(t for t in at.tabs if t.label == "👥 Personel")
    role_admin = next(s for s in staff_tab.selectbox if s.key == "mng_role_yonetici1")
    assert role_admin.value == "Yönetici"

    # Bilgi Tabanı sekmesindeki flash mesajı Asistan Testi sekmesi tarafından çalınmamalı
    unlock_btn = next(b for b in staff_tab.button if b.key == "mng_unlock_yonetici1")
    unlock_btn.click().run()
    assert not at.exception
    mgmt_tab = next(t for t in at.tabs if t.label == "📚 Bilgi Tabanı")
    asst_tab = next(t for t in at.tabs if t.label == "🧪 Asistan Testi")
    assert any("Kilit açıldı" in s.value for s in mgmt_tab.success)
    assert not any("Kilit açıldı" in s.value for s in asst_tab.success)


def test_theme_toggle_refresh_and_enriched_account_profile():
    at = _login("DEMO-KURUM", "yonetici1", "Demo1234")
    assert not at.exception, [e.value for e in at.exception]

    # Hesabım panelinde profil, kurum, KVKK, oturum ve kota bilgileri görünmeli
    all_md = " ".join(m.value for m in at.markdown)
    assert "Hesap Bilgilerim" in all_md
    assert "Zeynep Kaya" in all_md
    assert "@yonetici1" in all_md
    assert "Demo Teknoloji Kurumu" in all_md
    assert "KVKK Onayı" in all_md
    assert "Kurum Günlük AI Kotası" in all_md

    # Koyu tema anahtarı çalışır ve koyu arka plan stilini uygular
    dark_toggle = next(t for t in at.toggle if t.key == "hdr_dark_mode")
    dark_toggle.set_value(True).run()
    assert not at.exception
    assert at.session_state["dark_mode"] is True
    assert "#0B1120" in " ".join(m.value for m in at.markdown)

    # Yenile butonu hatasız çalışır
    refresh_btn = next(b for b in at.button if "Yenile" in b.label)
    refresh_btn.click().run()
    assert not at.exception

    # Çıkışta kullanıcı oturumu tamamen silinir, yalnızca tema tercihi korunur
    logout_btn = next(b for b in at.button if "Çıkış" in b.label)
    logout_btn.click().run()
    assert not at.exception
    assert "user" not in at.session_state
    assert "sid" not in at.query_params
    assert at.session_state["dark_mode"] is True


def test_quick_demo_login_session_persistence_guide_tab_and_no_invite_org_signup():
    # 1) Tek tıkla Hızlı Demo Girişi (şifresiz Yönetici & Çalışan) ve sid ile oturum kalıcılığı
    at = AppTest.from_file(APP, default_timeout=90).run()
    assert not at.exception
    _btn(at, "Yönetici Olarak Dene").click().run()
    assert not at.exception
    assert at.session_state["user"]["username"] == "demo-yonetici"
    sid = at.query_params["sid"]
    assert sid and len(sid) >= 20
    assert at.tabs[0].label == "📋 Destek Kayıtları"
    assert at.tabs[-1].label == "📖 Nasıl Kullanılır?"

    # 2) Sayfa yenileme simülasyonu: yeni AppTest oturumunda yalnızca query_params["sid"] ile oturum korunur
    at_refresh = AppTest.from_file(APP, default_timeout=90)
    at_refresh.query_params["sid"] = sid
    at_refresh.run()
    assert not at_refresh.exception
    assert at_refresh.session_state["user"]["username"] == "demo-yonetici"

    # Çıkış yapıldığında sid hem query_params'tan hem DB'den temizlenir
    _btn(at_refresh, "Çıkış").click().run()
    assert not at_refresh.exception
    assert "user" not in at_refresh.session_state
    assert "sid" not in at_refresh.query_params

    at_after_logout = AppTest.from_file(APP, default_timeout=90)
    at_after_logout.query_params["sid"] = sid
    at_after_logout.run()
    assert "user" not in at_after_logout.session_state

    # 3) Davet kodu olmadan yeni kurum kaydı (otomatik kurum kodu ile) ve doğrudan giriş
    at_reg = AppTest.from_file(APP, default_timeout=90).run()
    reg_form = at_reg.form("register_org_form")
    reg_form.text_input[0].set_value(" Örnek Canlı Şirket A.Ş. ")
    reg_form.text_input[1].set_value("")  # otomatik kurum kodu üretilmeli
    reg_form.text_input[3].set_value("Canlı Yönetici")
    reg_form.text_input[4].set_value("canli.yonetici")
    reg_form.text_input[5].set_value("CanliSifre2026")
    reg_form.checkbox[0].set_value(True)
    reg_form.form_submit_button[0].click().run()
    assert not at_reg.exception
    assert at_reg.session_state["user"]["username"] == "canli.yonetici"
    assert at_reg.session_state["user"]["org_id"].startswith("ORNEK-CANLI-SIRKET")



def test_ai_auto_redaction_pen_strokes_clear_and_canvas_fallback(monkeypatch):
    from unittest.mock import patch
    import ui.redaction_canvas as rc

    at = _login("DEMO-KURUM", "calisan1", "Demo1234")
    raw_png = _make_exif_png(size=(200, 200), color=(220, 40, 40))
    at.file_uploader[0].set_value(("ekran.png", raw_png, "image/png")).run()
    assert not at.exception

    # Kalem kalınlığı seçenekleri ve AI / Temizle butonları görünür
    pen_radio = next(r for r in at.radio if "Kalem Kalınlığı" in r.label)
    assert pen_radio.options == ["İnce", "Orta", "Kalın"]
    pen_radio.set_value("Kalın").run()
    assert not at.exception

    # 1) Boş AI sonucu -> "Görselde hassas bilgi tespit edilemedi." mesajı
    with patch("ui.assistant_view.detect_sensitive_boxes", return_value={"ok": True, "boxes": [], "tokens_used": 25}):
        _btn(at, "Hassas Bilgileri Otomatik Gizle (AI)").click().run()
    assert not at.exception
    assert any("Görselde hassas bilgi tespit edilemedi." in i.value for i in at.info)

    # 2) AI kutusu + kullanıcının kalem çizimi tek görselde birleşir ve "Sorunu Analiz Et"e o son görsel gider
    at.session_state["asst_pen_strokes"] = [{"w": 0.05, "pts": [[0.15, 0.85], [0.75, 0.85]]}]
    with patch(
        "ui.assistant_view.detect_sensitive_boxes",
        return_value={"ok": True, "boxes": [[100, 100, 300, 400]], "tokens_used": 40},
    ):
        _btn(at, "Hassas Bilgileri Otomatik Gizle (AI)").click().run()
    assert not at.exception

    merged_img = at.session_state["asst_redacted_img"]
    assert merged_img.getpixel((50, 40)) == (0, 0, 0)     # AI kutusu alanı siyah
    assert merged_img.getpixel((90, 170)) == (0, 0, 0)    # Kalemle çizilen alan siyah
    assert merged_img.getpixel((180, 180))[0] > 180       # Dokunulmayan alan kırmızı

    captured_imgs = []

    def fake_analyze(repo, image=None, error_text=""):
        captured_imgs.append(image)
        return {
            "hata_ozeti": "Test özeti",
            "kategori": "Ağ",
            "oncelik": "Orta",
            "kilavuz_referansi": "[KILAVUZ-01]",
            "cozum_adimlari": ["Adım 1"],
            "is_fallback": False,
            "from_cache": False,
            "no_match": False,
            "tokens_used": 50,
            "cache_key": "",
        }

    with patch("ui.assistant_view.analyze_incident", side_effect=fake_analyze):
        _btn(at, "Sorunu Analiz Et").click().run()
    assert not at.exception and len(captured_imgs) == 1
    assert captured_imgs[0].getpixel((50, 40)) == (0, 0, 0)
    assert captured_imgs[0].getpixel((90, 170)) == (0, 0, 0)

    # 3) "Orijinale Dön / Temizle" tüm AI ve kalem sansürlerini sıfırlar
    _btn(at, "Orijinale Dön / Temizle").click().run()
    assert not at.exception
    restored = at.session_state["asst_redacted_img"]
    assert restored.getpixel((50, 40))[0] > 180
    assert restored.getpixel((90, 170))[0] > 180

    # 4) Kalem bileşeni hata fırlatırsa uygulama çökmez, otomatik manuel koordinat kutusuna düşer
    def broken_canvas(*args, **kwargs):
        raise RuntimeError("Simüle edilen bileşen uyumsuzluğu")

    monkeypatch.setattr(rc, "render_black_pen_canvas", broken_canvas)
    at.run()
    assert not at.exception
