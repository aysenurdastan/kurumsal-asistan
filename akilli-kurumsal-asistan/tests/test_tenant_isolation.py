import pytest
from tests.conftest import make_org, add_user
from core.database import db_connection
from repositories.tenant_repo import AuthorizationError


def test_no_plaintext_in_database_dump(db):
    admin = make_org(db)
    secret = "ÇOKGİZLİKELİME zxqvbn parola sıfırlama prosedürü ayrıntıları"
    admin.add_knowledge_chunks("gizli.txt", [secret])
    emp = add_user(admin, "emp", "Çalışan", db)
    emp.add_ticket("gizlinot123 mahrem not", "mahremözet456", "Ağ", "Orta", "", "mahremçözüm789", 0, image_bytes=b"\xff\xd8\xff-fake-image-bytes")
    admin.save_cached_response("h1", '{"x": "önbellekmahrem000"}')
    admin.add_ticket_comment(1, "yorummahrem111")
    with open(db, "rb") as f1:
        blob = f1.read()
    wal = db + "-wal"
    try:
        blob += open(wal, "rb").read()
    except FileNotFoundError:
        pass
    for needle in ("ÇOKGİZLİ", "zxqvbn", "gizlinot123", "mahremözet456", "mahremçözüm789", "önbellekmahrem000", "yorummahrem111", "fake-image-bytes"):
        assert needle.encode("utf-8") not in blob, needle
    with db_connection(db) as conn:
        dumped = " ".join(str(r) for r in conn.execute("SELECT * FROM knowledge_fts").fetchall())
    assert "zxqvbn" not in dumped


def test_tenants_cannot_read_each_other(db):
    a = make_org(db, "ORG-A", "adm-a")
    b = make_org(db, "ORG-B", "adm-b")
    a.add_knowledge_chunks("a.txt", ["özelanahtarkelime nadir prosedür yalnızca A kurumuna aittir"])
    assert a.search_knowledge_fts("özelanahtarkelime prosedür")
    assert b.search_knowledge_fts("özelanahtarkelime prosedür") == []
    ta = a.add_ticket("n", "A özeti", "Ağ", "Orta", "", "çözüm", 0)
    assert b.get_tickets() == []
    assert b.get_ticket_image(ta) is None


def test_cross_tenant_ticket_operations_are_blocked_and_indistinguishable(db):
    a = make_org(db, "ORG-A", "adm-a")
    b = make_org(db, "ORG-B", "adm-b")
    ta = a.add_ticket("n", "s", "Ağ", "Orta", "", "c", 0)
    for call in (
        lambda: b.add_ticket_comment(ta, "başka kurumdan yorum"),
        lambda: b.update_ticket(ta, new_status="Çözüldü"),
        lambda: b.propose_knowledge_from_ticket(ta, "öneri metni burada"),
    ):
        with pytest.raises(LookupError) as e1:
            call()
    with pytest.raises(LookupError) as e2:
        b.add_ticket_comment(999999, "yok")
    assert str(e1.value) == str(e2.value)                    # var olmayan ile başka kurumun kaydı aynı hatayı verir
    assert a.get_ticket_comments(ta) == []


def test_employee_sees_only_own_tickets_and_cannot_touch_others(db):
    admin = make_org(db)
    e1 = add_user(admin, "emp1", "Çalışan", db)
    e2 = add_user(admin, "emp2", "Çalışan", db)
    t1 = e1.add_ticket("not1", "s1", "Ağ", "Orta", "", "c", 0)
    e2.add_ticket("not2", "s2", "Ağ", "Orta", "", "c", 0)
    assert [t["id"] for t in e1.get_tickets()] == [t1]
    with pytest.raises(LookupError):
        e2.add_ticket_comment(t1, "başkasının kaydına yorum")
    assert len(admin.get_tickets()) == 2


def test_assignee_must_be_active_staff_of_same_org(db):
    a = make_org(db, "ORG-A", "adm-a")
    b = make_org(db, "ORG-B", "adm-b")
    t = a.add_ticket("n", "s", "Ağ", "Orta", "", "c", 0)
    with pytest.raises(ValueError):
        a.update_ticket(t, assigned_to="adm-b")             # başka kurumun kullanıcısı
    a.update_ticket(t, assigned_to="adm-a", new_status="İşlemde")
    assert a.get_tickets()[0]["assigned_to"] == "adm-a"


def test_kvkk_delete_anonymizes_but_keeps_kpi(db):
    admin = make_org(db)
    emp = add_user(admin, "emp", "Çalışan", db)
    t = emp.add_ticket("kişisel not", "kişisel özet", "Ağ", "Orta", "", "çözüm", 1, image_bytes=b"\xff\xd8\xffimg")
    admin.add_ticket_comment(t, "yönetici yorumu")
    emp.delete_user_data_kvkk("emp")
    row = admin.get_tickets()[0]
    assert row["created_by"].startswith("silinen-") and row["user_note"] == "" and "silindi" in row["error_summary"]
    assert not row["has_image"] and admin.get_kpi_stats()["total"] == 1


def test_cache_clear_and_reindex_require_admin_role(db):
    admin = make_org(db)
    emp = add_user(admin, "emp", "Çalışan", db)
    spec = add_user(admin, "spec", "Uzman", db)
    for actor in (emp, spec):
        with pytest.raises(AuthorizationError):
            actor.clear_org_cache()
        with pytest.raises(AuthorizationError):
            actor.reindex_knowledge()
    admin.clear_org_cache()
    assert admin.reindex_knowledge() == 0


def test_corrupted_ai_settings_and_webhook_return_empty_string(db):
    admin = make_org(db)
    emp = add_user(admin, "emp", "Çalışan", db)
    with db_connection(db) as conn:
        conn.execute(
            "UPDATE organizations SET encrypted_api_key = 'bozuk-anahtar', encrypted_webhook_url = 'bozuk-url' WHERE org_id = ?",
            (admin.org_id,),
        )
    for actor in (admin, emp):
        cfg = actor.get_org_ai_settings()
        assert cfg["api_key"] == "" and cfg["api_key_hint"] == ""
        assert actor.get_webhook_url() == ""
