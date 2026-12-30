"""Kurum-üstü (platform) işlemleri: davet kodu, kurum kaydı, kimlik doğrulama, demo veri ve bakım görevleri."""
import hashlib
import os
import re
import secrets
from datetime import datetime, timedelta, timezone

from core.config import (
    DEFAULT_DAILY_QUOTA,
    ENABLE_DEMO_MODE,
    KVKK_VERSION,
    REQUIRE_INVITE_CODE,
    SESSION_TIMEOUT_MIN,
    TICKET_RETENTION_DAYS,
    TOKEN_LOG_RETENTION_DAYS,
)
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


_TR_ASCII_MAP = str.maketrans("çğıöşüÇĞİÖŞÜ", "CGIOSUCGIOSU")


def slugify_org_id(org_name: str) -> str:
    """Kurum adından ORG_ID_RE uyumlu büyük harfli kurum kodu üretir."""
    cleaned = (org_name or "").translate(_TR_ASCII_MAP).upper()
    slug = re.sub(r"[^A-Z0-9]+", "-", cleaned).strip("-")
    if len(slug) > 32:
        slug = slug[:32].rstrip("-")
    if len(slug) < 3:
        slug = f"{slug}-ORG" if slug else f"KURUM-{secrets.token_hex(2).upper()}"
    return slug[:32]


# ======================= KURUM KAYDI =======================
def register_organization(
    org_id: str,
    org_name: str,
    invite_code: str = "",
    admin_username: str = "",
    admin_full_name: str = "",
    admin_password: str = "",
    db_path: str | None = None,
    require_invite: bool | None = None,
) -> tuple[bool, str]:
    raw_org_id = (org_id or "").strip().upper()
    org_name = (org_name or "").strip()
    admin_username = (admin_username or "").strip().lower()
    admin_full_name = (admin_full_name or "").strip()
    auto_org_id = not raw_org_id

    if not (2 <= len(org_name) <= 120) or not (2 <= len(admin_full_name) <= 80):
        return False, "Kurum adı ve yönetici adı soyadı geçerli uzunlukta olmalıdır."

    org_id = slugify_org_id(org_name) if auto_org_id else raw_org_id

    if not ORG_ID_RE.match(org_id):
        return False, "Kurum kodu 3-32 karakter olmalı; yalnızca harf, rakam ve tire içerebilir."
    if not USERNAME_RE.match(admin_username):
        return False, "Kullanıcı adı 3-32 karakter olmalı; harf, rakam, nokta, tire ve alt çizgi içerebilir."
    ok_pwd, pwd_msg = validate_password_policy(admin_password, admin_username)
    if not ok_pwd:
        return False, pwd_msg

    must_use_invite = REQUIRE_INVITE_CODE if require_invite is None else bool(require_invite)
    has_invite = bool(invite_code and invite_code.strip())

    with db_connection(db_path) as conn:
        c = conn.cursor()
        if must_use_invite or has_invite:
            if not _invite_is_valid(conn, invite_code):
                return False, "Geçersiz, süresi dolmuş veya daha önce kullanılmış davet kodu."

        if auto_org_id:
            base = org_id[:26].rstrip("-")
            suffix = 2
            while c.execute("SELECT 1 FROM organizations WHERE org_id = ?", (org_id,)).fetchone():
                org_id = f"{base}-{suffix}"
                suffix += 1
        elif c.execute("SELECT 1 FROM organizations WHERE org_id = ?", (org_id,)).fetchone():
            return False, "Kurum kaydı oluşturulamadı. Bilgilerinizi kontrol edip farklı bir kod deneyin."

        now = utc_now_iso()
        if must_use_invite or has_invite:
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


