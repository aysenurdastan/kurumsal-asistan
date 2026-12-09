"""Yeni ana şifreleme anahtarı (KEK) üretir. Çıktıyı .env / gizli yöneticisine MASTER_ENCRYPTION_KEYS olarak koyun."""
import _bootstrap  # noqa: F401
from cryptography.fernet import Fernet

print(Fernet.generate_key().decode())
print("\n# Bu anahtarı veritabanından AYRI bir yerde yedekleyin. Kaybolursa tüm şifreli veri geri döndürülemez.", flush=True)
