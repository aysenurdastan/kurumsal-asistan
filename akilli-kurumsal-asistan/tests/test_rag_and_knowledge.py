from pathlib import Path
from tests.conftest import make_org
from services.rag_service import smart_chunk_document, extract_text_from_doc_bytes
from core.security import validate_uploaded_doc_bytes
import io
from docx import Document
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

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


def _make_pdf_bytes(text: str | None = None, password: str | None = None) -> bytes:
    writer = PdfWriter()
    page = writer.add_blank_page(300, 300)
    if text:
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})
        })
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 10 200 Td ({text}) Tj ET".encode("latin-1"))
        page[NameObject("/Contents")] = writer._add_object(stream)
    if password:
        writer.encrypt(password)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_pdf_and_markdown_extraction_and_validation():
    pdf_raw = _make_pdf_bytes("VPN Hata 809 Cozum Kilavuzu")
    assert validate_uploaded_doc_bytes("kilavuz.pdf", pdf_raw)[0]
    text, warn = extract_text_from_doc_bytes("kilavuz.pdf", pdf_raw)
    assert "VPN Hata 809 Cozum Kilavuzu" in text and not warn

    enc_pdf = _make_pdf_bytes("Gizli metin", password="secret")
    enc_text, enc_warn = extract_text_from_doc_bytes("sifreli.pdf", enc_pdf)
    assert enc_text == "" and "parola korumalı" in enc_warn.lower()

    empty_pdf = _make_pdf_bytes(None)
    empty_text, empty_warn = extract_text_from_doc_bytes("taranmis.pdf", empty_pdf)
    assert empty_text == "" and "taranmış" in empty_warn.lower()

    md_raw = "# Ağ Rehberi\n[KILAVUZ-99] DNS önbelleği için ipconfig /flushdns çalıştırın.".encode("utf-8")
    assert validate_uploaded_doc_bytes("rehber.md", md_raw)[0]
    md_text, md_warn = extract_text_from_doc_bytes("rehber.md", md_raw)
    assert "# Ağ Rehberi" in md_text and "önbelleği" in md_text and not md_warn

    no_ext_text, no_ext_warn = extract_text_from_doc_bytes("txt", b"icerik")
    assert no_ext_text == "" and "Desteklenmeyen" in no_ext_warn


def test_sample_corporate_guide_chunks_and_turkish_blind_fts_search(db):
    guide_path = Path(__file__).resolve().parent.parent / "docs" / "ornek_kurumsal_kilavuz.txt"
    raw = guide_path.read_bytes()
    assert validate_uploaded_doc_bytes(guide_path.name, raw)[0]
    text, warn = extract_text_from_doc_bytes(guide_path.name, raw)
    assert not warn and "[KILAVUZ-07]" in text

    chunks = smart_chunk_document(text)
    assert len(chunks) == 7

    admin = make_org(db)
    added = admin.add_knowledge_chunks(guide_path.name, chunks)
    assert added == 7

    # Türkçe İ/I/Ş/Ğ/Ü/Ö/Ç büyük-küçük harf ve ASCII normalizasyonu ile kör indeks FTS5 araması
    res_pw = admin.search_knowledge_fts("ŞİFRE SÜRESİ DOLDU HESAP KİLİTLENDİ")
    assert res_pw and "[KILAVUZ-06]" in res_pw[0][2]
    res_pw_ascii = admin.search_knowledge_fts("sifre suresi doldu hesap kilitlendi")
    assert res_pw_ascii and "[KILAVUZ-06]" in res_pw_ascii[0][2]
    res_dns = admin.search_knowledge_fts("wi-fi internet yok dns onbellek")
    assert res_dns and "[KILAVUZ-02]" in res_dns[0][2]

    # FTS5 tablosunda düz metin yerine yalnızca HMAC kör tokenları (t...) bulunur
    from core.database import db_connection
    with db_connection(db) as conn:
        rows = conn.execute("SELECT blind_tokens FROM knowledge_fts WHERE org_id = ?", (admin.org_id,)).fetchall()
    assert rows
    all_tokens = " ".join(r["blind_tokens"] for r in rows)
    assert "kilitlendi" not in all_tokens.lower() and "flushdns" not in all_tokens.lower()
    assert all(tok.startswith("t") and len(tok) == 17 for tok in all_tokens.split())


def test_knowledge_search_and_reupload_are_isolated_per_tenant(db):
    org_a = make_org(db, "ORG-A", "adm-a")
    org_b = make_org(db, "ORG-B", "adm-b")

    org_a.add_knowledge_chunks("ortak_kilavuz.md", ["# Alfa Rehberi\nAlfaVPN sunucu adresi alfa.kurum.local olarak ayarlanmalıdır."])
    org_b.add_knowledge_chunks("ortak_kilavuz.md", ["# Beta Rehberi\nBetaERP modülü için beta.kurum.local portalı kullanılmalıdır."])

    res_a = org_a.search_knowledge_fts("alfavpn sunucu")
    res_b = org_b.search_knowledge_fts("betaerp portal")
    assert res_a and "alfa.kurum.local" in res_a[0][2]
    assert res_b and "beta.kurum.local" in res_b[0][2]
    assert org_a.search_knowledge_fts("betaerp portal") == []
    assert org_b.search_knowledge_fts("alfavpn sunucu") == []

    # ORG-A aynı dosya adını yeniden yüklediğinde veya sildiğinde ORG-B etkilenmez
    org_a.add_knowledge_chunks("ortak_kilavuz.md", ["# Alfa Rehberi\nAlfaVPN yeni adresi alfa2.kurum.local oldu."])
    assert org_a.get_sources_summary()[0]["version"] == 2
    assert org_b.get_sources_summary()[0]["version"] == 1
    assert org_a.delete_knowledge_source("ortak_kilavuz.md") == 1
    assert org_a.search_knowledge_fts("alfavpn") == []
    assert org_b.search_knowledge_fts("betaerp portal")

