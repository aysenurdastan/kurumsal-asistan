from core.security import (
    hash_password, verify_password, password_needs_rehash, validate_password_policy, escape_markdown,
    sanitize_prompt_text, tokenize_for_search, normalize_turkish, safe_html, rotate_wrapped_dek,
    generate_org_dek, unwrap_org_dek, validate_uploaded_image_bytes, validate_uploaded_doc_bytes,
    sanitize_and_compress_image, apply_solid_redaction, apply_ai_box_redaction, apply_pen_strokes_redaction,
    blind_token, build_blind_index, decrypt_with_dek,
)
import hashlib, hmac, io
import pytest
from cryptography.fernet import Fernet, InvalidToken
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
    assert tokenize_for_search("VPN bağlanmıyor") == ["vpn", "bagla"]
    assert tokenize_for_search("VPN bağlanmıyor") == tokenize_for_search("vpn BAĞLANTISI")
    assert "ag" in tokenize_for_search("Ağ sorunu")            # 2 harfli teknik kelime korunur
    assert tokenize_for_search("için bir ve hata") == []        # stopword + genel kelimeler elenir


def test_master_key_rotation_keeps_dek_readable(monkeypatch):
    old_kek = Fernet.generate_key().decode("utf-8")
    new_kek = Fernet.generate_key().decode("utf-8")

    monkeypatch.setenv("MASTER_ENCRYPTION_KEYS", old_kek)
    dek, wrapped_old = generate_org_dek()

    monkeypatch.setenv("MASTER_ENCRYPTION_KEYS", f"{new_kek},{old_kek}")
    assert unwrap_org_dek(wrapped_old) == dek
    wrapped_new = rotate_wrapped_dek(wrapped_old)

    monkeypatch.setenv("MASTER_ENCRYPTION_KEYS", new_kek)
    assert unwrap_org_dek(wrapped_new) == dek
    with pytest.raises(InvalidToken):
        unwrap_org_dek(wrapped_old)


def test_blind_token_uses_derived_subkey_and_matches_index():
    dek = Fernet.generate_key()
    direct_hmac = f"t{hmac.new(dek, b'vpn', hashlib.sha256).hexdigest()[:16]}"
    tok = blind_token(dek, "vpn")
    assert tok != direct_hmac
    assert build_blind_index(dek, "VPN bağlanmıyor") == f"{blind_token(dek, 'vpn')} {blind_token(dek, 'bagla')}"


def test_decrypt_with_dek_custom_fallback():
    dek = Fernet.generate_key()
    assert decrypt_with_dek(dek, "bozuk-veri") == "[Şifreli Veri Çözülemedi]"
    assert decrypt_with_dek(dek, "bozuk-veri", fallback="") == ""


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


def test_ai_box_redaction_padding_and_pen_strokes():
    base = Image.new("RGB", (200, 100), (240, 200, 180))
    # [ymin=200, xmin=250, ymax=400, xmax=500] -> y:[20..40], x:[50..100], +6px pay -> x:[44..106], y:[14..46]
    ai_img, count = apply_ai_box_redaction(base, [[200, 250, 400, 500]], padding_px=6)
    assert count == 1
    assert ai_img.getpixel((45, 15)) == (0, 0, 0)     # 6px güvenlik payı alanı içi siyah
    assert ai_img.getpixel((75, 30)) == (0, 0, 0)     # merkez siyah
    assert ai_img.getpixel((20, 80)) == (240, 200, 180)

    # Serbest siyah kalem çizgisi (Orta kalınlık)
    pen_img = apply_pen_strokes_redaction(
        ai_img,
        [{"w": 0.04, "pts": [[0.1, 0.8], [0.5, 0.8], [0.9, 0.8]]}],
    )
    assert pen_img.getpixel((100, 80)) == (0, 0, 0)
    assert pen_img.getpixel((75, 30)) == (0, 0, 0)    # önceki AI kutusu da korunur
    assert pen_img.getpixel((10, 10)) == (240, 200, 180)


def test_doc_validation():
    assert not validate_uploaded_doc_bytes("x.exe", b"abc")[0]
    assert not validate_uploaded_doc_bytes("x.pdf", b"nope")[0]
    assert not validate_uploaded_doc_bytes("x.docx", b"PKnot-a-zip")[0]
    assert validate_uploaded_doc_bytes("x.txt", b"merhaba")[0]
