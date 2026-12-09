"""Platform operatörü için tek kullanımlık, süreli kurum davet kodu üretir (kod yalnızca burada gösterilir)."""
import argparse
import _bootstrap  # noqa: F401
from core.database import init_schema
from repositories.platform_repo import create_invite_code

ap = argparse.ArgumentParser()
ap.add_argument("--hours", type=int, default=72, help="Geçerlilik süresi (saat)")
args = ap.parse_args()
init_schema()
print(create_invite_code(args.hours))
