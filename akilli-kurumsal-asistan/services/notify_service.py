"""Opsiyonel webhook bildirimi (Slack/Teams/genel JSON). SSRF korumalıdır; bildirimde hassas içerik yoktur."""
import ipaddress
import json
import logging
import socket
import urllib.error
import urllib.request
from urllib.parse import urlparse

logger = logging.getLogger("kurumsal_asistan.notify")


def _is_blocked_ip(ip_str: str) -> bool:
    clean = ip_str.split("%", 1)[0]
    ip = ipaddress.ip_address(clean)
    if getattr(ip, "ipv4_mapped", None) is not None:
        ip = ip.ipv4_mapped
    return (
        not ip.is_global or ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
        or ip.is_multicast or ip.is_unspecified
    )


def validate_webhook_url(url: str) -> tuple[bool, str]:
    """Yalnızca https ve herkese açık IP'lere çözümlenen adreslere izin verir (iç ağ/SSRF engeli)."""
    url = (url or "").strip()
    if not url:
        return True, ""
    try:
        parsed = urlparse(url)
    except ValueError:
        return False, "Webhook adresi geçersiz."
    if parsed.scheme != "https" or not parsed.hostname:
        return False, "Webhook adresi https:// ile başlamalıdır."
    if parsed.username or parsed.password:
        return False, "Webhook adresinde kullanıcı bilgisi bulunamaz."
    host = parsed.hostname
    if host.lower() in ("localhost",) or host.lower().endswith((".local", ".internal", ".localhost")):
        return False, "Yerel/iç ağ adreslerine webhook gönderilemez."
    try:
        infos = socket.getaddrinfo(host, parsed.port or 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        return False, "Webhook adresi çözümlenemedi."
    for info in infos:
        if _is_blocked_ip(info[4][0]):
            return False, "Yerel/iç ağ adreslerine webhook gönderilemez."
    return True, ""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # yönlendirmeyi takip etme (SSRF)
        return None


def send_webhook(url: str, text: str, timeout: float = 5.0) -> bool:
    url = (url or "").strip()
    if not url:
        return False
    ok, _ = validate_webhook_url(url)
    if not ok:
        return False
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps({"text": text}, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        opener = urllib.request.build_opener(_NoRedirect)
        with opener.open(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.warning("Webhook gönderilemedi: %s", type(exc).__name__)
        return False


def notify_ticket_created(webhook_url: str, org_id: str, ticket_id: int, priority: str, category: str) -> bool:
    webhook_url = (webhook_url or "").strip()
    if not webhook_url:
        return False
    text = f"🎫 [{org_id}] Yeni destek kaydı #{ticket_id} — Öncelik: {priority} — Kategori: {category}"
    return send_webhook(webhook_url, text)
