"""Kriptografi, parola, arama normalizasyonu, görsel gizliliği ve girdi temizleme yardımcıları."""
import os
import re
import io
import html
import hmac
import zipfile
import hashlib
import secrets
from PIL import Image, ImageDraw, ImageOps
from cryptography.fernet import Fernet, MultiFernet
from core.config import MASTER_KEY_FILE

# DoS / Decompression Bomb koruması
Image.MAX_IMAGE_PIXELS = 25_000_000

MAX_IMAGE_SIZE_MB = 5
MAX_DOC_SIZE_MB = 10
MAX_DOCX_UNCOMPRESSED_MB = 60
ALLOWED_DOC_EXTS = {"pdf", "txt", "docx", "md"}

IMAGE_SIGNATURES = (
    b"\x89PNG\r\n\x1a\n",  # PNG
    b"\xff\xd8\xff",          # JPEG
)


# ======================= XSS / MARKDOWN / PROMPT TEMİZLİĞİ =======================
def safe_html(text) -> str:
    """Dinamik metni HTML-escape eder (unsafe_allow_html kullanılan her yerde zorunlu)."""
    if text is None:
        return ""
    return html.escape(str(text), quote=True)


_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]()#+\-.!|>~<$])")


def escape_markdown(text) -> str:
    """Kullanıcı/AI metnini st.markdown içinde bağlantı, görsel ve biçim enjeksiyonuna karşı etkisizleştirir."""
    if text is None:
        return ""
    return _MD_SPECIAL.sub(r"\\\1", str(text))


_PROMPT_TAG_RE = re.compile(r"</?\s*(USER_INPUT|ORG_KNOWLEDGE|SYSTEM|INSTRUCTIONS?)\s*>", re.IGNORECASE)


def sanitize_prompt_text(text: str) -> str:
    """Prompt sınırlayıcı etiketlerini taklit eden kullanıcı/kılavuz metinlerini temizler."""
    if not text:
        return ""
    return _PROMPT_TAG_RE.sub("", text)


# ======================= ANA ANAHTAR (KEK) & KURUM ANAHTARI (DEK) =======================
def _build_fernets(raw_keys: list[bytes]) -> MultiFernet:
    try:
        return MultiFernet([Fernet(k) for k in raw_keys])
    except (ValueError, TypeError) as exc:
        raise ValueError(
            "Ana şifreleme anahtarı geçersiz. `python scripts/generate_master_key.py` ile yeni bir anahtar üretin."
        ) from exc


def master_key_source() -> str:
    """'env' (önerilen) veya 'file' (yalnızca geliştirme) döner."""
    return "env" if os.getenv("MASTER_ENCRYPTION_KEYS", "").strip() else "file"


