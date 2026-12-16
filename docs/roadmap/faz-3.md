# Faz 3 — Bilgi Bankası ve Arama

- **Planlanan Dönem:** 2. Hafta (H2-B)
- **Kilometre Taşı:** M2
- **Antigravity Komutu:** `/faz-3`
- **Durum: Tamamlandı (69 passed — Faz 3: 12/12 test hatasız geçti).**

## İlgili Dosyalar (Yalnızca `akilli-kurumsal-asistan/` Altında)

- `akilli-kurumsal-asistan/services/rag_service.py`
- `akilli-kurumsal-asistan/docs/ornek_kurumsal_kilavuz.txt`
- `akilli-kurumsal-asistan/tests/test_rag_and_knowledge.py`

## Doğrulama ve Kabul Kriterleri (Görev Listesi)

- [x] PDF, DOCX, TXT ve MD formatlarında doküman yükleme ve metin çıkarma doğrulanır.
- [x] Aynı dosya yeniden yüklendiğinde eski sürümün temizlenip güncellenmesi test edilir.
- [x] Şifreli kör indeksli (HMAC) FTS5 aramasının Türkçe normalizasyonla çalıştığı doğrulanır.
- [x] Arama sonuçlarının yalnızca aktif kurumun verileriyle sınırlı kaldığı (izolasyon) doğrulanır.

## Test ve Kapanış Kontrolü

- [x] `tests/test_rag_and_knowledge.py ve tüm test paketi (`pytest -q`)` doğrulandı (`12 passed` / toplam `69 passed`).
- [x] `akilli-kurumsal-asistan` dizininde tam test paketi (`pytest -q`) hatasız geçti.
- [x] `ROADMAP.md` ve `README.md` içindeki Faz 3 kutucuğu `[x]` olarak işaretlendi.
