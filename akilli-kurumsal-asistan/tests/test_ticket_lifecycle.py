"""Faz 5 — Ticket yaşam döngüsü, öncelik sıralaması, yorum/atama/durum, KB öneri onayı ve KPI kuralları testleri."""
import io
import os
import pytest
from PIL import Image
from streamlit.testing.v1 import AppTest

from core.security import (
    validate_uploaded_image_bytes,
    sanitize_and_compress_image,
    apply_solid_redaction,
    image_to_compressed_jpeg_bytes,
)
from repositories.tenant_repo import AuthorizationError
from tests.conftest import make_org, add_user


def _make_png_bytes(color=(30, 120, 200)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (120, 80), color).save(buf, format="PNG")
    return buf.getvalue()


def test_ticket_creation_with_redacted_encrypted_screenshot_and_secure_transfer(db):
    admin = make_org(db, "ORG-A", "adm-a")
    org_b = make_org(db, "ORG-B", "adm-b")
    emp1 = add_user(admin, "emp1", "Çalışan", db)
    emp2 = add_user(admin, "emp2", "Çalışan", db)
    uzman = add_user(admin, "uzm1", "Uzman", db)

    raw_png = _make_png_bytes()
    assert validate_uploaded_image_bytes("ekran.png", raw_png)[0]
    clean = sanitize_and_compress_image(raw_png)
    redacted = apply_solid_redaction(clean, top_pct=15, bottom_pct=10, box_coords=(20, 30, 60, 50))
    jpeg_bytes = image_to_compressed_jpeg_bytes(redacted)

    t_id = emp1.add_ticket(
        user_note="VPN ekran görüntüsü ekli",
        error_summary="VPN Hata 809",
        category="Ağ",
        priority="Yüksek",
        guide_ref="[KILAVUZ-01]",
        ai_solution="İstemciyi yönetici olarak başlatın.",
        resolved_by_ai=0,
        image_bytes=jpeg_bytes,
        status="Açık",
    )

    # Oluşturan çalışan ve aynı kurumun uzmanı şifreli görsele erişebilir; başka çalışan ve başka kurum erişemez
    assert emp1.get_tickets()[0]["has_image"] is True
    assert emp1.get_ticket_image(t_id) == jpeg_bytes
    assert uzman.get_ticket_image(t_id) == jpeg_bytes
    assert emp2.get_ticket_image(t_id) is None
    assert org_b.get_ticket_image(t_id) is None

    # Disk üzerinde düz JPEG baytları bulunmaz
    blob = open(db, "rb").read()
    assert jpeg_bytes not in blob


def test_tickets_are_sorted_by_priority_for_staff_and_newest_first_for_employee(db):
    admin = make_org(db)
    emp = add_user(admin, "emp1", "Çalışan", db)
    uzman = add_user(admin, "uzm1", "Uzman", db)

    t_low = emp.add_ticket("n1", "Düşük kayıt", "Süreç", "Düşük", "", "c", 0, status="Açık")
    t_mid = emp.add_ticket("n2", "Orta kayıt", "Yazılım", "Orta", "", "c", 0, status="İşlemde")
    t_high1 = emp.add_ticket("n3", "Yüksek 1", "Ağ", "Yüksek", "", "c", 0, status="Açık")
    t_high2 = emp.add_ticket("n4", "Yüksek 2", "Yetki", "Yüksek", "", "c", 0, status="Açık")
    t_closed = emp.add_ticket("n5", "Kapalı yüksek", "Ağ", "Yüksek", "", "c", 1, status="Çözüldü")

    # Uzman/Yönetici kuyruğu: Yüksek -> Orta -> Düşük; aynı öncelikte en yeni (id DESC) üstte
    open_queue = uzman.get_tickets(only_open=True)
    assert [t["id"] for t in open_queue] == [t_high2, t_high1, t_mid, t_low]
    assert [t["priority"] for t in open_queue] == ["Yüksek", "Yüksek", "Orta", "Düşük"]

    all_staff = admin.get_tickets(only_open=False)
    assert [t["id"] for t in all_staff] == [t_closed, t_high2, t_high1, t_mid, t_low]

    # Çalışan görünümü: kendi kayıtları en yeniden eskiye (id DESC)
    assert [t["id"] for t in emp.get_tickets(only_open=False)] == [t_closed, t_high2, t_high1, t_mid, t_low]
    assert [t["id"] for t in emp.get_tickets(only_open=True)] == [t_high2, t_high1, t_mid, t_low]


