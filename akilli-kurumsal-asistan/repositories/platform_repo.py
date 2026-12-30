"""Kurum-üstü (platform) işlemleri: davet kodu, kurum kaydı, kimlik doğrulama, demo veri ve bakım görevleri."""
import hashlib
import os
import re
import secrets
from datetime import datetime, timedelta, timezone

from core.config import DEFAULT_DAILY_QUOTA, KVKK_VERSION, TICKET_RETENTION_DAYS, TOKEN_LOG_RETENTION_DAYS
from core.database import db_connection, utc_now_iso, get_meta, set_meta
from core.security import (
    generate_org_dek,
    hash_password,
    verify_password,
    password_needs_rehash,
    burn_password_time,
    validate_password_policy,
    rotate_wrapped_dek,
)
from repositories.tenant_repo import TenantRepository, INDEX_VERSION

ORG_ID_RE = re.compile(r"^[A-Z0-9][A-Z0-9\-]{2,31}$")
USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._\-]{2,31}$")

# Oturuma/arayüze verilebilecek güvenli kullanıcı alanları (hash, salt, kilit bilgisi ASLA dışarı çıkmaz)
_SAFE_USER_COLUMNS = (
    "u.id, u.org_id, u.username, u.full_name, u.role, u.is_active, u.must_change_password, "
    "u.kvkk_accepted_at, u.kvkk_version, o.org_name"
)


