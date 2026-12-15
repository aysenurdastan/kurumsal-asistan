# Faz 3 — Bilgi Bankası ve Arama

- **Planlanan Dönem:** 2. Hafta (H2-B)
- **Kilometre Taşı:** M2
- **Antigravity Komutu:** `/faz-3`
- **Durum: Bekliyor — Faz 2 tamamlandıktan sonra `/faz-3` ile başlatılır.**

## İlgili Dosyalar (Yalnızca `akilli-kurumsal-asistan/` Altında)

- `akilli-kurumsal-asistan/services/rag_service.py`
- `akilli-kurumsal-asistan/docs/ornek_kurumsal_kilavuz.txt`
- `akilli-kurumsal-asistan/tests/test_rag_and_knowledge.py`

## Doğrulama ve Kabul Kriterleri (Görev Listesi)

- [ ] PDF, DOCX, TXT ve MD formatlarında doküman yükleme ve metin çıkarma doğrulanır.
- [ ] Aynı dosya yeniden yüklendiğinde eski sürümün temizlenip güncellenmesi test edilir.
- [ ] Şifreli kör indeksli (HMAC) FTS5 aramasının Türkçe normalizasyonla çalıştığı doğrulanır.
- [ ] Arama sonuçlarının yalnızca aktif kurumun verileriyle sınırlı kaldığı (izolasyon) doğrulanır.

## Test ve Kapanış Kontrolü

- [ ] `tests/test_rag_and_knowledge.py ve tüm test paketi (`pytest -q`)` doğrulandı.
- [ ] `akilli-kurumsal-asistan` dizininde tam test paketi (`pytest -q`) hatasız geçti.
- [ ] `ROADMAP.md` ve `README.md` içindeki Faz 3 kutucuğu `[x]` olarak işaretlendi.
