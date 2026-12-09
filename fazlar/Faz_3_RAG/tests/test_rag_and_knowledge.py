from tests.conftest import make_org
from services.rag_service import smart_chunk_document, extract_text_from_doc_bytes
import io
from docx import Document

VPN_V1 = "# VPN Hatası\n[KILAVUZ-01] VPN istemcisi bağlanamıyor, Hata 809 zaman aşımı. Çözüm: istemciyi yönetici olarak başlatın."


def test_short_and_long_queries_pass_threshold(db):
    from services.ai_service import RAG_SCORE_THRESHOLD
    admin = make_org(db)
    admin.add_knowledge_chunks("vpn.txt", [VPN_V1])
    short = admin.search_knowledge_fts("VPN bağlanmıyor hata 809")
    assert short and short[0][0] >= RAG_SCORE_THRESHOLD
    long_q = ("Sabah işe geldim bilgisayarı açtım ve uzaktan çalışmak için VPN istemcisini başlattım ama bağlanmıyor "
              "ekranda hata 809 yazıyor ne yapmam gerekiyor yardımcı olur musunuz teşekkürler lütfen acil")
    assert admin.search_knowledge_fts(long_q)[0][0] >= RAG_SCORE_THRESHOLD       # uzun log yapıştırma da eşiği geçer


def test_irrelevant_query_scores_below_threshold(db):
    from services.ai_service import RAG_SCORE_THRESHOLD
    admin = make_org(db)
    admin.add_knowledge_chunks("vpn.txt", [VPN_V1])
    res = admin.search_knowledge_fts("yazıcı kağıt sıkıştı toner bitti")
    assert not res or res[0][0] < RAG_SCORE_THRESHOLD


def test_reupload_replaces_old_version(db):
    admin = make_org(db)
    admin.add_knowledge_chunks("vpn.txt", [VPN_V1])
    admin.add_knowledge_chunks("vpn.txt", ["# VPN Hatası\n[KILAVUZ-01] YENİ çözüm: sunucu adresi vpn2.kurum.local olmalıdır, Hata 809."])
    summary = admin.get_sources_summary()
    assert summary[0]["version"] == 2 and summary[0]["chunk_count"] == 1
    texts = " ".join(t for _, _, t in admin.search_knowledge_fts("vpn hata 809"))
    assert "vpn2.kurum.local" in texts and "yönetici olarak başlatın" not in texts


def test_delete_source_and_cache_invalidation(db):
    admin = make_org(db)
    admin.add_knowledge_chunks("vpn.txt", [VPN_V1])
    admin.save_cached_response("k", "{}")
    assert admin.delete_knowledge_source("vpn.txt") == 1
    assert admin.get_cached_response("k") is None and admin.search_knowledge_fts("vpn 809") == []


def test_smart_chunk_keeps_headings_with_body_and_splits_long_text():
    doc = "# Başlık Bir\n[KILAVUZ-01] kısa içerik burada yer alır.\n\n# Başlık İki\n" + " ".join(f"Cümle numara {i} burada yazılıdır." for i in range(80))
    chunks = smart_chunk_document(doc)
    assert chunks[0].startswith("# Başlık Bir") and "[KILAVUZ-01]" in chunks[0]
    assert len(chunks) > 3 and all(len(c) <= 1000 for c in chunks)
    assert all(c.startswith("# Başlık İki") for c in chunks[1:])


def test_docx_tables_and_headings_are_extracted():
    d = Document()
    d.add_heading("Yazıcı Kılavuzu", level=1)
    d.add_paragraph("Yazıcı çıktı vermiyorsa kabloyu kontrol edin.")
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text = "Hata Kodu", "Çözüm"
    t.cell(1, 0).text, t.cell(1, 1).text = "E-77", "Toner değiştirin"
    buf = io.BytesIO(); d.save(buf)
    text, warn = extract_text_from_doc_bytes("k.docx", buf.getvalue())
    assert "# Yazıcı Kılavuzu" in text and "E-77 | Toner değiştirin" in text and not warn


def test_cp1254_text_file_is_decoded():
    raw = "Çözüm: şifre sıfırlama".encode("cp1254")
    text, _ = extract_text_from_doc_bytes("a.txt", raw)
    assert "Çözüm" in text


def test_pending_knowledge_requires_admin_approval(db):
    from tests.conftest import add_user
    admin = make_org(db)
    uz = add_user(admin, "uzm", "Uzman", db)
    t = uz.add_ticket("n", "s", "Ağ", "Orta", "", "c", 0)
    uz.propose_knowledge_from_ticket(t, "[UZMAN-COZUMU] yazıcı spooler servisini yeniden başlatın")
    assert admin.search_knowledge_fts("spooler") == []                    # onaysız bilgi bankasına girmez
    admin.review_pending_knowledge(admin.list_pending_knowledge()[0]["id"], True)
    assert admin.search_knowledge_fts("spooler")


def test_reindex_rebuilds_search(db):
    admin = make_org(db)
    admin.add_knowledge_chunks("vpn.txt", [VPN_V1])
    from core.database import db_connection
    with db_connection(db) as conn:
        conn.execute("DELETE FROM knowledge_fts")
    assert admin.search_knowledge_fts("vpn 809") == []
    assert admin.reindex_knowledge() == 1 and admin.search_knowledge_fts("vpn 809")