def _parse_iso(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _hash_invite(code: str) -> str:
    return hashlib.sha256(code.strip().encode("utf-8")).hexdigest()


# ======================= DAVET KODLARI =======================
def create_invite_code(valid_hours: int = 72, db_path: str | None = None) -> str:
    """Tek kullanımlık, süreli davet kodu üretir. Kod yalnızca burada görünür; veritabanında hash'i saklanır."""
    code = "INV-" + secrets.token_urlsafe(12)
    now = datetime.now(timezone.utc)
    with db_connection(db_path) as conn:
        conn.execute(
            "INSERT INTO invite_codes (code_hash, created_at, expires_at) VALUES (?, ?, ?)",
            (
                _hash_invite(code),
                now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                (now + timedelta(hours=max(1, int(valid_hours)))).strftime("%Y-%m-%dT%H:%M:%SZ"),
            ),
        )
    return code


def _invite_is_valid(conn, code: str) -> bool:
    if not code or not code.strip():
        return False
    row = conn.execute(
        "SELECT 1 FROM invite_codes WHERE code_hash = ? AND used_at = '' AND expires_at > ?",
        (_hash_invite(code), utc_now_iso()),
    ).fetchone()
    return row is not None


# ======================= KURUM KAYDI =======================
def register_organization(
    org_id: str,
    org_name: str,
    invite_code: str,
    admin_username: str,
    admin_full_name: str,
    admin_password: str,
    db_path: str | None = None,
) -> tuple[bool, str]:
    org_id = org_id.strip().upper()
    admin_username = admin_username.strip().lower()
    org_name = org_name.strip()
    admin_full_name = admin_full_name.strip()

    if not ORG_ID_RE.match(org_id):
        return False, "Kurum kodu 3-32 karakter olmalı; yalnızca harf, rakam ve tire içerebilir."
    if not USERNAME_RE.match(admin_username):
        return False, "Kullanıcı adı 3-32 karakter olmalı; harf, rakam, nokta, tire ve alt çizgi içerebilir."
    if not (2 <= len(org_name) <= 120) or not (2 <= len(admin_full_name) <= 80):
        return False, "Kurum adı ve yönetici adı soyadı geçerli uzunlukta olmalıdır."
    ok_pwd, pwd_msg = validate_password_policy(admin_password, admin_username)
    if not ok_pwd:
        return False, pwd_msg

    with db_connection(db_path) as conn:
        c = conn.cursor()
        if not _invite_is_valid(conn, invite_code):
            return False, "Geçersiz, süresi dolmuş veya daha önce kullanılmış davet kodu."
        if c.execute("SELECT 1 FROM organizations WHERE org_id = ?", (org_id,)).fetchone():
            return False, "Kurum kaydı oluşturulamadı. Bilgilerinizi kontrol edip farklı bir kod deneyin."

        now = utc_now_iso()
        # Davet kodunu atomik olarak tüket (yarış durumunda ikinci kullanım başarısız olur)
        cur = c.execute(
            "UPDATE invite_codes SET used_at = ?, used_by_org = ? WHERE code_hash = ? AND used_at = ''",
            (now, org_id, _hash_invite(invite_code)),
        )
        if cur.rowcount != 1:
            return False, "Geçersiz, süresi dolmuş veya daha önce kullanılmış davet kodu."

        _, wrapped_dek = generate_org_dek()
        c.execute(
            "INSERT INTO organizations (org_id, org_name, wrapped_dek, daily_quota, created_at) VALUES (?, ?, ?, ?, ?)",
            (org_id, org_name, wrapped_dek, DEFAULT_DAILY_QUOTA, now),
        )
        p_hash, salt = hash_password(admin_password)
        c.execute(
            """
            INSERT INTO users (org_id, username, full_name, role, password_hash, salt, is_active,
                               must_change_password, kvkk_accepted_at, kvkk_version, created_at)
            VALUES (?, ?, ?, 'Yönetici', ?, ?, 1, 0, ?, ?, ?)
            """,
            (org_id, admin_username, admin_full_name, p_hash, salt, now, KVKK_VERSION, now),
        )
        c.execute(
            "INSERT INTO audit_logs (org_id, actor, action, detail, created_at) VALUES (?, ?, 'ORG_REGISTER', ?, ?)",
            (org_id, admin_username, f"Kurum oluşturuldu: {org_name}"[:300], now),
        )
    return True, f"Kurum ({org_id}) başarıyla oluşturuldu. Yönetici hesabınızla giriş yapabilirsiniz."


# ======================= KİMLİK DOĞRULAMA =======================
GENERIC_LOGIN_ERROR = "Kurum kodu, kullanıcı adı veya parola hatalı."
MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 15


def authenticate_user(
    org_id: str, username: str, password: str, db_path: str | None = None
) -> tuple[dict | None, str]:
    """Brute-force kilidi, zamanlama eşitleme ve otomatik parola yeniden hashleme ile giriş."""
    norm_org = org_id.strip().upper()
    norm_user = username.strip().lower()
    now_dt = datetime.now(timezone.utc)
    now_iso = utc_now_iso()

    with db_connection(db_path) as conn:
        c = conn.cursor()
        row = c.execute(
            "SELECT u.*, o.org_name FROM users u JOIN organizations o ON u.org_id = o.org_id "
            "WHERE u.org_id = ? AND u.username = ?",
            (norm_org, norm_user),
        ).fetchone()
        if not row:
            burn_password_time(password)
            return None, GENERIC_LOGIN_ERROR

        user = dict(row)
        if not user["is_active"]:
            return None, "Hesabınız pasife alınmış. Kurum yöneticinizle iletişime geçin."

        if user["locked_until"]:
            lock_dt = _parse_iso(user["locked_until"])
            if now_dt < lock_dt:
                rem_min = max(1, int((lock_dt - now_dt).total_seconds() // 60) + 1)
                return None, f"Çok fazla hatalı giriş denemesi. Hesap {rem_min} dakika kilitli (yöneticiniz kilidi açabilir)."

        if verify_password(password, user["password_hash"], user["salt"]):
            c.execute("UPDATE users SET failed_attempts = 0, locked_until = '' WHERE id = ?", (user["id"],))
            if password_needs_rehash(user["password_hash"]):
                new_hash, new_salt = hash_password(password)
                c.execute("UPDATE users SET password_hash = ?, salt = ? WHERE id = ?", (new_hash, new_salt, user["id"]))
            c.execute(
                "INSERT INTO audit_logs (org_id, actor, action, detail, created_at) VALUES (?, ?, 'LOGIN_SUCCESS', '', ?)",
                (norm_org, norm_user, now_iso),
            )
            safe = {
                k: user[k]
                for k in ("id", "org_id", "username", "full_name", "role", "is_active",
                          "must_change_password", "kvkk_accepted_at", "kvkk_version", "org_name")
            }
            return safe, "Giriş başarılı."

        attempts = user["failed_attempts"] + 1
        locked_until = ""
        if attempts >= MAX_FAILED_ATTEMPTS:
            locked_until = (now_dt + timedelta(minutes=LOCK_MINUTES)).strftime("%Y-%m-%dT%H:%M:%SZ")
            attempts = 0
        c.execute(
            "UPDATE users SET failed_attempts = ?, locked_until = ? WHERE id = ?",
            (attempts, locked_until, user["id"]),
        )
        c.execute(
            "INSERT INTO audit_logs (org_id, actor, action, detail, created_at) VALUES (?, ?, 'LOGIN_FAILED', ?, ?)",
            (norm_org, norm_user, "Kilitlendi" if locked_until else f"Deneme: {attempts}", now_iso),
        )
        if locked_until:
            return None, f"{MAX_FAILED_ATTEMPTS} kez hatalı parola girildi. Hesap {LOCK_MINUTES} dakika kilitlendi."
        return None, GENERIC_LOGIN_ERROR


def get_active_user(org_id: str, username: str, db_path: str | None = None) -> dict | None:
    """Oturum bayatlamasını önler: her çalıştırmada rol/aktiflik DB'den yeniden okunur."""
    with db_connection(db_path) as conn:
        row = conn.execute(
            f"SELECT {_SAFE_USER_COLUMNS} FROM users u JOIN organizations o ON u.org_id = o.org_id "
            "WHERE u.org_id = ? AND u.username = ?",
            (org_id.strip().upper(), username.strip().lower()),
        ).fetchone()
    if not row or not row["is_active"]:
        return None
    return dict(row)


# ======================= DEMO VERİSİ (yalnızca DEBUG) =======================
def seed_demo_data_if_debug(debug_enabled: bool, db_path: str | None = None):
    if not debug_enabled:
        return
    with db_connection(db_path) as conn:
        c = conn.cursor()
        if c.execute("SELECT 1 FROM organizations WHERE org_id = 'DEMO-KURUM'").fetchone():
            return
        _, wrapped_dek = generate_org_dek()
        now = utc_now_iso()
        c.execute(
            "INSERT INTO organizations (org_id, org_name, wrapped_dek, daily_quota, created_at) "
            "VALUES ('DEMO-KURUM', 'Demo Teknoloji Kurumu', ?, 100, ?)",
            (wrapped_dek, now),
        )
        for uname, fname, role, pwd in [
            ("calisan1", "Ayşe Yılmaz", "Çalışan", "Demo1234"),
            ("uzman1", "Mehmet Demir", "Uzman", "Demo1234"),
            ("yonetici1", "Zeynep Kaya", "Yönetici", "Demo1234"),
        ]:
            p_hash, salt = hash_password(pwd)
            c.execute(
                """
                INSERT INTO users (org_id, username, full_name, role, password_hash, salt, is_active,
                                   must_change_password, kvkk_accepted_at, kvkk_version, created_at)
                VALUES ('DEMO-KURUM', ?, ?, ?, ?, ?, 1, 0, ?, ?, ?)
                """,
                (uname, fname, role, p_hash, salt, now, KVKK_VERSION, now),
            )

    from services.rag_service import smart_chunk_document   # döngüsel import'u önlemek için yerel import

    repo = TenantRepository("DEMO-KURUM", "yonetici1", "Yönetici", db_path=db_path)
    guide_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "ornek_kurumsal_kilavuz.txt"
    )
    if os.path.exists(guide_path):
        with open(guide_path, "r", encoding="utf-8") as f:
            repo.add_knowledge_chunks("ornek_kurumsal_kilavuz.txt", smart_chunk_document(f.read()))

    emp = TenantRepository("DEMO-KURUM", "calisan1", "Çalışan", db_path=db_path)
    emp.add_ticket("VPN bağlanırken Hata 809 veriyor.", "VPN istemcisinde Hata 809 zaman aşımı tespit edildi.",
                   "Ağ", "Yüksek", "[KILAVUZ-01]",
                   "1. İnternet bağlantısını kontrol edin.\n2. VPN istemcisini yönetici olarak başlatın.",
                   resolved_by_ai=1, status="Çözüldü")
    emp.add_ticket("İç portalda 403 yetki reddi çıktı.", "İç portalda 403 Yetki Reddi hatası görüntülendi.",
                   "Yetki", "Orta", "[KILAVUZ-04]",
                   "1. Kurumsal hesapla giriş yapın.\n2. Yetki onayı için destek kaydı açın.",
                   resolved_by_ai=0)


# ======================= BAKIM GÖREVLERİ =======================
def reindex_all_orgs_if_needed(db_path: str | None = None) -> int:
    """Arama indeksi biçimi (tokenizer) değiştiyse tüm kurumların kör indeksini yeniden kurar."""
    with db_connection(db_path) as conn:
        if get_meta(conn, "index_version") == INDEX_VERSION:
            return 0
        org_ids = [r["org_id"] for r in conn.execute("SELECT org_id FROM organizations").fetchall()]
    total = 0
    for oid in org_ids:
        total += TenantRepository(oid, "system", "Yönetici", db_path=db_path).reindex_knowledge()
    with db_connection(db_path) as conn:
        set_meta(conn, "index_version", INDEX_VERSION)
    return total


def purge_expired_data(db_path: str | None = None) -> dict:
    """Süresi dolan cache, eski token logları ve (etkinse) saklama süresini aşan çözülmüş kayıtları siler."""
    now = datetime.now(timezone.utc)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    out = {"cache": 0, "token_logs": 0, "tickets": 0}
    with db_connection(db_path) as conn:
        out["cache"] = conn.execute("DELETE FROM response_cache WHERE expires_at < ?", (now.strftime(fmt),)).rowcount
        if TOKEN_LOG_RETENTION_DAYS > 0:
            cutoff = (now - timedelta(days=TOKEN_LOG_RETENTION_DAYS)).strftime(fmt)
            out["token_logs"] = conn.execute("DELETE FROM token_usage_logs WHERE created_at < ?", (cutoff,)).rowcount
        if TICKET_RETENTION_DAYS > 0:
            cutoff = (now - timedelta(days=TICKET_RETENTION_DAYS)).strftime(fmt)
            out["tickets"] = conn.execute(
                "DELETE FROM tickets WHERE status = 'Çözüldü' AND resolved_at != '' AND resolved_at < ?", (cutoff,)
            ).rowcount
    return out


def rewrap_all_deks(db_path: str | None = None) -> int:
    """Ana anahtar rotasyonu: tüm kurum DEK'lerini listedeki ilk (yeni) ana anahtarla yeniden sarar."""
    with db_connection(db_path) as conn:
        rows = conn.execute("SELECT org_id, wrapped_dek FROM organizations").fetchall()
        for r in rows:
            conn.execute(
                "UPDATE organizations SET wrapped_dek = ? WHERE org_id = ?",
                (rotate_wrapped_dek(r["wrapped_dek"]), r["org_id"]),
            )
    return len(rows)
