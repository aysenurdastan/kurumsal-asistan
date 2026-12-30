"""Kuruma özel, izole ve rol kontrollü veri erişim katmanı.

Her sorgu zorunlu olarak self.org_id ile sınırlandırılır; tüm hassas alanlar kurumun DEK'i ile şifrelenir.
Rol kontrolü (RBAC) arayüzde değil, burada backend seviyesinde uygulanır.
"""
import hashlib
import re
from datetime import datetime, timedelta, timezone

from core.config import CACHE_TTL_HOURS, PER_USER_HOURLY_LIMIT, KVKK_VERSION, clean_api_key, clean_model_name
from core.database import db_connection, utc_now_iso, get_meta, set_meta
from core.security import (
    unwrap_org_dek,
    encrypt_with_dek,
    decrypt_with_dek,
    encrypt_bytes_with_dek,
    decrypt_bytes_with_dek,
    hash_password,
    verify_password,
    validate_password_policy,
    build_blind_index,
    blind_token,
    tokenize_for_search,
    MAX_QUERY_TOKENS,
)

ROLES = ("Çalışan", "Uzman", "Yönetici")
STATUSES = ("Açık", "İşlemde", "Çözüldü")
CATEGORIES = ("Ağ", "Yetki", "Yazılım", "Donanım", "Süreç")
PRIORITIES = ("Yüksek", "Orta", "Düşük")
USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._\-]{2,31}$")
INDEX_VERSION = "v5-blind-subkey-1"   # tokenizer/kör indeks değişince artırılır → otomatik yeniden indeksleme
SCORE_DENOM_CAP = 6                   # uzun log yapıştırmalarında skoru haksız düşürmemek için payda tavanı


class AuthorizationError(Exception):
    """Backend rol kontrolü ihlalinde fırlatılır."""


