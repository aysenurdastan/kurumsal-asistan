# Faz 6 — Arayüz (UI)

- **Planlanan Dönem:** 4. Hafta (H4-A)
- **Kilometre Taşı:** M4
- **Antigravity Komutu:** `/faz-6`
- **Durum: Bekliyor — Faz 5 tamamlandıktan sonra `/faz-6` ile başlatılır.**

## İlgili Dosyalar (Yalnızca `akilli-kurumsal-asistan/` Altında)

- `akilli-kurumsal-asistan/ui/auth_view.py`
- `akilli-kurumsal-asistan/ui/assistant_view.py`
- `akilli-kurumsal-asistan/ui/knowledge_view.py`
- `akilli-kurumsal-asistan/ui/analytics_view.py`
- `akilli-kurumsal-asistan/tests/test_ui_smoke.py`

## Doğrulama ve Kabul Kriterleri (Görev Listesi)

- [ ] 3 adımlı ana destek/arıza çözüm akışı arayüz üzerinden doğrulanır.
- [ ] Görsellerde geri döndürülemez siyah kutu sansürü mekanizması test edilir.
- [ ] Çalışan, Uzman ve Yönetici rol bazlı sekmelerinin doğru yetkilendirme ile açıldığı doğrulanır.
- [ ] Analitik ekranındaki KPI ve token kullanım raporları doğrulanır.

## Test ve Kapanış Kontrolü

- [ ] `tests/test_ui_smoke.py ve tüm test paketi (`pytest -q`)` doğrulandı.
- [ ] `akilli-kurumsal-asistan` dizininde tam test paketi (`pytest -q`) hatasız geçti.
- [ ] `ROADMAP.md` ve `README.md` içindeki Faz 6 kutucuğu `[x]` olarak işaretlendi.
