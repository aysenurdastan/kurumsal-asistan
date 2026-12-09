"""Ana anahtar rotasyonu: MASTER_ENCRYPTION_KEYS="YENI,ESKI" ayarlayıp çalıştırın; sonra ESKI anahtarı listeden çıkarın."""
import _bootstrap  # noqa: F401
from core.database import init_schema
from repositories.platform_repo import rewrap_all_deks

init_schema()
print(f"{rewrap_all_deks()} kurumun veri anahtarı yeni ana anahtarla yeniden sarıldı.")