def test_status_assignment_comment_updates_and_audit_trail(db):
    admin = make_org(db)
    emp = add_user(admin, "emp1", "Çalışan", db)
    uzman = add_user(admin, "uzm1", "Uzman", db)
    pasif_uzm = add_user(admin, "uzm2", "Uzman", db)
    admin.update_user_status_or_role("uzm2", is_active=0)

    t_id = emp.add_ticket("not", "Yazıcı çevrimdışı", "Donanım", "Orta", "", "c", 0, status="Açık")

    # Çalışan durum/atama güncelleyemez
    with pytest.raises(AuthorizationError):
        emp.update_ticket(t_id, new_status="İşlemde")

    # Geçersiz durum, çalışan rolüne veya pasif uzmana atama reddedilir
    with pytest.raises(ValueError):
        uzman.update_ticket(t_id, new_status="BilinmeyenDurum")
    with pytest.raises(ValueError):
        uzman.update_ticket(t_id, assigned_to="emp1")
    with pytest.raises(ValueError):
        uzman.update_ticket(t_id, assigned_to="uzm2")

    # Geçerli atama ve durum geçişleri: Açık -> İşlemde -> Çözüldü -> tekrar İşlemde
    uzman.update_ticket(t_id, new_status="İşlemde", assigned_to="uzm1")
    cur = uzman.get_tickets()[0]
    assert cur["status"] == "İşlemde" and cur["assigned_to"] == "uzm1" and cur["resolved_at"] == ""

    uzman.update_ticket(t_id, new_status="Çözüldü")
    solved = uzman.get_tickets()[0]
    assert solved["status"] == "Çözüldü" and solved["resolved_at"] != ""

    # Yalnızca atama değiştiğinde çözülmüş kaydın resolved_at zamanı korunur
    prev_resolved_at = solved["resolved_at"]
    admin.update_ticket(t_id, assigned_to="")
    reassigned = admin.get_tickets()[0]
    assert reassigned["assigned_to"] == "" and reassigned["resolved_at"] == prev_resolved_at

    # Yeniden açıldığında resolved_at temizlenir
    admin.update_ticket(t_id, new_status="İşlemde")
    assert admin.get_tickets()[0]["resolved_at"] == ""

    # Yorum akışı: boş yorum reddedilir; çalışan ve uzman kronolojik sırayla yorum ekler
    with pytest.raises(ValueError):
        emp.add_ticket_comment(t_id, "   ")
    emp.add_ticket_comment(t_id, "Kabloyu çıkarıp taktım, devam ediyor.")
    uzman.add_ticket_comment(t_id, "Spooler servisi yeniden başlatıldı.")
    comments = emp.get_ticket_comments(t_id)
    assert [(c["author"], c["comment"]) for c in comments] == [
        ("emp1", "Kabloyu çıkarıp taktım, devam ediyor."),
        ("uzm1", "Spooler servisi yeniden başlatıldı."),
    ]

    # Denetim kayıtları tüm adımları içerir
    actions = {row["action"] for row in admin.get_audit_logs(50)}
    assert {"TICKET_CREATED", "TICKET_UPDATED", "TICKET_COMMENT_ADDED", "UNAUTHORIZED_ATTEMPT"}.issubset(actions)


def test_admin_approved_knowledge_proposal_workflow_and_rejection(db):
    admin = make_org(db)
    emp = add_user(admin, "emp1", "Çalışan", db)
    uzman = add_user(admin, "uzm1", "Uzman", db)
    t_id = emp.add_ticket("n", "ERP lisans hatası", "Yazılım", "Yüksek", "", "c", 0, status="Açık")

    # Çalışan öneri oluşturamaz; uzman boş öneri gönderemez; uzman onay kuyruğunu okuyamaz/onaylayamaz
    with pytest.raises(AuthorizationError):
        emp.propose_knowledge_from_ticket(t_id, "Çalışan önerisi")
    with pytest.raises(ValueError):
        uzman.propose_knowledge_from_ticket(t_id, "   ")
    with pytest.raises(AuthorizationError):
        uzman.list_pending_knowledge()
    with pytest.raises(AuthorizationError):
        uzman.review_pending_knowledge(1, True)

    # Uzman 2 öneri gönderir: biri reddedilecek, biri onaylanacak
    uzman.propose_knowledge_from_ticket(t_id, "[UZMAN-COZUMU] reddedilecekgecicicozum bilgisi burada yer alır")
    uzman.propose_knowledge_from_ticket(t_id, "[UZMAN-COZUMU] erplisanssunucusu servisini yeniden başlatın")

    # Onaylanmadan bilgi bankasında görünmez
    assert admin.search_knowledge_fts("erplisanssunucusu") == []
    admin.save_cached_response("eski-cache-key", '{"cached": true}')

    pending = admin.list_pending_knowledge()
    assert len(pending) == 2
    by_text = {p["content"]: p["id"] for p in pending}
    rej_id = next(pid for txt, pid in by_text.items() if "reddedilecekgecicicozum" in txt)
    app_id = next(pid for txt, pid in by_text.items() if "erplisanssunucusu" in txt)

    admin.review_pending_knowledge(rej_id, approve=False)
    assert admin.search_knowledge_fts("reddedilecekgecicicozum") == []
    assert len(admin.list_pending_knowledge()) == 1

    admin.review_pending_knowledge(app_id, approve=True)
    assert admin.list_pending_knowledge() == []
    # İkinci kez onaylama/reddetme güvenli no-op olur
    admin.review_pending_knowledge(app_id, approve=True)

    # Onaylanan öneri bilgi bankasına eklenir ve önbellek temizlenir
    hits = admin.search_knowledge_fts("erplisanssunucusu servisini")
    assert hits and hits[0][1] == "Onayli_Uzman_Cozumleri"
    assert admin.get_cached_response("eski-cache-key") is None

    # İkinci bir onaylı çözüm öncekini ezmeden (replace=False) eklenir
    uzman.propose_knowledge_from_ticket(t_id, "[UZMAN-COZUMU] yazicikuyrugutemizleme komutu net stop spooler")
    admin.review_pending_knowledge(admin.list_pending_knowledge()[0]["id"], approve=True)
    assert admin.search_knowledge_fts("erplisanssunucusu")
    assert admin.search_knowledge_fts("yazicikuyrugutemizleme")