def get_master_fernet() -> MultiFernet:
    """Anahtar rotasyonu destekli MultiFernet (KEK). İlk anahtar şifreler, hepsi çözer."""
    env_keys = os.getenv("MASTER_ENCRYPTION_KEYS", "").strip()
    if env_keys:
        return _build_fernets([k.strip().encode("utf-8") for k in env_keys.split(",") if k.strip()])

    os.makedirs(os.path.dirname(MASTER_KEY_FILE) or ".", exist_ok=True)
    if os.path.exists(MASTER_KEY_FILE):
        with open(MASTER_KEY_FILE, "rb") as f:
            raw = f.read().strip()
        return _build_fernets([k.strip() for k in raw.split(b",") if k.strip()])

    key = Fernet.generate_key()
    fd = os.open(MASTER_KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(key)
    return _build_fernets([key])


def generate_org_dek() -> tuple[bytes, str]:
    dek = Fernet.generate_key()
    wrapped_dek = get_master_fernet().encrypt(dek).decode("utf-8")
    return dek, wrapped_dek


def unwrap_org_dek(wrapped_dek: str) -> bytes:
    return get_master_fernet().decrypt(wrapped_dek.encode("utf-8"))


def rotate_wrapped_dek(wrapped_dek: str) -> str:
    """Sarılı DEK'i ana anahtar listesindeki ilk (yeni) anahtarla yeniden şifreler."""
    return get_master_fernet().rotate(wrapped_dek.encode("utf-8")).decode("utf-8")


def encrypt_with_dek(dek: bytes, plain_text: str) -> str:
    if not plain_text:
        return ""
    return Fernet(dek).encrypt(plain_text.encode("utf-8")).decode("utf-8")


DECRYPT_ERROR_PLACEHOLDER = "[Şifreli Veri Çözülemedi]"


def decrypt_with_dek(dek: bytes, cipher_text: str, *, fallback: str = DECRYPT_ERROR_PLACEHOLDER) -> str:
    if not cipher_text:
        return ""
    try:
        return Fernet(dek).decrypt(cipher_text.encode("utf-8")).decode("utf-8")
    except Exception:
        return fallback


def encrypt_bytes_with_dek(dek: bytes, raw_bytes: bytes) -> bytes:
    if not raw_bytes:
        return b""
    return Fernet(dek).encrypt(raw_bytes)


def decrypt_bytes_with_dek(dek: bytes, cipher_bytes: bytes) -> bytes:
    if not cipher_bytes:
        return b""
    return Fernet(dek).decrypt(cipher_bytes)


# ======================= PAROLA (scrypt, parametreleri hash içinde saklanır) =======================
SCRYPT_LOG_N = 16   # N = 65536 (64 MiB)
SCRYPT_R = 8
SCRYPT_P = 2        # OWASP: N=2^16, r=8, p=2 eşdeğer güçte alternatiflerden biridir
_SCRYPT_MAXMEM = 256 * 1024 * 1024
LEGACY_V3_PARAMS = (14, 8, 1)   # v3: N=16384, r=8, p=1, düz hex


def _scrypt_hex(password: str, salt: str, log_n: int, r: int, p: int) -> str:
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt.encode("utf-8"),
        n=2 ** log_n,
        r=r,
        p=p,
        dklen=32,
        maxmem=_SCRYPT_MAXMEM,
    ).hex()


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    """`s1$logN$r$p$hex` biçiminde hash üretir; parametre yükseltmeleri eski hash'leri bozmaz."""
    if salt is None:
        salt = secrets.token_hex(16)
    digest = _scrypt_hex(password, salt, SCRYPT_LOG_N, SCRYPT_R, SCRYPT_P)
    return f"s1${SCRYPT_LOG_N}${SCRYPT_R}${SCRYPT_P}${digest}", salt


def _parse_hash(stored: str) -> tuple[int, int, int, str]:
    if stored.startswith("s1$"):
        _, ln, r, p, digest = stored.split("$", 4)
        return int(ln), int(r), int(p), digest
    return (*LEGACY_V3_PARAMS, stored)


def verify_password(password: str, stored_hash: str, salt: str) -> bool:
    try:
        ln, r, p, digest = _parse_hash(stored_hash)
        computed = _scrypt_hex(password, salt, ln, r, p)
    except Exception:
        return False
    return hmac.compare_digest(computed, digest)


def password_needs_rehash(stored_hash: str) -> bool:
    try:
        ln, r, p, _ = _parse_hash(stored_hash)
    except Exception:
        return True
    return (ln, r, p) != (SCRYPT_LOG_N, SCRYPT_R, SCRYPT_P)


_DUMMY: dict = {}


def burn_password_time(password: str):
    """Var olmayan kullanıcıda da scrypt süresi harcayarak zamanlama farkıyla kullanıcı tespitini zorlaştırır."""
    if not _DUMMY:
        _DUMMY["hash"], _DUMMY["salt"] = hash_password("dummy-password-for-timing")
    verify_password(password, _DUMMY["hash"], _DUMMY["salt"])


_COMMON_PASSWORDS = {
    "password1", "parola123", "sifre123", "qwerty123", "admin1234", "12345678a",
    "abcd1234", "password123", "welcome1", "kurum1234",
}


def validate_password_policy(password: str, username: str = "") -> tuple[bool, str]:
    if len(password) < 8:
        return False, "Parola en az 8 karakter olmalıdır."
    if len(password) > 128:
        return False, "Parola en fazla 128 karakter olabilir."
    if not re.search(r"[A-ZÇĞİÖŞÜ]", password):
        return False, "Parola en az bir büyük harf içermelidir."
    if not re.search(r"[a-zçğıöşü]", password):
        return False, "Parola en az bir küçük harf içermelidir."
    if not re.search(r"\d", password):
        return False, "Parola en az bir rakam içermelidir."
    if password.lower() in _COMMON_PASSWORDS:
        return False, "Bu parola çok yaygın; lütfen daha özgün bir parola seçin."
    if username and len(username) >= 3 and username.lower() in password.lower():
        return False, "Parola kullanıcı adınızı içeremez."
    return True, "Geçerli parola."


