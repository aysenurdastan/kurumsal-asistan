# Faz 0 — Altyapı ve Şema

- **Planlanan Dönem:** 1. Hafta (H1-A)
- **Kilometre Taşı:** M1
- **Antigravity Komutu:** `/faz-0`
- **Durum: Tamamlandı (Faz 0 ve Faz 1 doğrulamaları 66 test ile geçti).**

## İlgili Dosyalar (Yalnızca `akilli-kurumsal-asistan/` Altında)

- `akilli-kurumsal-asistan/core/config.py`
- `akilli-kurumsal-asistan/core/database.py`
- `akilli-kurumsal-asistan/requirements.txt`
- `akilli-kurumsal-asistan/tests/conftest.py`

## Doğrulama ve Kabul Kriterleri (Görev Listesi)

- [x] SQLite WAL (Write-Ahead Logging) modu etkinleştirilir ve doğrulanır.
- [x] `PRAGMA foreign_keys = ON` kısıtlamasının aktif olduğu doğrulanır.
- [x] FTS5 sanal tablosu ve temel veritabanı şeması hatasız oluşturulur.
- [x] Temel proje kurulumu, bağımlılıklar (`requirements.txt`) ve `pytest` altyapısı çalışır.

## Test ve Kapanış Kontrolü

- [x] `akilli-kurumsal-asistan/tests/conftest.py ve temel şema testleri` doğrulandı.
- [x] `akilli-kurumsal-asistan` dizininde tam test paketi (`pytest -q`) hatasız geçti.
- [x] `ROADMAP.md` ve `README.md` içindeki Faz 0 kutucuğu `[x]` olarak işaretlendi.
