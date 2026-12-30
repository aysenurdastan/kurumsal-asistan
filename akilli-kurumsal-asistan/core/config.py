"""Merkezi yapılandırma. Tüm değerler ortam değişkenlerinden (.env) okunur."""
import os
import re
import sys
from dotenv import dotenv_values, load_dotenv

_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(_BASE_DIR, ".env")
_IN_PYTEST = "pytest" in sys.modules
_PRE_ENV_GEMINI_KEY = os.environ.get("GEMINI_API_KEY")

load_dotenv(ENV_PATH)

# Test ortamında conftest.py GEMINI_API_KEY'i bilerek sildiyse .env'den geri yüklenmesini engelle
if _IN_PYTEST and _PRE_ENV_GEMINI_KEY is None:
    os.environ.pop("GEMINI_API_KEY", None)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


def clean_api_key(raw: str | None) -> str:
    """Yapıştırılan API anahtarındaki tırnak, boşluk, satır sonu, BOM ve satır içi yorumları temizler."""
    if not raw:
        return ""
    val = str(raw).replace("\ufeff", "").replace("\u200b", "").strip()
    if " #" in val or "\t#" in val:
        val = re.split(r"\s+#", val, maxsplit=1)[0].strip()
    for prefix in ("GEMINI_API_KEY=", "GOOGLE_API_KEY=", "Bearer ", "bearer "):
        if val.startswith(prefix):
            val = val[len(prefix):].strip()
    val = val.strip().strip("\"'`").strip()
    # Anahtar içine yanlışlıkla kopyalanan boşluk / satır sonlarını kaldır
    val = re.sub(r"\s+", "", val)
    return val


def clean_model_name(raw: str | None, default: str = DEFAULT_GEMINI_MODEL) -> str:
    """Model adındaki yorum, tırnak, boşluk ve 'models/' önekini temizler."""
    if not raw:
        return default
    val = str(raw).replace("\ufeff", "").strip()
    if "#" in val:
        val = val.split("#", 1)[0].strip()
    val = val.strip("\"'`").strip()
    if val.startswith("models/"):
        val = val[len("models/"):].strip()
    return val or default


def get_live_gemini_env() -> tuple[str, str]:
    """Uygulama yeniden başlatılmadan .env ve ortam değişkenlerindeki güncel anahtar ve modeli okur."""
    file_vals = {}
    if not _IN_PYTEST and os.path.isfile(ENV_PATH):
        try:
            file_vals = dotenv_values(ENV_PATH) or {}
        except OSError:
            file_vals = {}
    env_key = clean_api_key(os.environ.get("GEMINI_API_KEY") or file_vals.get("GEMINI_API_KEY") or "")
    raw_model = file_vals.get("GEMINI_MODEL") or os.environ.get("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL
    return env_key, clean_model_name(raw_model, default=DEFAULT_GEMINI_MODEL)


def _int_env(name: str, default: int) -> int:
    try:
        raw = os.getenv(name, str(default)).split("#", 1)[0].strip()
        return int(raw)
    except ValueError:
        return default


def _bool_env(name: str, default: bool) -> bool:
    default_raw = "true" if default else "false"
    return os.getenv(name, default_raw).split("#", 1)[0].strip().lower() in ("1", "true", "yes")


DEBUG_MODE = _bool_env("DEBUG", False)
REQUIRE_INVITE_CODE = _bool_env("REQUIRE_INVITE_CODE", False)
ENABLE_DEMO_MODE = _bool_env("ENABLE_DEMO_MODE", True)

# --- AI ---
GEMINI_MODEL = clean_model_name(os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL))
GLOBAL_GEMINI_API_KEY = clean_api_key(os.getenv("GEMINI_API_KEY", ""))
MAX_INPUT_CHARS = _int_env("MAX_INPUT_CHARS", 2000)          # kullanıcı metni için token tavanı
DEFAULT_DAILY_QUOTA = _int_env("DEFAULT_DAILY_QUOTA", 100)   # kurum başı günlük AI isteği
PER_USER_HOURLY_LIMIT = _int_env("PER_USER_HOURLY_LIMIT", 20)  # kullanıcı başı saatlik AI isteği
CACHE_TTL_HOURS = _int_env("CACHE_TTL_HOURS", 24)

# --- Oturum / KVKK ---
SESSION_TIMEOUT_MIN = _int_env("SESSION_TIMEOUT_MIN", 30)
KVKK_VERSION = os.getenv("KVKK_VERSION", "2026-12").split("#", 1)[0].strip()
TICKET_RETENTION_DAYS = _int_env("TICKET_RETENTION_DAYS", 0)      # 0 = otomatik silme kapalı
TOKEN_LOG_RETENTION_DAYS = _int_env("TOKEN_LOG_RETENTION_DAYS", 180)

# --- Depolama ---
DB_PATH = os.getenv("DB_PATH", os.path.join("data", "kurumsal_asistan.db"))
MASTER_KEY_FILE = os.getenv("MASTER_KEY_FILE", os.path.join("data", ".master.key"))