# ======================= TÜRKÇE NORMALİZASYON & KÖR İNDEKS =======================
def normalize_turkish(text: str) -> str:
    """Türkçe İ/I bozulmasını önler, küçük harfe çevirir ve ASCII'ye katlar (arama tutarlılığı için)."""
    if not text:
        return ""
    for src, dst in {"İ": "i", "I": "ı", "Ğ": "ğ", "Ü": "ü", "Ş": "ş", "Ö": "ö", "Ç": "ç"}.items():
        text = text.replace(src, dst)
    text = text.lower()
    return text.translate(str.maketrans("çğıöşü", "cgiosu"))


# Gürültü kelimeleri (ASCII-katlanmış): sorgu skorunu şişirmesin / indekste yer kaplamasın
_STOPWORDS = {
    "ve", "ile", "icin", "bir", "bu", "su", "da", "de", "ki", "mi", "mu", "ama", "ancak", "fakat", "gibi",
    "kadar", "daha", "cok", "ne", "nasil", "neden", "var", "yok", "olan", "olarak", "oldu", "olur", "olmus",
    "ben", "biz", "siz", "sen", "beni", "bana", "bize", "benim", "bizim", "sizin", "onu", "ona", "bunu",
    "sonra", "once", "hala", "artik", "sadece", "yine", "tekrar", "biraz", "bile", "veya", "ya", "hem",
    "sabah", "aksam", "lutfen", "merhaba", "selam", "tesekkur", "tesekkurler", "rica", "yardim", "yardimci",
    "musunuz", "misiniz", "olabilir", "gerekiyor", "yapmam", "yapmaliyim", "istiyorum", "geldim", "actim",
    "yaziyor", "diyor", "gosteriyor", "cikiyor", "aliyorum", "veriyor", "geliyor", "gorunuyor",
}
# Çok genel teknik kelimeler: her kılavuzda geçtiği için tek başına eşleşme sayılmaz
_GENERIC_WORDS = [
    "hata", "hatasi", "hatayi", "hatalar", "sorun", "sorunu", "sorunum", "sorunlar", "problem", "ariza",
    "uyari", "uyarisi", "mesaj", "mesaji", "ekran", "ekrani", "calisiyor", "bilgisayar", "bilgisayarim",
]
_SHORT_KEEP = {"ag", "pc", "ip", "vm", "ad", "ui", "bt", "os"}
_STOP_STEMS = {w[:5] if len(w) > 5 else w for w in _GENERIC_WORDS}
MAX_QUERY_TOKENS = 24


def _stem(word: str) -> str:
    return word[:5] if len(word) > 5 else word


def tokenize_for_search(text: str) -> list[str]:
    """Normalizasyon + stopword temizliği + 5 karakterlik önek (kök) token listesi."""
    norm = normalize_turkish(text)
    tokens = []
    for w in re.findall(r"[a-z0-9]{2,}", norm):
        if w in _STOPWORDS:
            continue
        if len(w) == 2 and not w.isdigit() and w not in _SHORT_KEEP:
            continue
        st = _stem(w)
        if st in _STOP_STEMS:
            continue
        tokens.append(st)
    return tokens


_BLIND_INDEX_KEY_INFO = b"kurumsal-asistan:blind-index:v1"


def derive_blind_index_key(dek: bytes) -> bytes:
    """DEK'ten kör indeksleme için ayrı bir 32 baytlık HMAC alt anahtarı türetir (anahtar ayrımı)."""
    return hmac.digest(dek, _BLIND_INDEX_KEY_INFO, "sha256")


def blind_token(dek: bytes, token: str) -> str:
    subkey = derive_blind_index_key(dek)
    digest = hmac.digest(subkey, token.encode("utf-8"), "sha256").hex()[:16]
    return f"t{digest}"


def build_blind_index(dek: bytes, text: str) -> str:
    """Her kök kelimeyi DEK'ten türetilmiş alt anahtarla HMAC'leyip FTS5 için kör token dizisine çevirir (düz metin yok)."""
    subkey = derive_blind_index_key(dek)
    return " ".join(
        f"t{hmac.digest(subkey, t.encode('utf-8'), 'sha256').hex()[:16]}"
        for t in tokenize_for_search(text)
    )


