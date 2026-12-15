# Faz 5 — Ticket Yaşam Döngüsü

- **Planlanan Dönem:** 3. Hafta (H3-B)
- **Kilometre Taşı:** M3
- **Antigravity Komutu:** `/faz-5`
- **Durum: Bekliyor — Faz 4 tamamlandıktan sonra `/faz-5` ile başlatılır.**

## İlgili Dosyalar (Yalnızca `akilli-kurumsal-asistan/` Altında)

- `akilli-kurumsal-asistan/services/notify_service.py`
- `akilli-kurumsal-asistan/ui/tickets_view.py`
- `akilli-kurumsal-asistan/tests/test_notify.py`

## Doğrulama ve Kabul Kriterleri (Görev Listesi)

- [ ] Ekran görüntülü destek kaydı (ticket) oluşturma ve güvenli aktarım doğrulanır.
- [ ] Kayıtların önceliğe göre doğru sıralandığı test edilir.
- [ ] Durum, atama ve yorum güncellemeleri ile bildirim akışı doğrulanır.
- [ ] Yönetici onaylı bilgi bankası önerisi akışı ve `Çözüldü` / `resolved_by_ai` KPI kuralı test edilir.

## Test ve Kapanış Kontrolü

- [ ] `tests/test_notify.py ve ilgili ticket testleri (`pytest -q`)` doğrulandı.
- [ ] `akilli-kurumsal-asistan` dizininde tam test paketi (`pytest -q`) hatasız geçti.
- [ ] `ROADMAP.md` ve `README.md` içindeki Faz 5 kutucuğu `[x]` olarak işaretlendi.
