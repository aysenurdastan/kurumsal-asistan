# Faz 2 — Kurum, Davet Kodu ve Kimlik

- **Planlanan Dönem:** 2. Hafta (H2-A)
- **Kilometre Taşı:** M2
- **Antigravity Komutu:** `/faz-2`
- **Durum: Tamamlandı (66 passed — Faz 2: 9/9 test hatasız geçti).**

## İlgili Dosyalar (Yalnızca `akilli-kurumsal-asistan/` Altında)

- `akilli-kurumsal-asistan/repositories/platform_repo.py`
- `akilli-kurumsal-asistan/app.py`
- `akilli-kurumsal-asistan/scripts/create_invite.py`
- `akilli-kurumsal-asistan/tests/test_auth_and_sessions.py`

## Doğrulama ve Kabul Kriterleri (Görev Listesi)

- [x] Tek kullanımlık ve süreli (hash'li) davet kodu ile kurum kaydı doğrulanır.
- [x] 5 hatalı giriş denemesinde 15 dakika hesap kilidi mekanizması test edilir.
- [x] Parola politikası ve eski hash'lerin girişte otomatik yükseltilmesi doğrulanır.
- [x] Pasif edilen veya rolü değişen kullanıcının anında oturumdan düşmesi doğrulanır.

## Test ve Kapanış Kontrolü

- [x] `tests/test_auth_and_sessions.py ve tüm test paketi (`pytest -q`)` doğrulandı (`9 passed` / toplam `66 passed`).
- [x] `akilli-kurumsal-asistan` dizininde tam test paketi (`pytest -q`) hatasız geçti.
- [x] `ROADMAP.md` ve `README.md` içindeki Faz 2 kutucuğu `[x]` olarak işaretlendi.