def compute_query_hash(org_id: str, text_fingerprint: str) -> str:
    raw = f"{org_id.strip().upper()}::{normalize_turkish(text_fingerprint).strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


# ======================= DOSYA DOĞRULAMA =======================
def validate_uploaded_image_bytes(filename: str, raw_bytes: bytes) -> tuple[bool, str]:
    if not raw_bytes:
        return False, "Görsel verisi boş."
    if len(raw_bytes) / (1024 * 1024) > MAX_IMAGE_SIZE_MB:
        return False, f"Görsel boyutu {MAX_IMAGE_SIZE_MB} MB sınırını aşıyor."
    if not any(raw_bytes.startswith(sig) for sig in IMAGE_SIGNATURES):
        return False, "Geçersiz dosya içeriği. Yalnızca gerçek PNG veya JPEG görseller kabul edilir."
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
    except Exception:
        return False, "Görsel dosyası bozuk veya çok büyük çözünürlüklü."
    return True, "Doğrulandı."


def validate_uploaded_doc_bytes(filename: str, raw_bytes: bytes) -> tuple[bool, str]:
    if not raw_bytes:
        return False, "Doküman boş."
    if "." not in filename:
        return False, "Geçersiz dosya adı."
    ext = filename.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_DOC_EXTS:
        return False, "Yalnızca PDF, DOCX, TXT ve MD kurumsal dokümanlar yüklenebilir."
    if len(raw_bytes) / (1024 * 1024) > MAX_DOC_SIZE_MB:
        return False, f"Doküman boyutu {MAX_DOC_SIZE_MB} MB sınırını aşıyor."
    if ext == "pdf" and not raw_bytes.startswith(b"%PDF"):
        return False, "Dosya içeriği geçerli bir PDF değil."
    if ext == "docx":
        if not raw_bytes.startswith(b"PK"):
            return False, "Dosya içeriği geçerli bir DOCX değil."
        try:
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                total = sum(i.file_size for i in zf.infolist())
                if total > MAX_DOCX_UNCOMPRESSED_MB * 1024 * 1024:
                    return False, "DOCX içeriği açıldığında aşırı büyük (zip bomb şüphesi)."
                if "word/document.xml" not in zf.namelist():
                    return False, "Dosya içeriği geçerli bir DOCX değil."
        except zipfile.BadZipFile:
            return False, "Dosya içeriği geçerli bir DOCX değil."
    return True, "Doğrulandı."


# ======================= GÖRSEL GİZLİLİĞİ =======================
def sanitize_and_compress_image(raw_bytes: bytes, max_width: int = 1024) -> Image.Image:
    """EXIF yönünü düzeltir, küçültür, şeffaflığı beyaza birleştirir ve metadata'sız temiz kopya döndürür."""
    with Image.open(io.BytesIO(raw_bytes)) as img:
        img = ImageOps.exif_transpose(img)
        if img.width > max_width:
            ratio = max_width / float(img.width)
            img = img.resize((max_width, max(1, int(img.height * ratio))), Image.Resampling.LANCZOS)

        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            bg = Image.new("RGB", img.size, (255, 255, 255))
            rgba = img.convert("RGBA")
            bg.paste(rgba, mask=rgba.split()[-1])
            clean_img = bg
        else:
            clean_img = img.convert("RGB")

        buf = io.BytesIO()
        clean_img.save(buf, format="PNG")
        buf.seek(0)
        return Image.open(buf).copy()


def apply_solid_redaction(
    image: Image.Image,
    top_pct: int = 0,
    bottom_pct: int = 0,
    box_coords: tuple[int, int, int, int] | None = None,
) -> Image.Image:
    """Geri döndürülemez düz siyah kutu sansürü: üst şerit, alt şerit ve isteğe bağlı dikdörtgen (% cinsinden)."""
    img_copy = image.copy()
    draw = ImageDraw.Draw(img_copy)
    w, h = img_copy.size

    if top_pct > 0:
        top_h = int(h * (top_pct / 100.0))
        if top_h > 0:
            draw.rectangle([0, 0, w, top_h], fill=(0, 0, 0))
    if bottom_pct > 0:
        bot_y = int(h * (1.0 - (bottom_pct / 100.0)))
        if bot_y < h:
            draw.rectangle([0, bot_y, w, h], fill=(0, 0, 0))
    if box_coords:
        x1_p, y1_p, x2_p, y2_p = box_coords
        x1, x2 = sorted([int(w * x1_p / 100.0), int(w * x2_p / 100.0)])
        y1, y2 = sorted([int(h * y1_p / 100.0), int(h * y2_p / 100.0)])
        if x2 > x1 and y2 > y1:
            draw.rectangle([x1, y1, x2, y2], fill=(0, 0, 0))
    return img_copy


