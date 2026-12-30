import pytest
from tests.conftest import make_org, add_user, PWD
from core.database import db_connection
from core.security import hash_password
from repositories.platform_repo import (
    authenticate_user, get_active_user, create_invite_code, register_organization, rewrap_all_deks,
)
from repositories.tenant_repo import TenantRepository, AuthorizationError


def test_invite_code_is_single_use_and_optional_by_default(db, monkeypatch):
    import repositories.platform_repo as platform_repo

    code = create_invite_code(db_path=db)
    assert register_organization("ORG-X", "X Kurum", code, "adm", "Adm Min", PWD, db_path=db)[0]
    assert not register_organization("ORG-Y", "Y Kurum", code, "adm", "Adm Min", PWD, db_path=db)[0]      # tek kullanım
    assert not register_organization("ORG-Z", "Z Kurum", "KURUM-2026", "adm", "Adm Min", PWD, db_path=db)[0]

    # REQUIRE_INVITE_CODE=False (varsayılan) iken davet kodu olmadan kayıt açılabilir
    monkeypatch.setattr(platform_repo, "REQUIRE_INVITE_CODE", False)
    assert register_organization("ORG-FREE", "Davetsiz Kurum", "", "admfree", "Adm Free", PWD, db_path=db)[0]

    # REQUIRE_INVITE_CODE=True iken boş davet kodu reddedilir
    monkeypatch.setattr(platform_repo, "REQUIRE_INVITE_CODE", True)
    assert not register_organization("ORG-Q", "Q Kurum", "", "adm", "Adm Min", PWD, db_path=db)[0]


def test_invite_code_expired(db):
    code = create_invite_code(db_path=db)
    with db_connection(db) as conn:
        conn.execute("UPDATE invite_codes SET expires_at = '2000-01-01T00:00:00Z'")
    assert not register_organization("ORG-X", "X Kurum", code, "adm", "Adm Min", PWD, db_path=db)[0]


def test_login_lockout_and_admin_unlock(db):
    admin = make_org(db)
    add_user(admin, "ali", "Çalışan", db)
    for _ in range(5):
        user, _ = authenticate_user("ORG-A", "ali", "yanlis", db_path=db)
        assert user is None
    user, msg = authenticate_user("ORG-A", "ali", "Gecici1234", db_path=db)
    assert user is None and "kilit" in msg.lower()
    admin.unlock_user("ali")
    user, _ = authenticate_user("ORG-A", "ali", "Gecici1234", db_path=db)
    assert user and "password_hash" not in user and "salt" not in user          # hash oturuma sızmaz


def test_login_generic_error_for_unknown_user_or_org(db):
    make_org(db)
    _, m1 = authenticate_user("ORG-A", "yok", "x", db_path=db)
    _, m2 = authenticate_user("ORG-YOK", "admin1", "x", db_path=db)
    assert m1 == m2


def test_legacy_hash_is_upgraded_on_login(db):
    make_org(db)
    import hashlib
    legacy = hashlib.scrypt(PWD.encode(), salt=b"s", n=16384, r=8, p=1, dklen=32).hex()
    with db_connection(db) as conn:
        conn.execute("UPDATE users SET password_hash = ?, salt = 's' WHERE username = 'admin1'", (legacy,))
    assert authenticate_user("ORG-A", "admin1", PWD, db_path=db)[0]
    with db_connection(db) as conn:
        assert conn.execute("SELECT password_hash FROM users WHERE username='admin1'").fetchone()[0].startswith("s1$")


def test_session_revalidation_reflects_deactivation_and_role_change(db):
    admin = make_org(db)
    add_user(admin, "uzm", "Uzman", db)
    assert get_active_user("ORG-A", "uzm", db_path=db)["role"] == "Uzman"
    admin.update_user_status_or_role("uzm", new_role="Çalışan")
    assert get_active_user("ORG-A", "uzm", db_path=db)["role"] == "Çalışan"
    admin.update_user_status_or_role("uzm", is_active=0)
    assert get_active_user("ORG-A", "uzm", db_path=db) is None


def test_backend_rbac_and_last_admin_guard(db):
    admin = make_org(db)
    emp = add_user(admin, "emp", "Çalışan", db)
    with pytest.raises(AuthorizationError):
        emp.create_user("x1x", "X Kişi", "Çalışan", "Gecici1234")
    with pytest.raises(AuthorizationError):
        emp.add_knowledge_chunks("a.txt", ["yetkisiz yükleme denemesi yapılıyor"])
    with pytest.raises(ValueError):
        admin.update_user_status_or_role("admin1", new_role="Çalışan")      # son yönetici
    with pytest.raises(ValueError):
        admin.delete_user_data_kvkk("admin1")
    with pytest.raises(ValueError):
        admin.update_user_status_or_role("emp", new_role="Süper")


def test_password_change_and_admin_reset_force_change(db):
    admin = make_org(db)
    add_user(admin, "emp", "Çalışan", db)
    ok, _ = admin.admin_reset_password("emp", "Yeni12345")
    assert ok
    user, _ = authenticate_user("ORG-A", "emp", "Yeni12345", db_path=db)
    assert user["must_change_password"] == 1
    emp = TenantRepository("ORG-A", "emp", "Çalışan", db_path=db)
    assert not emp.change_own_password("Yeni12345", "zayif")[0]
    assert emp.change_own_password("Yeni12345", "Baska12345")[0]
    assert authenticate_user("ORG-A", "emp", "Baska12345", db_path=db)[0]["must_change_password"] == 0


def test_rewrap_all_deks_keeps_data_readable(db):
    admin = make_org(db)
    admin.add_knowledge_chunks("a.txt", ["vpn bağlantı sorunu çözümü anlatılıyor burada"])
    assert rewrap_all_deks(db_path=db) == 1
    again = TenantRepository("ORG-A", "admin1", "Yönetici", db_path=db)
    assert again.search_knowledge_fts("vpn bağlantı")
