import os
import tempfile

# Ortam değişkenleri, uygulama modülleri import edilmeden ÖNCE ayarlanmalıdır.
_TMP = tempfile.mkdtemp(prefix="asistan_test_")
os.environ["DB_PATH"] = os.path.join(_TMP, "app.db")
os.environ["MASTER_KEY_FILE"] = os.path.join(_TMP, ".master.key")
os.environ["DEBUG"] = "true"
os.environ.pop("GEMINI_API_KEY", None)
from cryptography.fernet import Fernet  # noqa: E402
os.environ["MASTER_ENCRYPTION_KEYS"] = Fernet.generate_key().decode()

import pytest  # noqa: E402
from core.database import init_schema  # noqa: E402
from repositories.platform_repo import create_invite_code, register_organization  # noqa: E402
from repositories.tenant_repo import TenantRepository  # noqa: E402

PWD = "GucluSifre1"


@pytest.fixture()
def db(tmp_path):
    path = str(tmp_path / "t.db")
    init_schema(path)
    return path


def make_org(db, org_id="ORG-A", admin="admin1", password=PWD):
    code = create_invite_code(db_path=db)
    ok, msg = register_organization(org_id, f"{org_id} Kurumu", code, admin, "Yönetici Kişi", password, db_path=db)
    assert ok, msg
    return TenantRepository(org_id, admin, "Yönetici", db_path=db)


def add_user(admin_repo, username, role, db, password="Gecici1234"):
    ok, msg = admin_repo.create_user(username, f"{username} Kişi", role, password)
    assert ok, msg
    return TenantRepository(admin_repo.org_id, username, role, db_path=db)
