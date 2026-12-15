---
description: Faz 6 (Arayüz (UI)) adımlarını akilli-kurumsal-asistan klasöründe doğrula, test et ve ilerleme dosyalarını otomatik işaretle.
---

# Faz 6 İş Akışı — Arayüz (UI)

1. `.agent/rules/proje-kurallari.md`, `.agent/rules/faz-takip-kurali.md` ve `docs/roadmap/faz-6.md` dosyalarını oku.
2. Yalnızca `akilli-kurumsal-asistan/` klasöründeki ilgili dosyalarla çalış (`fazlar/` klasörüne asla dokunma):
- `akilli-kurumsal-asistan/ui/auth_view.py`
- `akilli-kurumsal-asistan/ui/assistant_view.py`
- `akilli-kurumsal-asistan/ui/knowledge_view.py`
- `akilli-kurumsal-asistan/ui/analytics_view.py`
- `akilli-kurumsal-asistan/tests/test_ui_smoke.py`
3. `docs/roadmap/faz-6.md` içindeki tüm kabul kriterlerini tek tek incele; eksik veya hatalı bir nokta varsa mevcut çalışan önceki fazları bozmadan tamamla.
4. `akilli-kurumsal-asistan` dizininde sanal ortam üzerinden tüm test paketini çalıştır:
   `akilli-kurumsal-asistan\.venv\Scripts\python.exe -m pytest -q`
5. Tüm testler hatasız geçtiğinde şu 3 takip dosyasını otomatik olarak güncelle:
   - `docs/roadmap/faz-6.md` içindeki tamamlanan maddeleri `[x]` yap ve geçen test sayısını not düş.
   - Kök `ROADMAP.md` dosyasındaki Faz 6 satırını `[x]` yap.
   - Kök `README.md` dosyasındaki Faz 6 satırını `[x]` yap.
6. Değişiklikleri özetle ve kullanıcıya `.env` veya `.db` dosyalarını eklemeden GitHub'a gönderebileceği tek seferlik `git add`, `git commit`, `git push` komutlarını ver.