def _parse_iso(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


class TenantRepository:
    def __init__(self, org_id: str, actor_username: str, actor_role: str, db_path: str | None = None):
        self.org_id = org_id.strip().upper()
        self.actor_username = actor_username.strip().lower()
        self.actor_role = actor_role
        self.db_path = db_path
        self._dek = self._load_org_dek()

    # ------------------------------------------------------------------ iç yardımcılar
    def _load_org_dek(self) -> bytes:
        with db_connection(self.db_path) as conn:
            row = conn.execute("SELECT wrapped_dek FROM organizations WHERE org_id = ?", (self.org_id,)).fetchone()
            if not row:
                raise ValueError("Kurum bulunamadı.")
            return unwrap_org_dek(row["wrapped_dek"])

    def _require_roles(self, allowed: tuple[str, ...]):
        if self.actor_role not in allowed:
            self.log_audit("UNAUTHORIZED_ATTEMPT", f"Gerekli: {allowed}, mevcut: {self.actor_role}")
            raise AuthorizationError(f"Bu işlem için yetkiniz yok. Gerekli rol: {', '.join(allowed)}")

    def _require_ticket(self, conn, ticket_id: int):
        """Ticket'ın bu kuruma (ve Çalışan için kendisine) ait olduğunu doğrular.
        Başka kurumun veya var olmayan kayıtlar aynı hatayı verir → kurumlar arası varlık sızıntısı olmaz."""
        if self.actor_role == "Çalışan":
            row = conn.execute(
                "SELECT * FROM tickets WHERE id = ? AND org_id = ? AND created_by = ?",
                (ticket_id, self.org_id, self.actor_username),
            ).fetchone()
        else:
            row = conn.execute("SELECT * FROM tickets WHERE id = ? AND org_id = ?", (ticket_id, self.org_id)).fetchone()
        if not row:
            raise LookupError("Kayıt bulunamadı.")
        return row

    def _active_admin_count(self, conn, excluding: str | None = None) -> int:
        q = "SELECT COUNT(*) FROM users WHERE org_id = ? AND role = 'Yönetici' AND is_active = 1"
        params: list = [self.org_id]
        if excluding:
            q += " AND username != ?"
            params.append(excluding)
        return conn.execute(q, params).fetchone()[0]

    # ------------------------------------------------------------------ audit
    def log_audit(self, action: str, detail: str = ""):
        with db_connection(self.db_path) as conn:
            conn.execute(
                "INSERT INTO audit_logs (org_id, actor, action, detail, created_at) VALUES (?, ?, ?, ?, ?)",
                (self.org_id, self.actor_username, action, detail[:300], utc_now_iso()),
            )

    def get_audit_logs(self, limit: int = 100) -> list[dict]:
        self._require_roles(("Yönetici",))
        with db_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT actor, action, detail, created_at FROM audit_logs WHERE org_id = ? ORDER BY id DESC LIMIT ?",
                (self.org_id, int(limit)),
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------ kullanıcı & KVKK
    def accept_kvkk(self):
        with db_connection(self.db_path) as conn:
            conn.execute(
                "UPDATE users SET kvkk_accepted_at = ?, kvkk_version = ? WHERE org_id = ? AND username = ?",
                (utc_now_iso(), KVKK_VERSION, self.org_id, self.actor_username),
            )
        self.log_audit("KVKK_ACCEPTED", f"Aydınlatma metni sürümü {KVKK_VERSION} onaylandı.")

    def change_own_password(self, old_password: str, new_password: str) -> tuple[bool, str]:
        ok_pwd, msg = validate_password_policy(new_password, self.actor_username)
        if not ok_pwd:
            return False, msg
        if new_password == old_password:
            return False, "Yeni parola mevcut parolayla aynı olamaz."
        with db_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT id, password_hash, salt FROM users WHERE org_id = ? AND username = ?",
                (self.org_id, self.actor_username),
            ).fetchone()
            if not row or not verify_password(old_password, row["password_hash"], row["salt"]):
                return False, "Mevcut parola hatalı."
            p_hash, salt = hash_password(new_password)
            conn.execute(
                "UPDATE users SET password_hash = ?, salt = ?, must_change_password = 0 WHERE id = ?",
                (p_hash, salt, row["id"]),
            )
        self.log_audit("PASSWORD_CHANGED", "Kullanıcı parolasını güncelledi.")
        return True, "Parolanız başarıyla güncellendi."

    def create_user(self, username: str, full_name: str, role: str, temp_password: str) -> tuple[bool, str]:
        self._require_roles(("Yönetici",))
        username = username.strip().lower()
        full_name = full_name.strip()
        if role not in ROLES:
            return False, "Geçersiz rol."
        if not USERNAME_RE.match(username):
            return False, "Kullanıcı adı 3-32 karakter olmalı; harf, rakam, nokta, tire ve alt çizgi içerebilir."
        if not (2 <= len(full_name) <= 80):
            return False, "Ad soyad 2-80 karakter olmalıdır."
        ok_pwd, msg = validate_password_policy(temp_password, username)
        if not ok_pwd:
            return False, msg
        with db_connection(self.db_path) as conn:
            if conn.execute("SELECT 1 FROM users WHERE org_id = ? AND username = ?", (self.org_id, username)).fetchone():
                return False, "Bu kullanıcı adı kurumda zaten kayıtlı."
            p_hash, salt = hash_password(temp_password)
            conn.execute(
                """
                INSERT INTO users (org_id, username, full_name, role, password_hash, salt, is_active,
                                   must_change_password, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 1, 1, ?)
                """,
                (self.org_id, username, full_name, role, p_hash, salt, utc_now_iso()),
            )
        self.log_audit("USER_CREATED", f"Yeni kullanıcı: {username} ({role})")
        return True, f"{full_name} ({role}) eklendi. İlk girişte parola değişikliği zorunludur."

    def list_users(self) -> list[dict]:
        self._require_roles(("Yönetici", "Uzman"))
        with db_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT id, username, full_name, role, is_active, must_change_password, "
                "CASE WHEN locked_until != '' AND locked_until > ? THEN 1 ELSE 0 END AS is_locked, created_at "
                "FROM users WHERE org_id = ? ORDER BY id ASC",
                (utc_now_iso(), self.org_id),
            ).fetchall()
            return [dict(r) for r in rows]

    def update_user_status_or_role(self, target_username: str, new_role: str | None = None, is_active: int | None = None):
        self._require_roles(("Yönetici",))
        target = target_username.strip().lower()
        if new_role is not None and new_role not in ROLES:
            raise ValueError("Geçersiz rol.")
        with db_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT role, is_active FROM users WHERE org_id = ? AND username = ?", (self.org_id, target)
            ).fetchone()
            if not row:
                raise ValueError("Kullanıcı bulunamadı.")
            loses_admin = row["role"] == "Yönetici" and row["is_active"] == 1 and (
                (new_role is not None and new_role != "Yönetici") or is_active == 0
            )
            if loses_admin and self._active_admin_count(conn, excluding=target) == 0:
                raise ValueError("Kurumda en az bir aktif yönetici kalmalıdır.")
            if new_role is not None:
                conn.execute("UPDATE users SET role = ? WHERE org_id = ? AND username = ?", (new_role, self.org_id, target))
            if is_active is not None:
                conn.execute("UPDATE users SET is_active = ? WHERE org_id = ? AND username = ?", (int(bool(is_active)), self.org_id, target))
        self.log_audit("USER_UPDATED", f"Hedef: {target}, rol={new_role}, aktif={is_active}")

    def admin_reset_password(self, target_username: str, temp_password: str) -> tuple[bool, str]:
        self._require_roles(("Yönetici",))
        target = target_username.strip().lower()
        ok_pwd, msg = validate_password_policy(temp_password, target)
        if not ok_pwd:
            return False, msg
        with db_connection(self.db_path) as conn:
            p_hash, salt = hash_password(temp_password)
            cur = conn.execute(
                "UPDATE users SET password_hash = ?, salt = ?, must_change_password = 1, failed_attempts = 0, "
                "locked_until = '' WHERE org_id = ? AND username = ?",
                (p_hash, salt, self.org_id, target),
            )
            if cur.rowcount != 1:
                return False, "Kullanıcı bulunamadı."
        self.log_audit("PASSWORD_RESET_BY_ADMIN", f"Hedef: {target}")
        return True, "Geçici parola atandı; kullanıcı ilk girişte değiştirmek zorunda."

    def unlock_user(self, target_username: str):
        self._require_roles(("Yönetici",))
        target = target_username.strip().lower()
        with db_connection(self.db_path) as conn:
            conn.execute(
                "UPDATE users SET failed_attempts = 0, locked_until = '' WHERE org_id = ? AND username = ?",
                (self.org_id, target),
            )
        self.log_audit("USER_UNLOCKED", f"Hedef: {target}")

    def delete_user_data_kvkk(self, target_username: str):
        """KVKK silme hakkı: hesap silinir; kayıtlar KPI bütünlüğü için anonimleştirilir
        (not, görsel, özet, çözüm ve yorum metinleri temizlenir)."""
        target = target_username.strip().lower()
        if target != self.actor_username:
            self._require_roles(("Yönetici",))
        anon = "silinen-" + hashlib.sha256(f"{self.org_id}:{target}".encode()).hexdigest()[:8]
        removed_text = encrypt_with_dek(self._dek, "[KVKK kapsamında silindi]")
        with db_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT role, is_active FROM users WHERE org_id = ? AND username = ?", (self.org_id, target)
            ).fetchone()
            if not row:
                raise ValueError("Kullanıcı bulunamadı.")
            if row["role"] == "Yönetici" and row["is_active"] == 1 and self._active_admin_count(conn, excluding=target) == 0:
                raise ValueError("Kurumdaki son aktif yönetici silinemez.")
            conn.execute(
                "UPDATE tickets SET created_by = ?, encrypted_note = '', encrypted_summary = ?, encrypted_solution = ?, "
                "encrypted_guide_ref = '', encrypted_image = NULL WHERE org_id = ? AND created_by = ?",
                (anon, removed_text, removed_text, self.org_id, target),
            )
            conn.execute("UPDATE tickets SET assigned_to = '' WHERE org_id = ? AND assigned_to = ?", (self.org_id, target))
            conn.execute(
                "UPDATE ticket_comments SET author = ?, encrypted_comment = ? WHERE org_id = ? AND author = ?",
                (anon, removed_text, self.org_id, target),
            )
            conn.execute("UPDATE pending_knowledge SET proposed_by = ? WHERE org_id = ? AND proposed_by = ?", (anon, self.org_id, target))
            conn.execute("DELETE FROM token_usage_logs WHERE org_id = ? AND username = ?", (self.org_id, target))
            conn.execute("DELETE FROM users WHERE org_id = ? AND username = ?", (self.org_id, target))
        self.log_audit("KVKK_DATA_DELETED", f"Silinen kullanıcı: {anon}")

    # ------------------------------------------------------------------ kurum AI ayarları, kota
    def update_org_ai_settings(
        self,
        api_key: str | None,
        daily_quota: int,
        clear_key: bool = False,
        model_name: str | None = None,
    ):
        """api_key boş/None ise mevcut anahtar korunur; clear_key=True ise silinir."""
        self._require_roles(("Yönetici",))
        quota = max(1, min(int(daily_quota), 100000))
        cleaned_key = clean_api_key(api_key)
        with db_connection(self.db_path) as conn:
            if clear_key:
                conn.execute("UPDATE organizations SET encrypted_api_key = '' WHERE org_id = ?", (self.org_id,))
                set_meta(conn, f"ai_last_status:{self.org_id}", "")
            elif cleaned_key:
                conn.execute(
                    "UPDATE organizations SET encrypted_api_key = ? WHERE org_id = ?",
                    (encrypt_with_dek(self._dek, cleaned_key), self.org_id),
                )
                set_meta(conn, f"ai_last_status:{self.org_id}", "")
            if model_name is not None:
                cleaned_model = clean_model_name(model_name, default="") if model_name.strip() else ""
                set_meta(conn, f"ai_model:{self.org_id}", cleaned_model)
                set_meta(conn, f"ai_last_status:{self.org_id}", "")
            conn.execute("UPDATE organizations SET daily_quota = ? WHERE org_id = ?", (quota, self.org_id))
        if clear_key or cleaned_key or model_name is not None:
            self.clear_org_cache()
        self.log_audit(
            "ORG_AI_SETTINGS_UPDATED",
            f"Kota: {quota}, anahtar silindi: {clear_key}, anahtar güncellendi: {bool(cleaned_key)}",
        )

    def get_org_ai_settings(self) -> dict:
        with db_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT encrypted_api_key, daily_quota FROM organizations WHERE org_id = ?", (self.org_id,)
            ).fetchone()
            model_override = get_meta(conn, f"ai_model:{self.org_id}", "")
            last_status = get_meta(conn, f"ai_last_status:{self.org_id}", "")
        raw_key = decrypt_with_dek(self._dek, row["encrypted_api_key"], fallback="") if row and row["encrypted_api_key"] else ""
        key = clean_api_key(raw_key)
        hint = f"…{key[-4:]}" if len(key) >= 8 else ("(tanımlı)" if key else "")
        return {
            "api_key": key,
            "api_key_hint": hint,
            "daily_quota": row["daily_quota"],
            "model_override": model_override,
            "last_ai_status": last_status,
        }

    def set_ai_connection_status(self, ok: bool, message: str, model_used: str = ""):
        """Son AI bağlantı durumunu (tek satır Türkçe teşhis) yönetici ekranı için kaydeder."""
        state = "OK" if ok else "ERR"
        clean_msg = re.sub(r"[\r\n|]+", " ", (message or "").strip())[:240]
        with db_connection(self.db_path) as conn:
            set_meta(conn, f"ai_last_status:{self.org_id}", f"{state}|{utc_now_iso()}|{model_used}|{clean_msg}")

    def set_webhook_url(self, url: str):
        from services.notify_service import validate_webhook_url   # yerel import: döngüyü önler
        self._require_roles(("Yönetici",))
        url = (url or "").strip()
        ok, msg = validate_webhook_url(url)
        if not ok:
            raise ValueError(msg)
        with db_connection(self.db_path) as conn:
            conn.execute(
                "UPDATE organizations SET encrypted_webhook_url = ? WHERE org_id = ?",
                (encrypt_with_dek(self._dek, url) if url else "", self.org_id),
            )
        self.log_audit("ORG_WEBHOOK_UPDATED", "Webhook tanımlandı" if url else "Webhook kaldırıldı")

    def get_webhook_url(self) -> str:
        with db_connection(self.db_path) as conn:
            row = conn.execute("SELECT encrypted_webhook_url FROM organizations WHERE org_id = ?", (self.org_id,)).fetchone()
        return decrypt_with_dek(self._dek, row["encrypted_webhook_url"], fallback="") if row and row["encrypted_webhook_url"] else ""

    def get_today_request_count(self) -> int:
        prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with db_connection(self.db_path) as conn:
            return conn.execute(
                "SELECT COUNT(*) FROM token_usage_logs WHERE org_id = ? AND from_cache = 0 AND created_at LIKE ?",
                (self.org_id, f"{prefix}%"),
            ).fetchone()[0]

    def get_user_requests_last_hour(self) -> int:
        since = (datetime.now(timezone.utc) - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        with db_connection(self.db_path) as conn:
            return conn.execute(
                "SELECT COUNT(*) FROM token_usage_logs WHERE org_id = ? AND username = ? AND from_cache = 0 AND created_at >= ?",
                (self.org_id, self.actor_username, since),
            ).fetchone()[0]

    def quota_block_reason(self) -> str:
        """Kurum günlük kotası veya kullanıcı saatlik limiti aşıldıysa gerekçe, aksi halde '' döner."""
        quota = self.get_org_ai_settings()["daily_quota"]
        if self.get_today_request_count() >= quota:
            return f"Günlük kurum kotası ({quota}) doldu"
        if self.get_user_requests_last_hour() >= PER_USER_HOURLY_LIMIT:
            return f"Saatlik kişisel istek limiti ({PER_USER_HOURLY_LIMIT}) doldu"
        return ""

    def log_token_usage(self, model_name: str, prompt_tokens: int, output_tokens: int, from_cache: bool = False):
        total = int(prompt_tokens) + int(output_tokens)
        with db_connection(self.db_path) as conn:
            conn.execute(
                "INSERT INTO token_usage_logs (org_id, username, model_name, prompt_tokens, output_tokens, total_tokens, from_cache, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (self.org_id, self.actor_username, model_name, int(prompt_tokens), int(output_tokens), total, 1 if from_cache else 0, utc_now_iso()),
            )

    # ------------------------------------------------------------------ bilgi bankası (kör indeks FTS5)
    def clear_org_cache(self):
        self._require_roles(("Yönetici",))
        with db_connection(self.db_path) as conn:
            conn.execute("DELETE FROM response_cache WHERE org_id = ?", (self.org_id,))

    def add_knowledge_chunks(self, source_name: str, chunks: list[str], replace: bool = True) -> int:
        """replace=True: aynı kaynak adı yeniden yüklenince eski sürümün blokları silinir (bayat bilgi kalmaz)."""
        self._require_roles(("Yönetici",))
        source_name = re.sub(r"[\r\n\x00-\x1f]+", " ", source_name or "").strip()[:200]
        clean_chunks = [c.strip() for c in chunks if len(c.strip()) >= 15]
        if not clean_chunks:
            return 0
        now = utc_now_iso()
        added = 0
        with db_connection(self.db_path) as conn:
            c = conn.cursor()
            prev_version = c.execute(
                "SELECT COALESCE(MAX(version), 0) FROM knowledge_chunks WHERE org_id = ? AND source_name = ?",
                (self.org_id, source_name),
            ).fetchone()[0]
            next_version = prev_version + 1
            if replace and prev_version > 0:
                for r in c.execute("SELECT id FROM knowledge_chunks WHERE org_id = ? AND source_name = ?", (self.org_id, source_name)).fetchall():
                    c.execute("DELETE FROM knowledge_fts WHERE org_id = ? AND chunk_id = ?", (self.org_id, r["id"]))
                c.execute("DELETE FROM knowledge_chunks WHERE org_id = ? AND source_name = ?", (self.org_id, source_name))

            for clean in clean_chunks:
                content_hash = hashlib.sha256(clean.encode("utf-8")).hexdigest()
                if c.execute("SELECT 1 FROM knowledge_chunks WHERE org_id = ? AND content_hash = ?", (self.org_id, content_hash)).fetchone():
                    continue
                c.execute(
                    "INSERT INTO knowledge_chunks (org_id, source_name, version, content_hash, encrypted_content, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (self.org_id, source_name, next_version, content_hash, encrypt_with_dek(self._dek, clean), now),
                )
                c.execute(
                    "INSERT INTO knowledge_fts (org_id, chunk_id, blind_tokens) VALUES (?, ?, ?)",
                    (self.org_id, c.lastrowid, build_blind_index(self._dek, clean)),
                )
                added += 1
        if added > 0 or prev_version > 0:
            self.clear_org_cache()
            self.log_audit("KB_DOCUMENT_ADDED", f"{source_name} (v{next_version}): {added} blok" + (" [eski sürüm değiştirildi]" if replace and prev_version else ""))
        return added

    def delete_knowledge_source(self, source_name: str) -> int:
        self._require_roles(("Yönetici",))
        with db_connection(self.db_path) as conn:
            c = conn.cursor()
            ids = [r["id"] for r in c.execute("SELECT id FROM knowledge_chunks WHERE org_id = ? AND source_name = ?", (self.org_id, source_name)).fetchall()]
            for cid in ids:
                c.execute("DELETE FROM knowledge_fts WHERE org_id = ? AND chunk_id = ?", (self.org_id, cid))
            c.execute("DELETE FROM knowledge_chunks WHERE org_id = ? AND source_name = ?", (self.org_id, source_name))
        if ids:
            self.clear_org_cache()
            self.log_audit("KB_DOCUMENT_DELETED", f"{source_name}: {len(ids)} blok silindi")
        return len(ids)

    def get_sources_summary(self) -> list[dict]:
        with db_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT source_name, MAX(version) AS version, COUNT(*) AS chunk_count, MAX(created_at) AS last_updated "
                "FROM knowledge_chunks WHERE org_id = ? GROUP BY source_name ORDER BY last_updated DESC",
                (self.org_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def reindex_knowledge(self) -> int:
        """Tüm blokların kör indeksini mevcut tokenizer ile yeniden kurar (tokenizer güncellemesi sonrası)."""
        self._require_roles(("Yönetici",))
        count = 0
        with db_connection(self.db_path) as conn:
            rows = conn.execute("SELECT id, encrypted_content FROM knowledge_chunks WHERE org_id = ?", (self.org_id,)).fetchall()
            conn.execute("DELETE FROM knowledge_fts WHERE org_id = ?", (self.org_id,))
            for r in rows:
                text = decrypt_with_dek(self._dek, r["encrypted_content"])
                if text.startswith("[Şifreli Veri Çözülemedi]"):
                    continue
                conn.execute(
                    "INSERT INTO knowledge_fts (org_id, chunk_id, blind_tokens) VALUES (?, ?, ?)",
                    (self.org_id, r["id"], build_blind_index(self._dek, text)),
                )
                count += 1
        return count

    def search_knowledge_fts(self, query_text: str, top_k: int = 3) -> list[tuple[float, str, str]]:
        """Kör indeks üzerinde BM25 araması. Skor = eşleşen sorgu kökü / min(sorgu kök sayısı, 6).
        Dönüş: [(skor, kaynak_adı, çözülmüş_metin), ...]"""
        tokens = list(dict.fromkeys(tokenize_for_search(query_text)))[:MAX_QUERY_TOKENS]
        if not tokens:
            return []
        blind = [blind_token(self._dek, t) for t in tokens]
        with db_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT kc.source_name, kc.encrypted_content, bm25(knowledge_fts) AS rank_score, f.blind_tokens "
                "FROM knowledge_fts f JOIN knowledge_chunks kc ON kc.id = f.chunk_id AND kc.org_id = f.org_id "
                "WHERE f.org_id = ? AND knowledge_fts MATCH ? ORDER BY rank_score ASC LIMIT ?",
                (self.org_id, " OR ".join(blind), top_k * 3),
            ).fetchall()

        query_set = set(blind)
        denom = max(1, min(len(query_set), SCORE_DENOM_CAP))
        scored = []
        for r in rows:
            matched = len(query_set.intersection(r["blind_tokens"].split()))
            scored.append((min(1.0, matched / denom), r["rank_score"], r["source_name"], r["encrypted_content"]))
        scored.sort(key=lambda x: (-x[0], x[1]))
        return [(round(s, 3), src, decrypt_with_dek(self._dek, enc)) for s, _, src, enc in scored[:top_k]]

    # ------------------------------------------------------------------ onaylı bilgi bankası
    def propose_knowledge_from_ticket(self, ticket_id: int, content_text: str):
        self._require_roles(("Uzman", "Yönetici"))
        if not content_text or not content_text.strip():
            raise ValueError("Öneri metni boş olamaz.")
        with db_connection(self.db_path) as conn:
            self._require_ticket(conn, ticket_id)
            conn.execute(
                "INSERT INTO pending_knowledge (org_id, ticket_id, proposed_by, encrypted_content, status, created_at) "
                "VALUES (?, ?, ?, ?, 'Beklemede', ?)",
                (self.org_id, ticket_id, self.actor_username, encrypt_with_dek(self._dek, content_text.strip()), utc_now_iso()),
            )
        self.log_audit("KB_PROPOSAL_CREATED", f"Ticket #{ticket_id} için bilgi bankası önerisi")

    def list_pending_knowledge(self) -> list[dict]:
        self._require_roles(("Yönetici",))
        with db_connection(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM pending_knowledge WHERE org_id = ? AND status = 'Beklemede' ORDER BY id DESC", (self.org_id,)
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["content"] = decrypt_with_dek(self._dek, d["encrypted_content"])
            out.append(d)
        return out

    def review_pending_knowledge(self, pending_id: int, approve: bool):
        self._require_roles(("Yönetici",))
        with db_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM pending_knowledge WHERE id = ? AND org_id = ? AND status = 'Beklemede'", (pending_id, self.org_id)
            ).fetchone()
            if not row:
                return
            new_st = "Onaylandı" if approve else "Reddedildi"
            conn.execute("UPDATE pending_knowledge SET status = ? WHERE id = ? AND org_id = ?", (new_st, pending_id, self.org_id))
            decrypted = decrypt_with_dek(self._dek, row["encrypted_content"])
        if approve:
            self.add_knowledge_chunks("Onayli_Uzman_Cozumleri", [decrypted], replace=False)
        self.log_audit("KB_PROPOSAL_REVIEWED", f"Öneri #{pending_id}: {new_st}")

    # ------------------------------------------------------------------ cache (şifreli + TTL)
    def get_cached_response(self, query_hash: str) -> str | None:
        with db_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT encrypted_response, expires_at FROM response_cache WHERE org_id = ? AND query_hash = ?",
                (self.org_id, query_hash),
            ).fetchone()
            if not row:
                return None
            if row["expires_at"] < utc_now_iso():
                conn.execute("DELETE FROM response_cache WHERE org_id = ? AND query_hash = ?", (self.org_id, query_hash))
                return None
            return decrypt_with_dek(self._dek, row["encrypted_response"])

    def save_cached_response(self, query_hash: str, response_json: str):
        exp = (datetime.now(timezone.utc) + timedelta(hours=CACHE_TTL_HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
        with db_connection(self.db_path) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO response_cache (query_hash, org_id, encrypted_response, expires_at, created_at) VALUES (?, ?, ?, ?, ?)",
                (query_hash, self.org_id, encrypt_with_dek(self._dek, response_json), exp, utc_now_iso()),
            )

    def delete_cached_response(self, query_hash: str):
        with db_connection(self.db_path) as conn:
            conn.execute("DELETE FROM response_cache WHERE org_id = ? AND query_hash = ?", (self.org_id, query_hash))

    # ------------------------------------------------------------------ ticket yaşam döngüsü
    def add_ticket(
        self,
        user_note: str,
        error_summary: str,
        category: str,
        priority: str,
        guide_ref: str,
        ai_solution: str,
        resolved_by_ai: int,
        image_bytes: bytes | None = None,
        user_feedback: str = "",
        status: str | None = None,
    ) -> int:
        """status verilmezse: YZ çözdüyse 'Çözüldü', aksi halde 'Açık'.
        Kullanıcı 'çözüldü' dediyse (fallback dahil) status='Çözüldü' açıkça verilmelidir."""
        if status is None:
            status = "Çözüldü" if int(resolved_by_ai) == 1 else "Açık"
        if status not in STATUSES:
            raise ValueError("Geçersiz durum.")
        category = category if category in CATEGORIES else "Süreç"
        priority = priority if priority in PRIORITIES else "Orta"
        user_feedback = user_feedback if user_feedback in ("", "up", "down") else ""
        now = utc_now_iso()
        resolved_at = now if status == "Çözüldü" else ""
        enc_img = encrypt_bytes_with_dek(self._dek, image_bytes) if image_bytes else None

        with db_connection(self.db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO tickets (org_id, created_by, assigned_to, created_at, updated_at, resolved_at,
                    encrypted_note, encrypted_summary, category, priority, encrypted_guide_ref, encrypted_solution,
                    encrypted_image, status, resolved_by_ai, user_feedback)
                VALUES (?, ?, '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    self.org_id, self.actor_username, now, now, resolved_at,
                    encrypt_with_dek(self._dek, user_note), encrypt_with_dek(self._dek, error_summary or "-"),
                    category, priority, encrypt_with_dek(self._dek, guide_ref), encrypt_with_dek(self._dek, ai_solution or "-"),
                    enc_img, status, int(resolved_by_ai), user_feedback,
                ),
            )
            t_id = cur.lastrowid
        self.log_audit("TICKET_CREATED", f"Ticket #{t_id} (durum={status}, YZ={resolved_by_ai})")
        return t_id

    def get_tickets(self, only_open: bool = False, limit: int = 500) -> list[dict]:
        """Çalışan yalnızca kendi kayıtlarını görür; Uzman/Yönetici kurumun tamamını.
        only_open=True: yalnızca 'Açık' ve 'İşlemde' kayıtlar (uzman kuyruğu)."""
        where = "org_id = ?"
        params: list = [self.org_id]
        if self.actor_role == "Çalışan":
            where += " AND created_by = ?"
            params.append(self.actor_username)
        if only_open:
            where += " AND status != 'Çözüldü'"
        order = "id DESC" if self.actor_role == "Çalışan" else (
            "CASE priority WHEN 'Yüksek' THEN 1 WHEN 'Orta' THEN 2 ELSE 3 END, id DESC")
        with db_connection(self.db_path) as conn:
            rows = conn.execute(f"SELECT * FROM tickets WHERE {where} ORDER BY {order} LIMIT ?", (*params, int(limit))).fetchall()
        out = []
        for r in rows:
            item = dict(r)
            item["user_note"] = decrypt_with_dek(self._dek, item["encrypted_note"])
            item["error_summary"] = decrypt_with_dek(self._dek, item["encrypted_summary"])
            item["guide_ref"] = decrypt_with_dek(self._dek, item["encrypted_guide_ref"])
            item["ai_solution"] = decrypt_with_dek(self._dek, item["encrypted_solution"])
            item["has_image"] = item["encrypted_image"] is not None
            item.pop("encrypted_image", None)
            out.append(item)
        return out

    def get_ticket_image(self, ticket_id: int) -> bytes | None:
        with db_connection(self.db_path) as conn:
            try:
                row = self._require_ticket(conn, ticket_id)
            except LookupError:
                return None
            return decrypt_bytes_with_dek(self._dek, row["encrypted_image"]) if row["encrypted_image"] else None

    def update_ticket(self, ticket_id: int, new_status: str | None = None, assigned_to: str | None = None):
        self._require_roles(("Uzman", "Yönetici"))
        if new_status is not None and new_status not in STATUSES:
            raise ValueError("Geçersiz durum.")
        now = utc_now_iso()
        with db_connection(self.db_path) as conn:
            self._require_ticket(conn, ticket_id)
            if new_status is not None:
                conn.execute(
                    "UPDATE tickets SET status = ?, updated_at = ?, resolved_at = ? WHERE id = ? AND org_id = ?",
                    (new_status, now, now if new_status == "Çözüldü" else "", ticket_id, self.org_id),
                )
            if assigned_to is not None:
                assignee = assigned_to.strip().lower()
                if assignee and not conn.execute(
                    "SELECT 1 FROM users WHERE org_id = ? AND username = ? AND is_active = 1 AND role IN ('Uzman', 'Yönetici')",
                    (self.org_id, assignee),
                ).fetchone():
                    raise ValueError("Atanan kullanıcı bu kurumda aktif bir uzman/yönetici değil.")
                conn.execute("UPDATE tickets SET assigned_to = ?, updated_at = ? WHERE id = ? AND org_id = ?", (assignee, now, ticket_id, self.org_id))
        self.log_audit("TICKET_UPDATED", f"Ticket #{ticket_id}: durum={new_status}, atanan={assigned_to}")

    def add_ticket_comment(self, ticket_id: int, comment_text: str):
        text = (comment_text or "").strip()
        if not text:
            raise ValueError("Yorum boş olamaz.")
        with db_connection(self.db_path) as conn:
            self._require_ticket(conn, ticket_id)
            conn.execute(
                "INSERT INTO ticket_comments (org_id, ticket_id, author, encrypted_comment, created_at) VALUES (?, ?, ?, ?, ?)",
                (self.org_id, ticket_id, self.actor_username, encrypt_with_dek(self._dek, text[:2000]), utc_now_iso()),
            )
        self.log_audit("TICKET_COMMENT_ADDED", f"Ticket #{ticket_id}")

    def get_ticket_comments(self, ticket_id: int) -> list[dict]:
        with db_connection(self.db_path) as conn:
            try:
                self._require_ticket(conn, ticket_id)
            except LookupError:
                return []
            rows = conn.execute(
                "SELECT author, encrypted_comment, created_at FROM ticket_comments WHERE org_id = ? AND ticket_id = ? ORDER BY id ASC",
                (self.org_id, ticket_id),
            ).fetchall()
        return [{"author": r["author"], "comment": decrypt_with_dek(self._dek, r["encrypted_comment"]), "created_at": r["created_at"]} for r in rows]

    # ------------------------------------------------------------------ KPI
    def get_kpi_stats(self) -> dict:
        self._require_roles(("Yönetici", "Uzman"))
        with db_connection(self.db_path) as conn:
            c = conn.cursor()
            q1 = lambda sql, *p: c.execute(sql, (self.org_id, *p)).fetchone()[0]   # noqa: E731
            total = q1("SELECT COUNT(*) FROM tickets WHERE org_id = ?")
            ai_resolved = q1("SELECT COUNT(*) FROM tickets WHERE org_id = ? AND resolved_by_ai = 1")
            open_tickets = q1("SELECT COUNT(*) FROM tickets WHERE org_id = ? AND status != 'Çözüldü'")
            fb_up = q1("SELECT COUNT(*) FROM tickets WHERE org_id = ? AND user_feedback = 'up'")
            fb_down = q1("SELECT COUNT(*) FROM tickets WHERE org_id = ? AND user_feedback = 'down'")
            cat_rows = [dict(r) for r in c.execute("SELECT category, COUNT(*) AS count FROM tickets WHERE org_id = ? GROUP BY category", (self.org_id,))]
            trend_rows = [dict(r) for r in c.execute("SELECT substr(created_at, 1, 10) AS day, COUNT(*) AS count FROM tickets WHERE org_id = ? GROUP BY day ORDER BY day ASC", (self.org_id,))]
            res_rows = c.execute("SELECT created_at, resolved_at FROM tickets WHERE org_id = ? AND status = 'Çözüldü' AND resolved_at != ''", (self.org_id,)).fetchall()
            guide_rows = c.execute("SELECT encrypted_guide_ref FROM tickets WHERE org_id = ? AND encrypted_guide_ref != ''", (self.org_id,)).fetchall()
            tok = c.execute(
                "SELECT COALESCE(SUM(total_tokens), 0) AS t, COALESCE(SUM(from_cache), 0) AS hits, COUNT(*) AS calls, "
                "COALESCE(SUM(CASE WHEN from_cache = 0 THEN 1 ELSE 0 END), 0) AS api_calls "
                "FROM token_usage_logs WHERE org_id = ?", (self.org_id,)).fetchone()

        durations = []
        for r in res_rows:
            try:
                durations.append(max(0.0, (_parse_iso(r["resolved_at"]) - _parse_iso(r["created_at"])).total_seconds() / 60.0))
            except Exception:
                pass
        guide_counts: dict[str, int] = {}
        for r in guide_rows:
            ref = decrypt_with_dek(self._dek, r["encrypted_guide_ref"]).strip()
            if ref and "Bulunamadı" not in ref and "Eşleşme" not in ref:
                guide_counts[ref] = guide_counts.get(ref, 0) + 1
        top_guides = sorted(guide_counts.items(), key=lambda x: -x[1])[:5]

        return {
            "total": total,
            "ai_resolved": ai_resolved,
            "ai_rate": round(ai_resolved / total * 100, 1) if total else 0.0,
            "open_tickets": open_tickets,
            "avg_resolution_min": round(sum(durations) / len(durations), 1) if durations else 0.0,
            "category_counts": cat_rows,
            "daily_trend": trend_rows,
            "total_tokens": tok["t"],
            "cache_hits": tok["hits"],
            "total_ai_calls": tok["calls"],
            "api_calls": tok["api_calls"],
            "cache_hit_rate": round(tok["hits"] / tok["calls"] * 100, 1) if tok["calls"] else 0.0,
            "avg_tokens_per_api_call": round(tok["t"] / tok["api_calls"]) if tok["api_calls"] else 0,
            "feedback_up": fb_up,
            "feedback_down": fb_down,
            "top_guides": top_guides,
        }
