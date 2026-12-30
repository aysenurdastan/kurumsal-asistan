import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from core.config import DB_PATH


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def db_connection(db_path: str | None = None):
    target = db_path or DB_PATH
    os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
    conn = sqlite3.connect(target, timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_column(cursor, table: str, column: str, ddl: str):
    """v3 → v4 geçişi için eksik sütunu ekler (yalnızca sabit tablo/sütun adlarıyla çağrılır)."""
    cols = {r[1] for r in cursor.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def init_schema(db_path: str | None = None):
    with db_connection(db_path) as conn:
        c = conn.cursor()

        c.execute("""
            CREATE TABLE IF NOT EXISTS organizations (
                org_id TEXT PRIMARY KEY,
                org_name TEXT NOT NULL,
                wrapped_dek TEXT NOT NULL,
                encrypted_api_key TEXT DEFAULT '',
                encrypted_webhook_url TEXT DEFAULT '',
                daily_quota INTEGER NOT NULL DEFAULT 100,
                created_at TEXT NOT NULL
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id TEXT NOT NULL,
                username TEXT NOT NULL,
                full_name TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('Çalışan', 'Uzman', 'Yönetici')),
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                must_change_password INTEGER NOT NULL DEFAULT 0,
                kvkk_accepted_at TEXT DEFAULT '',
                kvkk_version TEXT DEFAULT '',
                failed_attempts INTEGER NOT NULL DEFAULT 0,
                locked_until TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                UNIQUE(org_id, username),
                FOREIGN KEY (org_id) REFERENCES organizations(org_id) ON DELETE CASCADE
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS knowledge_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id TEXT NOT NULL,
                source_name TEXT NOT NULL,
                version INTEGER NOT NULL DEFAULT 1,
                content_hash TEXT NOT NULL,
                encrypted_content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (org_id) REFERENCES organizations(org_id) ON DELETE CASCADE
            )
        """)

        # FTS5: yalnızca HMAC kör indeks token'ları (düz metin yok)
        c.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(
                org_id UNINDEXED,
                chunk_id UNINDEXED,
                blind_tokens
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS pending_knowledge (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id TEXT NOT NULL,
                ticket_id INTEGER,
                proposed_by TEXT NOT NULL,
                encrypted_content TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Beklemede' CHECK(status IN ('Beklemede', 'Onaylandı', 'Reddedildi')),
                created_at TEXT NOT NULL,
                FOREIGN KEY (org_id) REFERENCES organizations(org_id) ON DELETE CASCADE
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id TEXT NOT NULL,
                created_by TEXT NOT NULL,
                assigned_to TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                resolved_at TEXT DEFAULT '',
                encrypted_note TEXT DEFAULT '',
                encrypted_summary TEXT NOT NULL,
                category TEXT NOT NULL,
                priority TEXT NOT NULL,
                encrypted_guide_ref TEXT DEFAULT '',
                encrypted_solution TEXT NOT NULL,
                encrypted_image BLOB DEFAULT NULL,
                status TEXT NOT NULL DEFAULT 'Açık' CHECK(status IN ('Açık', 'İşlemde', 'Çözüldü')),
                resolved_by_ai INTEGER NOT NULL DEFAULT 0,
                user_feedback TEXT DEFAULT '' CHECK(user_feedback IN ('', 'up', 'down')),
                FOREIGN KEY (org_id) REFERENCES organizations(org_id) ON DELETE CASCADE
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS ticket_comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id TEXT NOT NULL,
                ticket_id INTEGER NOT NULL,
                author TEXT NOT NULL,
                encrypted_comment TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (ticket_id) REFERENCES tickets(id) ON DELETE CASCADE,
                FOREIGN KEY (org_id) REFERENCES organizations(org_id) ON DELETE CASCADE
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS response_cache (
                query_hash TEXT NOT NULL,
                org_id TEXT NOT NULL,
                encrypted_response TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL,
                PRIMARY KEY (org_id, query_hash),
                FOREIGN KEY (org_id) REFERENCES organizations(org_id) ON DELETE CASCADE
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS token_usage_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id TEXT NOT NULL,
                username TEXT NOT NULL,
                model_name TEXT NOT NULL,
                prompt_tokens INTEGER NOT NULL DEFAULT 0,
                output_tokens INTEGER NOT NULL DEFAULT 0,
                total_tokens INTEGER NOT NULL DEFAULT 0,
                from_cache INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (org_id) REFERENCES organizations(org_id) ON DELETE CASCADE
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                org_id TEXT NOT NULL,
                actor TEXT NOT NULL,
                action TEXT NOT NULL,
                detail TEXT DEFAULT '',
                created_at TEXT NOT NULL
            )
        """)

        # Tek kullanımlık, süreli, hash'li kurum davet kodları (platform operatörü üretir)
        c.execute("""
            CREATE TABLE IF NOT EXISTS invite_codes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code_hash TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                used_at TEXT DEFAULT '',
                used_by_org TEXT DEFAULT ''
            )
        """)

        # Tarayıcı yenilemelerinde oturumu koruyan süreli oturum tablosu
        c.execute("""
            CREATE TABLE IF NOT EXISTS user_sessions (
                token TEXT PRIMARY KEY,
                org_id TEXT,
                username TEXT,
                expires_at TEXT,
                created_at TEXT
            )
        """)

        c.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")

        # v3 → v4 geçiş sütunları
        _ensure_column(c, "organizations", "encrypted_webhook_url", "TEXT DEFAULT ''")
        _ensure_column(c, "users", "kvkk_version", "TEXT DEFAULT ''")

        c.execute("CREATE INDEX IF NOT EXISTS idx_users_org ON users(org_id);")
        c.execute("CREATE INDEX IF NOT EXISTS idx_user_sessions_exp ON user_sessions(expires_at);")
        c.execute("CREATE INDEX IF NOT EXISTS idx_chunks_org ON knowledge_chunks(org_id, source_name);")
        c.execute("CREATE INDEX IF NOT EXISTS idx_chunks_hash ON knowledge_chunks(org_id, content_hash);")
        c.execute("CREATE INDEX IF NOT EXISTS idx_tickets_org ON tickets(org_id, status, created_by);")
        c.execute("CREATE INDEX IF NOT EXISTS idx_comments_ticket ON ticket_comments(org_id, ticket_id);")
        c.execute("CREATE INDEX IF NOT EXISTS idx_tokens_org_date ON token_usage_logs(org_id, created_at);")
        c.execute("CREATE INDEX IF NOT EXISTS idx_tokens_user ON token_usage_logs(org_id, username, created_at);")
        c.execute("CREATE INDEX IF NOT EXISTS idx_audit_org ON audit_logs(org_id, created_at);")


def get_meta(conn, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_meta(conn, key: str, value: str):
    conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, value))
