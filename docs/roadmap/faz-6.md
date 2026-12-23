# Faz 6 — Arayüz (UI)

- **Planlanan Dönem:** 4. Hafta (H4-A)
- **Kilometre Taşı:** M4
- **Antigravity Komutu:** `/faz-6`
- **Durum: Tamamlandı (89 passed — Faz 6: 12/12 arayüz testi hatasız geçti).**

## İlgili Dosyalar (Yalnızca `akilli-kurumsal-asistan/` Altında)

- `akilli-kurumsal-asistan/ui/auth_view.py`
- `akilli-kurumsal-asistan/ui/assistant_view.py`
- `akilli-kurumsal-asistan/ui/knowledge_view.py`
- `akilli-kurumsal-asistan/ui/analytics_view.py`
- `akilli-kurumsal-asistan/tests/test_ui_smoke.py`

## Doğrulama ve Kabul Kriterleri (Görev Listesi)

- [x] 3 adımlı ana destek/arıza çözüm akışı arayüz üzerinden doğrulanır.
- [x] Görsellerde geri döndürülemez siyah kutu sansürü mekanizması test edilir.
- [x] Çalışan, Uzman ve Yönetici rol bazlı sekmelerinin doğru yetkilendirme ile açıldığı doğrulanır.
- [x] Analitik ekranındaki KPI ve token kullanım raporları doğrulanır.

## Test ve Kapanış Kontrolü

- [x] `tests/test_ui_smoke.py ve tüm test paketi (`pytest -q`)` doğrulandı (`12 passed` / toplam `89 passed`).
- [x] `akilli-kurumsal-asistan` dizininde tam test paketi (`pytest -q`) hatasız geçti (`89 passed`).
- [x] `ROADMAP.md` ve `README.md` içindeki Faz 6 kutucuğu `[x]` olarak işaretlendi.
