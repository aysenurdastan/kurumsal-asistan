---
description: Faz 4 (AI Motoru) adımlarını akilli-kurumsal-asistan klasöründe doğrula, test et ve ilerleme dosyalarını otomatik işaretle.
---

# Faz 4 İş Akışı — AI Motoru

1. `.agent/rules/proje-kurallari.md`, `.agent/rules/faz-takip-kurali.md` ve `docs/roadmap/faz-4.md` dosyalarını oku.
2. Yalnızca `akilli-kurumsal-asistan/` klasöründeki ilgili dosyalarla çalış (`fazlar/` klasörüne asla dokunma):
- `akilli-kurumsal-asistan/services/ai_service.py`
- `akilli-kurumsal-asistan/tests/test_ai_flow.py`
3. `docs/roadmap/faz-4.md` içindeki tüm kabul kriterlerini tek tek incele; eksik veya hatalı bir nokta varsa mevcut çalışan önceki fazları bozmadan tamamla.
4. `akilli-kurumsal-asistan` dizininde sanal ortam üzerinden tüm test paketini çalıştır:
   `akilli-kurumsal-asistan\.venv\Scripts\python.exe -m pytest -q`
5. Tüm testler hatasız geçtiğinde şu 3 takip dosyasını otomatik olarak güncelle:
   - `docs/roadmap/faz-4.md` içindeki tamamlanan maddeleri `[x]` yap ve geçen test sayısını not düş.
   - Kök `ROADMAP.md` dosyasındaki Faz 4 satırını `[x]` yap.
   - Kök `README.md` dosyasındaki Faz 4 satırını `[x]` yap.
6. Değişiklikleri özetle ve kullanıcıya `.env` veya `.db` dosyalarını eklemeden GitHub'a gönderebileceği tek seferlik `git add`, `git commit`, `git push` komutlarını ver.
