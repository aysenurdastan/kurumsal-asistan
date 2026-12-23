"""Tutarlı (sqlite backup API) veritabanı yedeği alır. Yedek zaten şifreli veri içerir; ana anahtarı AYRI saklayın."""
import os
import sqlite3
import sys
from datetime import datetime
import _bootstrap  # noqa: F401
from core.config import DB_PATH

dest_dir = sys.argv[1] if len(sys.argv) > 1 else "backups"
if not os.path.exists(DB_PATH):
    sys.exit(f"Hata: Yedeklenecek veritabanı bulunamadı: {DB_PATH}")
os.makedirs(dest_dir, exist_ok=True)
dest = os.path.join(dest_dir, f"kurumsal_asistan_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db")
src = sqlite3.connect(DB_PATH)
dst = sqlite3.connect(dest)
try:
    with dst:
        src.backup(dst)
finally:
    dst.close()
    src.close()
os.chmod(dest, 0o600)
print(f"Yedek alındı: {dest}")
