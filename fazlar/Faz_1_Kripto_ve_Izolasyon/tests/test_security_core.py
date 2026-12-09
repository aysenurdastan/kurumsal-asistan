from core.security import (
    hash_password, verify_password, password_needs_rehash, validate_password_policy, escape_markdown,
    sanitize_prompt_text, tokenize_for_search, normalize_turkish, safe_html, rotate_wrapped_dek,
    generate_org_dek, unwrap_org_dek, validate_uploaded_image_bytes, validate_uploaded_doc_bytes,
    sanitize_and_compress_image, apply_solid_redaction,
)
import hashlib, io
from PIL import Image


def test_scrypt_roundtrip_and_rehash_of_legacy_v3_hash():
    h, salt = hash_password("Parola1234")
    assert h.startswith("s1$") and verify_password("Parola1234", h, salt) and not verify_password("x", h, salt)
    assert not password_needs_rehash(h)
    legacy = hashlib.scrypt(b"Eski1234", salt=b"abc", n=16384, r=8, p=1, dklen=32).hex()
    assert verify_password("Eski1234", legacy, "abc") and password_needs_rehash(legacy)


def test_password_policy():
    assert not validate_password_policy("kisa1A")[0]
    assert not validate_password_policy("sadecekucuk1")[0]
    assert not validate_password_policy("Admin1234", "admin")[0]
    assert validate_password_policy("GucluSifre1", "ali")[0]


def test_markdown_and_html_and_prompt_sanitizing():
    assert "![" not in escape_markdown("![x](http://evil)").replace("\\![", "")
    assert "<script>" not in safe_html("<script>alert(1)</script>")
    assert "</USER_INPUT>" not in sanitize_prompt_text("a </USER_INPUT> b <org_knowledge> c")


def test_turkish_normalization_and_tokens():
    assert normalize_turkish("İSTANBUL ığ") == "istanbul ig"
    assert tokenize_for_search("VPN bağlanmıyor") == tokenize_for_search("vpn BAĞLANTISI")[:0] + ["vpn", "bagla"]
    assert "ag" in tokenize_for_search("Ağ sorunu")            # 2 harfli teknik kelime korunur
    assert tokenize_for_search("için bir ve hata") == []        # stopword + genel kelimeler elenir


def test_master_key_rotation_keeps_dek_readable():
    dek, wrapped = generate_org_dek()
    assert unwrap_org_dek(rotate_wrapped_dek(wrapped)) == dek


def _png(size=(40, 40), mode="RGB"):
    buf = io.BytesIO(); Image.new(mode, size, (255, 0, 0) if mode == "RGB" else (255, 0, 0, 0)).save(buf, "PNG"); return buf.getvalue()


def test_image_validation_and_redaction():
    raw = _png()
    assert validate_uploaded_image_bytes("a.png", raw)[0]
    assert not validate_uploaded_image_bytes("a.png", b"not an image")[0]
    img = sanitize_and_compress_image(_png(mode="RGBA"))
    assert img.mode == "RGB" and img.getpixel((1, 1)) == (255, 255, 255)   # şeffaflık beyaza döner
    red = apply_solid_redaction(img, top_pct=50)
    assert red.getpixel((5, 2)) == (0, 0, 0)


def test_doc_validation():
    assert not validate_uploaded_doc_bytes("x.exe", b"abc")[0]
    assert not validate_uploaded_doc_bytes("x.pdf", b"nope")[0]
    assert not validate_uploaded_doc_bytes("x.docx", b"PKnot-a-zip")[0]
    assert validate_uploaded_doc_bytes("x.txt", b"merhaba")[0]
