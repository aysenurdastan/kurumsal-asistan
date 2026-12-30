import json
import urllib.error
import urllib.request
import pytest
import services.notify_service as notify
from services.notify_service import validate_webhook_url, send_webhook, notify_ticket_created, _NoRedirect


@pytest.mark.parametrize("url", [
    "http://hooks.example.com/x", "https://127.0.0.1/x", "https://localhost/x", "https://10.0.0.5/x",
    "https://192.168.1.10/x", "https://169.254.169.254/latest/meta-data", "https://[::1]/x",
    "https://100.64.0.1/x", "https://[::ffff:127.0.0.1]/x",
    "https://user:pw@8.8.8.8/x", "ftp://8.8.8.8/x", "https://printer.local/x", "https://api.internal/x",
])
def test_ssrf_guard_blocks_unsafe_urls(url):
    ok, _ = validate_webhook_url(url)
    assert not ok
    assert send_webhook(url, "test") is False


def test_empty_and_whitespace_url_means_disabled_and_public_ip_is_allowed():
    assert validate_webhook_url("")[0]
    assert validate_webhook_url("   ")[0]
    assert send_webhook("", "test") is False
    assert send_webhook("   ", "test") is False
    assert notify_ticket_created("   ", "ORG-A", 1, "Yüksek", "Ağ") is False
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


def test_notify_ticket_created_sends_metadata_only_json(monkeypatch):
    captured = {}

    class FakeResp:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    class FakeOpener:
        def open(self, req, timeout=5.0):
            captured["url"] = req.full_url
            captured["method"] = req.get_method()
            captured["headers"] = dict(req.header_items())
            captured["body"] = json.loads(req.data.decode("utf-8"))
            captured["timeout"] = timeout
            return FakeResp()

    monkeypatch.setattr(urllib.request, "build_opener", lambda *handlers: FakeOpener())
    ok = notify_ticket_created("  https://8.8.8.8/hook  ", "ORG-A", 42, "Yüksek", "Ağ")
    assert ok is True
    assert captured["url"] == "https://8.8.8.8/hook"
    assert captured["method"] == "POST"
    assert "application/json" in captured["headers"]["Content-type"]
    text = captured["body"]["text"]
    assert "ORG-A" in text and "#42" in text and "Yüksek" in text and "Ağ" in text


def test_webhook_blocks_redirects_and_handles_http_errors(monkeypatch):
    handler = _NoRedirect()
    assert handler.redirect_request(None, None, 302, "Found", {}, "https://127.0.0.1/secret") is None

    class FailingOpener:
        def open(self, req, timeout=5.0):
            raise urllib.error.HTTPError(req.full_url, 302, "Found", {}, None)

    monkeypatch.setattr(urllib.request, "build_opener", lambda *handlers: FailingOpener())
    assert send_webhook("https://8.8.8.8/hook", "test") is False


def test_webhook_returns_false_on_non_2xx_and_network_error(monkeypatch):
    class Resp500:
        status = 500

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    class Opener500:
        def open(self, req, timeout=5.0):
            return Resp500()

    monkeypatch.setattr(urllib.request, "build_opener", lambda *handlers: Opener500())
    assert send_webhook("https://8.8.8.8/hook", "test") is False

    class TimeoutOpener:
        def open(self, req, timeout=5.0):
            raise TimeoutError("zaman aşımı")

    monkeypatch.setattr(urllib.request, "build_opener", lambda *handlers: TimeoutOpener())
    assert send_webhook("https://8.8.8.8/hook", "test") is False
    assert notify.notify_ticket_created("", "ORG-A", 1, "Orta", "Yazılım") is False


def test_is_blocked_ip_handles_ipv6_zone_and_ipv4_mapped():
    assert notify._is_blocked_ip("fe80::1%eth0") is True
    assert notify._is_blocked_ip("::ffff:169.254.169.254") is True
    assert notify._is_blocked_ip("8.8.8.8") is False
