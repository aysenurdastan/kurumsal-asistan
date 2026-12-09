"""Merkezi yapılandırma. Tüm değerler ortam değişkenlerinden (.env) okunur."""
import os
from dotenv import load_dotenv

load_dotenv()


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)).strip())
    except ValueError:
        return default


DEBUG_MODE = os.getenv("DEBUG", "false").strip().lower() in ("1", "true", "yes")

# --- AI ---
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
GLOBAL_GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
MAX_INPUT_CHARS = _int_env("MAX_INPUT_CHARS", 2000)          # kullanıcı metni için token tavanı
DEFAULT_DAILY_QUOTA = _int_env("DEFAULT_DAILY_QUOTA", 100)   # kurum başı günlük AI isteği
PER_USER_HOURLY_LIMIT = _int_env("PER_USER_HOURLY_LIMIT", 20)  # kullanıcı başı saatlik AI isteği
CACHE_TTL_HOURS = _int_env("CACHE_TTL_HOURS", 24)

# --- Oturum / KVKK ---
SESSION_TIMEOUT_MIN = _int_env("SESSION_TIMEOUT_MIN", 30)
KVKK_VERSION = os.getenv("KVKK_VERSION", "2026-12").strip()
TICKET_RETENTION_DAYS = _int_env("TICKET_RETENTION_DAYS", 0)      # 0 = otomatik silme kapalı
TOKEN_LOG_RETENTION_DAYS = _int_env("TOKEN_LOG_RETENTION_DAYS", 180)

# --- Depolama ---
DB_PATH = os.getenv("DB_PATH", os.path.join("data", "kurumsal_asistan.db"))
MASTER_KEY_FILE = os.getenv("MASTER_KEY_FILE", os.path.join("data", ".master.key"))
