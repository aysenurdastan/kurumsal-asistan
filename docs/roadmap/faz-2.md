# Faz 2 — Kurum, Davet Kodu ve Kimlik

- **Planlanan Dönem:** 2. Hafta (H2-A)
- **Kilometre Taşı:** M2
- **Antigravity Komutu:** `/faz-2`
- **Durum: Sırada — Yeni sohbette `/faz-2` yazarak başlatılabilir.**

## İlgili Dosyalar (Yalnızca `akilli-kurumsal-asistan/` Altında)

- `akilli-kurumsal-asistan/repositories/platform_repo.py`
- `akilli-kurumsal-asistan/app.py`
- `akilli-kurumsal-asistan/scripts/create_invite.py`
- `akilli-kurumsal-asistan/tests/test_auth_and_sessions.py`

## Doğrulama ve Kabul Kriterleri (Görev Listesi)

- [ ] Tek kullanımlık ve süreli (hash'li) davet kodu ile kurum kaydı doğrulanır.
- [ ] 5 hatalı giriş denemesinde 15 dakika hesap kilidi mekanizması test edilir.
- [ ] Parola politikası ve eski hash'lerin girişte otomatik yükseltilmesi doğrulanır.
- [ ] Pasif edilen veya rolü değişen kullanıcının anında oturumdan düşmesi doğrulanır.

## Test ve Kapanış Kontrolü

- [ ] `tests/test_auth_and_sessions.py ve tüm test paketi (`pytest -q`)` doğrulandı.
- [ ] `akilli-kurumsal-asistan` dizininde tam test paketi (`pytest -q`) hatasız geçti.
- [ ] `ROADMAP.md` ve `README.md` içindeki Faz 2 kutucuğu `[x]` olarak işaretlendi.
