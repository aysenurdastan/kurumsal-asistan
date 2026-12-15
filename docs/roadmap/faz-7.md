# Faz 7 — KVKK, Docker ve Operasyon

- **Planlanan Dönem:** 4. Hafta (H4-B)
- **Kilometre Taşı:** M4
- **Antigravity Komutu:** `/faz-7`
- **Durum: Bekliyor — Faz 6 tamamlandıktan sonra `/faz-7` ile başlatılır.**

## İlgili Dosyalar (Yalnızca `akilli-kurumsal-asistan/` Altında)

- `akilli-kurumsal-asistan/docs/KVKK_AYDINLATMA_TASLAGI.md`
- `akilli-kurumsal-asistan/docs/GUVENLIK_MIMARISI.md`
- `akilli-kurumsal-asistan/scripts/`
- `akilli-kurumsal-asistan/Dockerfile`
- `akilli-kurumsal-asistan/docker-compose.yml`

## Doğrulama ve Kabul Kriterleri (Görev Listesi)

- [ ] KVKK aydınlatma metni, açık rıza onayı ve veri silme/anonimleştirme akışı doğrulanır.
- [ ] Anahtar rotasyonu (DEK yenileme) ve yedekleme betikleri (`scripts/*`) test edilir.
- [ ] Dockerfile ve docker-compose.yml ile uygulamanın konteynerde sorunsuz ayağa kalktığı doğrulanır.
- [ ] Final teslimi öncesi tüm test paketi (Faz 0 – Faz 7) sıfır hata ile geçer.

## Test ve Kapanış Kontrolü

- [ ] `Tam entegrasyon test paketi (`pytest -q`), betik ve Docker doğrulaması` doğrulandı.
- [ ] `akilli-kurumsal-asistan` dizininde tam test paketi (`pytest -q`) hatasız geçti.
- [ ] `ROADMAP.md` ve `README.md` içindeki Faz 7 kutucuğu `[x]` olarak işaretlendi.