# ======================= KALICI OTURUM (user_sessions) =======================
def create_user_session(
    org_id: str,
    username: str,
    ttl_minutes: int | None = None,
    db_path: str | None = None,
) -> str:
    """Sayfa yenilemelerinde oturumu korumak için süreli token üretir ve DB'ye kaydeder."""
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    ttl = max(1, int(SESSION_TIMEOUT_MIN if ttl_minutes is None else ttl_minutes))
    created_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    expires_iso = (now + timedelta(minutes=ttl)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with db_connection(db_path) as conn:
        conn.execute(
            "INSERT INTO user_sessions (token, org_id, username, expires_at, created_at) VALUES (?, ?, ?, ?, ?)",
            (token, org_id.strip().upper(), username.strip().lower(), expires_iso, created_iso),
        )
    return token


def get_user_by_session_token(token: str | None, db_path: str | None = None) -> dict | None:
    """Geçerli ve süresi dolmamış token'dan aktif kullanıcıyı döner; geçersizse kaydı temizler."""
    if not token or not isinstance(token, str):
        return None
    clean_tok = token.strip()
    if not clean_tok:
        return None
    now = datetime.now(timezone.utc)
    now_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    with db_connection(db_path) as conn:
        row = conn.execute(
            "SELECT org_id, username, expires_at FROM user_sessions WHERE token = ?",
            (clean_tok,),
        ).fetchone()
        if not row:
            return None
        if not row["expires_at"] or row["expires_at"] <= now_iso:
            conn.execute("DELETE FROM user_sessions WHERE token = ?", (clean_tok,))
            return None
        new_exp = (now + timedelta(minutes=max(1, int(SESSION_TIMEOUT_MIN)))).strftime("%Y-%m-%dT%H:%M:%SZ")
        conn.execute("UPDATE user_sessions SET expires_at = ? WHERE token = ?", (new_exp, clean_tok))

    user = get_active_user(row["org_id"], row["username"], db_path=db_path)
    if user is None:
        delete_user_session(clean_tok, db_path=db_path)
        return None
    return user


def delete_user_session(token: str | None, db_path: str | None = None) -> None:
    if not token or not isinstance(token, str):
        return
    with db_connection(db_path) as conn:
        conn.execute("DELETE FROM user_sessions WHERE token = ?", (token.strip(),))


# ======================= DEMO VERİSİ (ENABLE_DEMO_MODE & DEBUG) =======================
def seed_demo_environment(
    enable_demo: bool | None = None,
    include_debug_users: bool = False,
    db_path: str | None = None,
):
    """ENABLE_DEMO_MODE aktifken DEMO-KURUM, demo hesaplar, demo_kilavuzlar ve 2 örnek kaydı hazırlar."""
    active_demo = ENABLE_DEMO_MODE if enable_demo is None else bool(enable_demo)
    if not active_demo and not include_debug_users:
        return

    users_to_ensure: list[tuple[str, str, str, str]] = []
    if active_demo:
        users_to_ensure.extend([
            ("demo-yonetici", "Demo Yönetici", "Yönetici", "Demo2026!"),
            ("demo-calisan", "Demo Çalışan", "Çalışan", "Demo2026!"),
        ])
    if include_debug_users:
        users_to_ensure.extend([
            ("calisan1", "Ayşe Yılmaz", "Çalışan", "Demo1234"),
            ("uzman1", "Mehmet Demir", "Uzman", "Demo1234"),
            ("yonetici1", "Zeynep Kaya", "Yönetici", "Demo1234"),
        ])

    newly_added_users: set[str] = set()
    with db_connection(db_path) as conn:
        c = conn.cursor()
        org_exists = c.execute("SELECT 1 FROM organizations WHERE org_id = 'DEMO-KURUM'").fetchone() is not None
        now = utc_now_iso()
        if not org_exists:
            _, wrapped_dek = generate_org_dek()
            c.execute(
                "INSERT INTO organizations (org_id, org_name, wrapped_dek, daily_quota, created_at) "
                "VALUES ('DEMO-KURUM', 'Demo Teknoloji Kurumu', ?, 100, ?)",
                (wrapped_dek, now),
            )

        for uname, fname, role, pwd in users_to_ensure:
            exists = c.execute(
                "SELECT 1 FROM users WHERE org_id = 'DEMO-KURUM' AND username = ?",
                (uname,),
            ).fetchone()
            if not exists:
                p_hash, salt = hash_password(pwd)
                c.execute(
                    """
                    INSERT INTO users (org_id, username, full_name, role, password_hash, salt, is_active,
                                       must_change_password, kvkk_accepted_at, kvkk_version, created_at)
                    VALUES ('DEMO-KURUM', ?, ?, ?, ?, ?, 1, 0, ?, ?, ?)
                    """,
                    (uname, fname, role, p_hash, salt, now, KVKK_VERSION, now),
                )
                newly_added_users.add(uname)

        existing_sources = {
            r["source_name"]
            for r in c.execute("SELECT DISTINCT source_name FROM knowledge_chunks WHERE org_id = 'DEMO-KURUM'").fetchall()
        }
        demo_emp_tickets = c.execute(
            "SELECT COUNT(*) FROM tickets WHERE org_id = 'DEMO-KURUM' AND created_by = 'demo-calisan'"
        ).fetchone()[0]
        dbg_emp_tickets = c.execute(
            "SELECT COUNT(*) FROM tickets WHERE org_id = 'DEMO-KURUM' AND created_by = 'calisan1'"
        ).fetchone()[0]

    from services.rag_service import smart_chunk_document  # döngüsel import'u önlemek için yerel import

    app_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    admin_actor = "demo-yonetici" if active_demo else "yonetici1"
    repo = TenantRepository("DEMO-KURUM", admin_actor, "Yönetici", db_path=db_path)

    if active_demo:
        demo_dir = os.path.join(app_root, "demo_kilavuzlar")
        if os.path.isdir(demo_dir):
            for fname in sorted(os.listdir(demo_dir)):
                if fname.lower().endswith((".txt", ".md")) and fname not in existing_sources:
                    fpath = os.path.join(demo_dir, fname)
                    if os.path.isfile(fpath):
                        with open(fpath, "r", encoding="utf-8") as f:
                            chunks = smart_chunk_document(f.read())
                        if chunks:
                            repo.add_knowledge_chunks(fname, chunks)

    if include_debug_users:
        guide_path = os.path.join(app_root, "docs", "ornek_kurumsal_kilavuz.txt")
        if os.path.exists(guide_path) and "ornek_kurumsal_kilavuz.txt" not in existing_sources:
            with open(guide_path, "r", encoding="utf-8") as f:
                repo.add_knowledge_chunks("ornek_kurumsal_kilavuz.txt", smart_chunk_document(f.read()))

    if active_demo and (not org_exists or "demo-calisan" in newly_added_users) and demo_emp_tickets == 0:
        demo_emp = TenantRepository("DEMO-KURUM", "demo-calisan", "Çalışan", db_path=db_path)
        demo_emp.add_ticket(
            "Uzaktan bağlantıda VPN Hata 809 uyarısı veriyor.",
            "Sp Tekno VPN istemcisinde ERR-VPN-809 bağlantı zaman aşımı tespit edildi.",
            "Ağ",
            "Yüksek",
            "[KILAVUZ-VPN-809]",
            "1. VPN istemcisini kapatıp Yönetici Olarak Çalıştır ile yeniden açın.\n"
            "2. UDP 500/4500 erişimini ve WAN Miniport (IKEv2) aygıtını kontrol edin.",
            resolved_by_ai=1,
            status="Çözüldü",
        )
        demo_emp.add_ticket(
            "ERP fatura çıktısında ERR-402 yazıcı kuyruk hatası alıyorum.",
            "ERP yazdırma servisinde ERR-402 kuyruk takılması bildirildi.",
            "Donanım",
            "Orta",
            "[KILAVUZ-ERP-402]",
            "1. Yazdırma Biriktiricisi (Print Spooler) servisini yeniden başlatın.\n"
            "2. Sorun devam ederse destek uzmanına aktarın.",
            resolved_by_ai=0,
        )

    if include_debug_users and (not org_exists or "calisan1" in newly_added_users) and dbg_emp_tickets == 0:
        emp = TenantRepository("DEMO-KURUM", "calisan1", "Çalışan", db_path=db_path)
        emp.add_ticket(
            "VPN bağlanırken Hata 809 veriyor.",
            "VPN istemcisinde Hata 809 zaman aşımı tespit edildi.",
            "Ağ",
            "Yüksek",
            "[KILAVUZ-01]",
            "1. İnternet bağlantısını kontrol edin.\n2. VPN istemcisini yönetici olarak başlatın.",
            resolved_by_ai=1,
            status="Çözüldü",
        )
        emp.add_ticket(
            "İç portalda 403 yetki reddi çıktı.",
            "İç portalda 403 Yetki Reddi hatası görüntülendi.",
            "Yetki",
            "Orta",
            "[KILAVUZ-04]",
            "1. Kurumsal hesapla giriş yapın.\n2. Yetki onayı için destek kaydı açın.",
            resolved_by_ai=0,
        )


def seed_demo_data_if_debug(debug_enabled: bool, db_path: str | None = None):
    if not debug_enabled:
        return
    seed_demo_environment(enable_demo=ENABLE_DEMO_MODE, include_debug_users=True, db_path=db_path)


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
    """Süresi dolan cache, oturum token'ları, eski token logları ve saklama süresini aşan çözülmüş kayıtları siler."""
    now = datetime.now(timezone.utc)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    now_str = now.strftime(fmt)
    out = {"cache": 0, "token_logs": 0, "tickets": 0}
    with db_connection(db_path) as conn:
        conn.execute("DELETE FROM user_sessions WHERE expires_at < ?", (now_str,))
        out["cache"] = conn.execute("DELETE FROM response_cache WHERE expires_at < ?", (now_str,)).rowcount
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
