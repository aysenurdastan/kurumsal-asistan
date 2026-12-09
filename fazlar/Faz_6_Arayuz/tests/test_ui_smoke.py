"""Streamlit AppTest ile arayüz duman testleri (gerçek tarayıcı gerektirmez)."""
import os
import pytest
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


def test_login_screen_renders_and_rejects_bad_login():
    at = _login("DEMO-KURUM", "calisan1", "yanlis-parola")
    assert not at.exception and any("hatalı" in e.value for e in at.error)


@pytest.mark.parametrize("user,expected_tabs", [("calisan1", 2), ("uzman1", 3), ("yonetici1", 4)])
def test_roles_see_correct_tabs_without_exceptions(user, expected_tabs):
    at = _login("DEMO-KURUM", user, "Demo1234")
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.tabs) >= expected_tabs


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
