---
description: Faz 0 (Altyapı ve Şema) adımlarını akilli-kurumsal-asistan klasöründe doğrula, test et ve ilerleme dosyalarını otomatik işaretle.
---

# Faz 0 İş Akışı — Altyapı ve Şema

1. `.agent/rules/proje-kurallari.md`, `.agent/rules/faz-takip-kurali.md` ve `docs/roadmap/faz-0.md` dosyalarını oku.
2. Yalnızca `akilli-kurumsal-asistan/` klasöründeki ilgili dosyalarla çalış (`fazlar/` klasörüne asla dokunma):
- `akilli-kurumsal-asistan/core/config.py`
- `akilli-kurumsal-asistan/core/database.py`
- `akilli-kurumsal-asistan/requirements.txt`
- `akilli-kurumsal-asistan/tests/conftest.py`
3. `docs/roadmap/faz-0.md` içindeki tüm kabul kriterlerini tek tek incele; eksik veya hatalı bir nokta varsa mevcut çalışan önceki fazları bozmadan tamamla.
4. `akilli-kurumsal-asistan` dizininde sanal ortam üzerinden tüm test paketini çalıştır:
   `akilli-kurumsal-asistan\.venv\Scripts\python.exe -m pytest -q`
5. Tüm testler hatasız geçtiğinde şu 3 takip dosyasını otomatik olarak güncelle:
   - `docs/roadmap/faz-0.md` içindeki tamamlanan maddeleri `[x]` yap ve geçen test sayısını not düş.
   - Kök `ROADMAP.md` dosyasındaki Faz 0 satırını `[x]` yap.
   - Kök `README.md` dosyasındaki Faz 0 satırını `[x]` yap.
6. Değişiklikleri özetle ve kullanıcıya `.env` veya `.db` dosyalarını eklemeden GitHub'a gönderebileceği tek seferlik `git add`, `git commit`, `git push` komutlarını ver.
