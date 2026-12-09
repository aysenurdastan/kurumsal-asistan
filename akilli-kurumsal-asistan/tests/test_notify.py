import pytest
from services.notify_service import validate_webhook_url, send_webhook


@pytest.mark.parametrize("url", [
    "http://hooks.example.com/x", "https://127.0.0.1/x", "https://localhost/x", "https://10.0.0.5/x",
    "https://192.168.1.10/x", "https://169.254.169.254/latest/meta-data", "https://[::1]/x",
    "https://user:pw@8.8.8.8/x", "ftp://8.8.8.8/x", "https://printer.local/x",
])
def test_ssrf_guard_blocks_unsafe_urls(url):
    ok, _ = validate_webhook_url(url)
    assert not ok
    assert send_webhook(url, "test") is False


def test_empty_url_means_disabled_and_public_ip_is_allowed():
    assert validate_webhook_url("")[0]
    assert validate_webhook_url("https://8.8.8.8/hook")[0]


def test_set_webhook_requires_admin_and_valid_url(db):
    from tests.conftest import make_org, add_user
    from repositories.tenant_repo import AuthorizationError
    admin = make_org(db)
    with pytest.raises(ValueError):
        admin.set_webhook_url("https://127.0.0.1/x")
    admin.set_webhook_url("https://8.8.8.8/hook")
    assert admin.get_webhook_url() == "https://8.8.8.8/hook"
    emp = add_user(admin, "emp", "Çalışan", db)
    with pytest.raises(AuthorizationError):
        emp.set_webhook_url("https://8.8.8.8/hook")