def apply_ai_box_redaction(
    image: Image.Image,
    boxes: list[tuple[float, float, float, float] | list[float]] | None,
    padding_px: int = 6,
) -> tuple[Image.Image, int]:
    """0-1000 normalize [ymin, xmin, ymax, xmax] kutularını gerçek (width, height) boyutuna çevirir,
    her kenara ~padding_px güvenlik payı ekler ve PIL.ImageDraw ile tam siyah dikdörtgenle kapatır."""
    img_copy = image.copy().convert("RGB")
    if not boxes:
        return img_copy, 0
    draw = ImageDraw.Draw(img_copy)
    w, h = img_copy.size
    pad = max(0, int(padding_px))
    applied = 0
    for item in boxes:
        if not isinstance(item, (list, tuple)) or len(item) != 4:
            continue
        try:
            ymin, xmin, ymax, xmax = (float(v) for v in item)
        except (TypeError, ValueError):
            continue
        ymin, ymax = sorted((max(0.0, min(1000.0, ymin)), max(0.0, min(1000.0, ymax))))
        xmin, xmax = sorted((max(0.0, min(1000.0, xmin)), max(0.0, min(1000.0, xmax))))
        if ymax <= ymin or xmax <= xmin:
            continue
        x1 = max(0, int(round((xmin / 1000.0) * w)) - pad)
        y1 = max(0, int(round((ymin / 1000.0) * h)) - pad)
        x2 = min(w, int(round((xmax / 1000.0) * w)) + pad)
        y2 = min(h, int(round((ymax / 1000.0) * h)) + pad)
        if x2 > x1 and y2 > y1:
            draw.rectangle([x1, y1, x2, y2], fill=(0, 0, 0))
            applied += 1
    return img_copy, applied


MAX_PEN_STROKES = 400
MAX_POINTS_PER_STROKE = 3000


def apply_pen_strokes_redaction(image: Image.Image, strokes: list[dict] | None) -> Image.Image:
    """Kullanıcının fare/dokunmatik ile çizdiği normalize siyah kalem darbelerini görsele kalıcı birleştirir.

    Her stroke: {"w": normalize_kalinlik (0..0.25), "pts": [[nx, ny], ...]} (nx, ny: 0..1).
    """
    img_copy = image.copy().convert("RGB")
    if not strokes or not isinstance(strokes, list):
        return img_copy
    draw = ImageDraw.Draw(img_copy)
    w, h = img_copy.size

    for stroke in strokes[:MAX_PEN_STROKES]:
        if not isinstance(stroke, dict):
            continue
        raw_pts = stroke.get("pts")
        if not isinstance(raw_pts, list) or not raw_pts:
            continue
        try:
            norm_w = float(stroke.get("w", 0.025))
        except (TypeError, ValueError):
            norm_w = 0.025
        norm_w = max(0.003, min(0.25, norm_w))
        px_w = max(2, int(round(norm_w * w)))
        radius = px_w / 2.0

        pixel_pts: list[tuple[int, int]] = []
        for pt in raw_pts[:MAX_POINTS_PER_STROKE]:
            if not isinstance(pt, (list, tuple)) or len(pt) < 2:
                continue
            try:
                nx = max(0.0, min(1.0, float(pt[0])))
                ny = max(0.0, min(1.0, float(pt[1])))
            except (TypeError, ValueError):
                continue
            pixel_pts.append((int(round(nx * w)), int(round(ny * h))))

        if not pixel_pts:
            continue
        if len(pixel_pts) >= 2:
            draw.line(pixel_pts, fill=(0, 0, 0), width=px_w, joint="curve")
        for px, py in pixel_pts:
            draw.ellipse([px - radius, py - radius, px + radius, py + radius], fill=(0, 0, 0))
    return img_copy


def image_to_compressed_jpeg_bytes(image: Image.Image, quality: int = 75) -> bytes:
    buf = io.BytesIO()
    image.convert("RGB").save(buf, format="JPEG", quality=quality, optimize=True)
    return buf.getvalue()