def test_resolved_status_and_resolved_by_ai_kpi_rules(db):
    admin = make_org(db)
    emp = add_user(admin, "emp1", "Çalışan", db)
    uzman = add_user(admin, "uzm1", "Uzman", db)

    # 1) Gerçek YZ çözümü → status='Çözüldü', resolved_by_ai=1 (AI KPI artar)
    emp.add_ticket("n1", "VPN 809", "Ağ", "Yüksek", "[KILAVUZ-01]", "adım", resolved_by_ai=1, user_feedback="up")
    # 2) Fallback/ekstraktif modda kullanıcı 'Çözüldü' dedi → status='Çözüldü', resolved_by_ai=0 (AI KPI artmaz)
    emp.add_ticket("n2", "DNS önbellek", "Ağ", "Orta", "[KILAVUZ-02]", "adım", resolved_by_ai=0, status="Çözüldü", user_feedback="up")
    # 3) Uzmana aktarılan kayıt → status='Açık', resolved_by_ai=0
    t_esc = emp.add_ticket("n3", "Yetki 403", "Yetki", "Yüksek", "", "adım", resolved_by_ai=0, status="Açık", user_feedback="down")
    # 4) Uzmana aktarılan başka bir kayıt → açık kalır
    emp.add_ticket("n4", "Donanım ses", "Donanım", "Düşük", "", "adım", resolved_by_ai=0, status="Açık")

    kpi_before = admin.get_kpi_stats()
    assert kpi_before["total"] == 4
    assert kpi_before["ai_resolved"] == 1
    assert kpi_before["ai_rate"] == 25.0
    assert kpi_before["open_tickets"] == 2
    assert kpi_before["feedback_up"] == 2 and kpi_before["feedback_down"] == 1

    # Uzman aktarılan kaydı 'Çözüldü' yapınca açık kayıt sayısı 1'e düşer, ancak ai_resolved HÂLÂ 1 kalır
    uzman.update_ticket(t_esc, new_status="Çözüldü", assigned_to="uzm1")
    kpi_after = admin.get_kpi_stats()
    assert kpi_after["total"] == 4
    assert kpi_after["ai_resolved"] == 1
    assert kpi_after["ai_rate"] == 25.0
    assert kpi_after["open_tickets"] == 1
    assert kpi_after["avg_resolution_min"] >= 0.0
    assert [t["status"] for t in uzman.get_tickets(only_open=True)] == ["Açık"]


def test_tickets_view_ui_renders_priority_queue_comments_and_kb_proposal():
    app_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app.py")
    at = AppTest.from_file(app_path, default_timeout=90).run()
    assert not at.exception
    at.text_input[0].set_value("DEMO-KURUM")
    at.text_input[1].set_value("uzman1")
    at.text_input[2].set_value("Demo1234")
    at.button[0].click().run()
    assert not at.exception, [e.value for e in at.exception]

    # Uzman destek kuyruğu başlığı, yorum ve bilgi bankası önerisi kontrolleri hatasız render olur
    headings = " ".join(s.value for s in at.subheader) + " " + " ".join(m.value for m in at.markdown)
    assert "Uzman Destek Kuyruğu" in headings
    assert any("Yorum Gönder" in b.label for b in at.button)
    assert any("Onaya Gönder" in b.label for b in at.button)
