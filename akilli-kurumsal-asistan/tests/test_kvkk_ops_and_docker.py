"""Faz 7 — KVKK uyum akışı, operasyon betikleri (scripts/*), Docker ve sağlık kontrolü testleri."""
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request

import pytest
from cryptography.fernet import Fernet, InvalidToken
from streamlit.testing.v1 import AppTest

from core.database import db_connection, init_schema
from repositories.platform_repo import (
    authenticate_user,
    get_active_user,
    purge_expired_data,
    register_organization,
    seed_demo_data_if_debug,
)
from repositories.tenant_repo import AuthorizationError, TenantRepository
from tests.conftest import PWD, add_user, make_org
from ui.common import load_kvkk_text

APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_FILE = os.path.join(APP_ROOT, "app.py")
SCRIPTS_DIR = os.path.join(APP_ROOT, "scripts")


def _run_script(script_name: str, args: list[str] | None = None, env_overrides: dict | None = None):
    env = os.environ.copy()
    if env_overrides:
        env.update(env_overrides)
    return subprocess.run(
        [sys.executable, os.path.join(SCRIPTS_DIR, script_name), *(args or [])],
        cwd=APP_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# ======================= 1. KVKK & GÜVENLİK DOKÜMANTASYONU =======================
def test_kvkk_disclosure_and_security_architecture_docs_exist_and_complete():
    kvkk_path = os.path.join(APP_ROOT, "docs", "KVKK_AYDINLATMA_TASLAGI.md")
    sec_path = os.path.join(APP_ROOT, "docs", "GUVENLIK_MIMARISI.md")
    assert os.path.isfile(kvkk_path)
    assert os.path.isfile(sec_path)

    loaded_kvkk = load_kvkk_text()
    raw_kvkk = open(kvkk_path, "r", encoding="utf-8").read()
    assert loaded_kvkk == raw_kvkk
    for token in (
        "{ORG}",
        "KVKK_VERSION",
        "KVKK m.9",
        "KVKK m.11",
        "siyah kutu",
        "açık rıza",
        "KVKK: Kullanıcıyı Sil ve Verilerini Anonimleştir",
    ):
        assert token in loaded_kvkk, f"KVKK metninde eksik bölüm: {token}"

    sec_text = open(sec_path, "r", encoding="utf-8").read()
    for token in (
        "TenantRepository",
        "MASTER_ENCRYPTION_KEYS",
        "HMAC-SHA256",
        "scrypt",
        "scripts/backup.py",
        "scripts/rewrap_deks.py",
        "scripts/create_invite.py",
    ):
        assert token in sec_text, f"Güvenlik mimarisi dokümanında eksik bölüm: {token}"


# ======================= 2. KVKK AÇIK RIZA VE SİLME/ANONİMLEŞTİRME =======================
def test_kvkk_consent_version_bump_reprompts_user_in_ui():
    from core.config import DB_PATH, KVKK_VERSION

    init_schema(DB_PATH)
    seed_demo_data_if_debug(True, db_path=DB_PATH)
    admin = TenantRepository("DEMO-KURUM", "yonetici1", "Yönetici", db_path=DB_PATH)
    ok, msg = admin.create_user("kvkkuser", "KVKK Test Kullanıcısı", "Çalışan", "Gecici1234")
    assert ok, msg

    # Geçici parolayı değiştirip eski bir KVKK sürümü bırak (yeni KVKK sürümünde tekrar onay istenmeli)
    emp = TenantRepository("DEMO-KURUM", "kvkkuser", "Çalışan", db_path=DB_PATH)
    assert emp.change_own_password("Gecici1234", "KaliciSifre1")[0]
    with db_connection(DB_PATH) as conn:
        conn.execute(
            "UPDATE users SET kvkk_accepted_at = '2025-01-01T00:00:00Z', kvkk_version = '2025-01' "
            "WHERE org_id = 'DEMO-KURUM' AND username = 'kvkkuser'"
        )

    at = AppTest.from_file(APP_FILE, default_timeout=90).run()
    assert not at.exception
    at.text_input[0].set_value("DEMO-KURUM")
    at.text_input[1].set_value("kvkkuser")
    at.text_input[2].set_value("KaliciSifre1")
    at.button[0].click().run()
    assert not at.exception

    # Eski KVKK sürümü olduğu için erişim kapısı açılır ve sekmeler gizlenir
    assert len(at.tabs) == 0
    md_text = " ".join(m.value for m in at.markdown)
    assert "KVKK Aydınlatma ve Açık Rıza" in md_text
    assert "Demo Teknoloji Kurumu" in md_text
    assert "KVKK m.11" in md_text

    approve_btn = next(b for b in at.button if "Okudum ve Onaylıyorum" in b.label)
    approve_btn.click().run()
    assert not at.exception
    assert {t.label for t in at.tabs} == {"🤖 Asistan", "📋 Kayıtlarım", "📖 Nasıl Kullanılır?"}

    fresh = get_active_user("DEMO-KURUM", "kvkkuser", db_path=DB_PATH)
    assert fresh is not None and fresh["kvkk_version"] == KVKK_VERSION and fresh["kvkk_accepted_at"]
    audit_actions = [a["action"] for a in admin.get_audit_logs(50)]
    assert "KVKK_ACCEPTED" in audit_actions

    # Test sonrası temizlik
    admin.delete_user_data_kvkk("kvkkuser")


def test_kvkk_delete_full_anonymization_rbac_and_disk_scrub(db):
    admin = make_org(db, "ORG-KVKK", "adm-kvkk")
    emp = add_user(admin, "calisan_sil", "Çalışan", db)
    other = add_user(admin, "diger_calisan", "Çalışan", db)
    uzman = add_user(admin, "uzman_sil", "Uzman", db)

    # Yetkisiz kullanıcı başkasının verisini silemez; var olmayan kullanıcı ValueError verir
    with pytest.raises(AuthorizationError):
        other.delete_user_data_kvkk("calisan_sil")
    with pytest.raises(ValueError):
        admin.delete_user_data_kvkk("olmayan_kullanici")

    secret_note = "TC12345678901 mahrem kullanıcı notu"
    secret_comment = "mahrem yorum icerigi 998877"
    t_id = emp.add_ticket(
        user_note=secret_note,
        error_summary="Kişisel bilgi içeren özet",
        category="Ağ",
        priority="Yüksek",
        guide_ref="[KILAVUZ-01]",
        ai_solution="Çözüm adımları",
        resolved_by_ai=1,
        image_bytes=b"\xff\xd8\xff-mahrem-ekran-goruntusu",
    )
    emp.add_ticket_comment(t_id, secret_comment)
    emp.log_token_usage("gemini-2.5-flash", 100, 50, from_cache=False)

    uzman.update_ticket(t_id, assigned_to="uzman_sil")
    uzman.propose_knowledge_from_ticket(t_id, "Uzman önerisi metni burada bulunuyor.")
    uzman.add_ticket_comment(t_id, "Uzman yorumu burada")
    uzman.log_token_usage("gemini-2.5-flash", 80, 40, from_cache=False)

    # Yönetici çalışanı ve uzmanı KVKK kapsamında siler
    admin.delete_user_data_kvkk("calisan_sil")
    admin.delete_user_data_kvkk("uzman_sil")

    # Hesaplar kalıcı olarak silinmiş ve giriş engellenmiştir
    assert get_active_user("ORG-KVKK", "calisan_sil", db_path=db) is None
    assert get_active_user("ORG-KVKK", "uzman_sil", db_path=db) is None
    assert authenticate_user("ORG-KVKK", "calisan_sil", "Gecici1234", db_path=db)[0] is None

    # Ticket anonimleştirilmiş, görsel/not/özet/çözüm temizlenmiş, atama kaldırılmış, KPI korunmuş
    tickets = admin.get_tickets()
    assert len(tickets) == 1
    row = tickets[0]
    assert row["created_by"].startswith("silinen-")
    assert row["assigned_to"] == ""
    assert row["user_note"] == ""
    assert row["error_summary"] == "[KVKK kapsamında silindi]"
    assert row["ai_solution"] == "[KVKK kapsamında silindi]"
    assert row["guide_ref"] == ""
    assert row["has_image"] is False
    assert admin.get_ticket_image(t_id) is None

    # Yorumlar anonimleştirilmiş ve içerikleri temizlenmiş
    comments = admin.get_ticket_comments(t_id)
    assert len(comments) == 2
    assert all(c["author"].startswith("silinen-") for c in comments)
    assert all(c["comment"] == "[KVKK kapsamında silindi]" for c in comments)

    # Bekleyen bilgi bankası önerisi anonimleştirilmiş, token logları silinmiş
    pending = admin.list_pending_knowledge()
    assert len(pending) == 1 and pending[0]["proposed_by"].startswith("silinen-")
    with db_connection(db) as conn:
        tok_cnt = conn.execute(
            "SELECT COUNT(*) FROM token_usage_logs WHERE org_id = 'ORG-KVKK' AND username IN ('calisan_sil', 'uzman_sil')"
        ).fetchone()[0]
    assert tok_cnt == 0

    # KPI bütünlüğü korunur; denetim kaydı ham kullanıcı adı yerine anonim kod yazar
    kpi = admin.get_kpi_stats()
    assert kpi["total"] == 1 and kpi["ai_resolved"] == 1
    kvkk_audits = [a for a in admin.get_audit_logs(50) if a["action"] == "KVKK_DATA_DELETED"]
    assert len(kvkk_audits) == 2
    assert all("silinen-" in a["detail"] and "calisan_sil" not in a["detail"] and "uzman_sil" not in a["detail"] for a in kvkk_audits)


def test_purge_expired_data_enforces_retention_policies(db, monkeypatch):
    import repositories.platform_repo as platform_repo

    admin = make_org(db)
    emp = add_user(admin, "emp_ret", "Çalışan", db)
    t_old_solved = emp.add_ticket("n1", "Eski çözülmüş", "Ağ", "Orta", "", "c", 1, status="Çözüldü")
    t_old_open = emp.add_ticket("n2", "Eski açık", "Ağ", "Orta", "", "c", 0, status="Açık")
    t_recent_solved = emp.add_ticket("n3", "Yeni çözülmüş", "Ağ", "Orta", "", "c", 1, status="Çözüldü")
    admin.save_cached_response("expired-key", '{"ok": true}')
    admin.log_token_usage("gemini-2.5-flash", 10, 10, from_cache=False)

    with db_connection(db) as conn:
        conn.execute("UPDATE response_cache SET expires_at = '2020-01-01T00:00:00Z' WHERE query_hash = 'expired-key'")
        conn.execute("UPDATE token_usage_logs SET created_at = '2020-01-01T00:00:00Z'")
        conn.execute("UPDATE tickets SET resolved_at = '2020-01-01T00:00:00Z' WHERE id = ?", (t_old_solved,))
        conn.execute("UPDATE tickets SET created_at = '2020-01-01T00:00:00Z' WHERE id = ?", (t_old_open,))

    monkeypatch.setattr(platform_repo, "TICKET_RETENTION_DAYS", 30)
    monkeypatch.setattr(platform_repo, "TOKEN_LOG_RETENTION_DAYS", 90)
    purged = purge_expired_data(db_path=db)

    assert purged == {"cache": 1, "token_logs": 1, "tickets": 1}
    remaining_ids = {t["id"] for t in admin.get_tickets()}
    assert remaining_ids == {t_old_open, t_recent_solved}


# ======================= 3. OPERASYON BETİKLERİ (scripts/*) =======================
def test_script_generate_master_key_outputs_valid_fernet_key():
    res = _run_script("generate_master_key.py")
    assert res.returncode == 0, res.stderr
    lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
    assert lines, "Betik çıktı üretmedi"
    key = lines[0]
    Fernet(key.encode("utf-8"))
    assert "AYRI" in res.stdout


def test_script_create_invite_generates_single_use_code(tmp_path):
    db_file = str(tmp_path / "invite_test.db")
    kek = Fernet.generate_key().decode("utf-8")
    res = _run_script(
        "create_invite.py",
        args=["--hours", "24"],
        env_overrides={"DB_PATH": db_file, "MASTER_ENCRYPTION_KEYS": kek},
    )
    assert res.returncode == 0, res.stderr
    code = res.stdout.strip()
    assert code.startswith("INV-")

    ok1, msg1 = register_organization("ORG-INV", "Davet Kurumu", code, "invadm", "Davet Yöneticisi", PWD, db_path=db_file)
    assert ok1, msg1
    ok2, _ = register_organization("ORG-INV2", "İkinci Kurum", code, "invadm2", "İkinci Yönetici", PWD, db_path=db_file)
    assert not ok2


def test_script_rewrap_deks_rotates_master_key_end_to_end(tmp_path, monkeypatch):
    db_file = str(tmp_path / "rotate.db")
    old_kek = Fernet.generate_key().decode("utf-8")
    new_kek = Fernet.generate_key().decode("utf-8")

    monkeypatch.setenv("MASTER_ENCRYPTION_KEYS", old_kek)
    init_schema(db_file)
    org_a = make_org(db_file, "ORG-ROT1", "adm1")
    org_b = make_org(db_file, "ORG-ROT2", "adm2")
    org_a.add_knowledge_chunks("rot.txt", ["rotasyon testi için gizli kurumsal prosedür metni"])
    org_b.add_ticket("not b", "özet b", "Ağ", "Orta", "", "çözüm b", 0)

    # 1) Yeni + eski KEK ile rewrap_deks.py çalıştırılır
    res = _run_script(
        "rewrap_deks.py",
        env_overrides={"DB_PATH": db_file, "MASTER_ENCRYPTION_KEYS": f"{new_kek},{old_kek}"},
    )
    assert res.returncode == 0, res.stderr
    assert "2 kurumun veri anahtarı" in res.stdout

    # 2) Eski KEK kaldırılır; yalnızca yeni KEK ile tüm veriler okunabilir ve aranabilir
    monkeypatch.setenv("MASTER_ENCRYPTION_KEYS", new_kek)
    org_a_after = TenantRepository("ORG-ROT1", "adm1", "Yönetici", db_path=db_file)
    org_b_after = TenantRepository("ORG-ROT2", "adm2", "Yönetici", db_path=db_file)
    assert org_a_after.search_knowledge_fts("rotasyon prosedür")
    assert org_b_after.get_tickets()[0]["error_summary"] == "özet b"

    # 3) Yalnızca eski KEK artık DEK'i açamaz
    monkeypatch.setenv("MASTER_ENCRYPTION_KEYS", old_kek)
    with pytest.raises(InvalidToken):
        TenantRepository("ORG-ROT1", "adm1", "Yönetici", db_path=db_file)


def test_script_backup_creates_consistent_encrypted_backup_and_guards_missing_db(tmp_path, monkeypatch):
    missing_db = str(tmp_path / "yok.db")
    backup_dir = str(tmp_path / "backups")
    res_missing = _run_script(
        "backup.py",
        args=[backup_dir],
        env_overrides={"DB_PATH": missing_db},
    )
    assert res_missing.returncode != 0
    assert not os.path.exists(missing_db)

    db_file = str(tmp_path / "live.db")
    kek = Fernet.generate_key().decode("utf-8")
    monkeypatch.setenv("MASTER_ENCRYPTION_KEYS", kek)
    init_schema(db_file)
    admin = make_org(db_file, "ORG-BKP", "adm-bkp")
    admin.add_knowledge_chunks("bkp.txt", ["yedeklemesecret987 kurumsal kılavuz metni burada"])
    admin.add_ticket("yedeknot555", "yedekozet666", "Ağ", "Yüksek", "", "yedekcozum777", 0)

    res = _run_script(
        "backup.py",
        args=[backup_dir],
        env_overrides={"DB_PATH": db_file, "MASTER_ENCRYPTION_KEYS": kek},
    )
    assert res.returncode == 0, res.stderr
    assert "Yedek alındı:" in res.stdout

    files = [f for f in os.listdir(backup_dir) if f.endswith(".db")]
    assert len(files) == 1
    bkp_path = os.path.join(backup_dir, files[0])

    # Yedek veritabanı bütünlük kontrolünden geçer ve düz metin sızdırmaz
    conn = sqlite3.connect(bkp_path)
    try:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        conn.close()

    raw_blob = open(bkp_path, "rb").read()
    for secret in ("yedeklemesecret987", "yedeknot555", "yedekozet666", "yedekcozum777"):
        assert secret.encode("utf-8") not in raw_blob

    # Yedek dosyadan KEK ile normal şekilde veri okunabilir
    restored = TenantRepository("ORG-BKP", "adm-bkp", "Yönetici", db_path=bkp_path)
    assert restored.search_knowledge_fts("yedeklemesecret987")
    assert restored.get_tickets()[0]["error_summary"] == "yedekozet666"


# ======================= 4. DOCKER, COMPOSE, CI VE CANLI SAĞLIK KONTROLÜ =======================
def test_dockerfile_compose_dockerignore_and_ci_configuration():
    dockerfile = open(os.path.join(APP_ROOT, "Dockerfile"), "r", encoding="utf-8").read()
    compose = open(os.path.join(APP_ROOT, "docker-compose.yml"), "r", encoding="utf-8").read()
    dockerignore = open(os.path.join(APP_ROOT, ".dockerignore"), "r", encoding="utf-8").read()
    ci_yml = open(os.path.join(APP_ROOT, ".github", "workflows", "ci.yml"), "r", encoding="utf-8").read()

    # Dockerfile güvenlik ve operasyon kontrolleri
    assert "FROM python:3.12-slim" in dockerfile
    assert "USER appuser" in dockerfile
    assert "WORKDIR /app" in dockerfile
    assert "COPY requirements.txt ." in dockerfile
    assert "RUN pip install -r requirements.txt" in dockerfile
    assert 'VOLUME ["/app/data"]' in dockerfile
    assert "EXPOSE 8501" in dockerfile
    assert "HEALTHCHECK" in dockerfile and "http://localhost:8501/_stcore/health" in dockerfile
    assert '"streamlit", "run", "app.py"' in dockerfile
    assert "--server.port=8501" in dockerfile
    assert "--server.address=0.0.0.0" in dockerfile
    assert "--browser.gatherUsageStats=false" in dockerfile

    # docker-compose.yml kalıcılık ve ağ izolasyonu kontrolleri
    assert "build: ." in compose
    assert "env_file: .env" in compose
    assert '"127.0.0.1:8501:8501"' in compose
    assert "asistan_data:/app/data" in compose
    assert "restart: unless-stopped" in compose

    # .dockerignore hassas ve gereksiz dosyaları dışlar
    ignored = {ln.strip() for ln in dockerignore.splitlines() if ln.strip() and not ln.strip().startswith("#")}
    for must_ignore in (".env", ".venv/", "data/", "backups/", ".git/", "tests/"):
        assert must_ignore in ignored

    # CI akışı test ve bağımlılık güvenlik taramasını içerir
    assert "pytest -q" in ci_yml
    assert "pip-audit -r requirements.txt" in ci_yml


def test_streamlit_entrypoint_healthcheck_responds_ok(tmp_path):
    """Dockerfile CMD ve HEALTHCHECK (/_stcore/health) akışını gerçek Streamlit süreciyle doğrular."""
    port = _free_port()
    env = os.environ.copy()
    env.update({
        "DB_PATH": str(tmp_path / "health.db"),
        "MASTER_KEY_FILE": str(tmp_path / ".master.key"),
        "MASTER_ENCRYPTION_KEYS": Fernet.generate_key().decode("utf-8"),
        "DEBUG": "false",
    })
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "streamlit", "run", "app.py",
            f"--server.port={port}",
            "--server.address=127.0.0.1",
            "--server.headless=true",
            "--browser.gatherUsageStats=false",
        ],
        cwd=APP_ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        url = f"http://127.0.0.1:{port}/_stcore/health"
        deadline = time.time() + 30
        body = ""
        last_err = None
        while time.time() < deadline:
            if proc.poll() is not None:
                out, err = proc.communicate(timeout=5)
                pytest.fail(f"Streamlit beklenmedik biçimde kapandı ({proc.returncode}): {err.decode('utf-8', 'ignore')}")
            try:
                with urllib.request.urlopen(url, timeout=2) as resp:
                    if resp.status == 200:
                        body = resp.read().decode("utf-8", errors="ignore").strip()
                        break
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                time.sleep(0.5)
        assert body.lower() == "ok", f"Healthcheck 200 ok dönmedi (son hata: {last_err})"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
