---
trigger: always_on
---

# Faz Bazlı Çalışma ve Otomatik İşaretleme Kuralı

1. **Tek Çalışma Dizini:** Tüm kod, test ve kontrol işlemleri yalnızca `akilli-kurumsal-asistan/` klasörü içinde yapılır. `fazlar/` klasöründeki referans kopyalarına asla dokunulmaz.
2. **Faz İzolasyonu:** Bir faz çalıştırılırken yalnızca o fazın `docs/roadmap/faz-X.md` dosyasında listelenen kapsamına odaklanılır; tamamlanmış önceki fazların çalışan kodları ve testleri bozulmaz.
3. **Test Zorunluluğu:** Faz bitirilmeden önce `akilli-kurumsal-asistan` dizininde `pytest -q` çalıştırılır ve tüm testlerin hatasız geçtiği doğrulanır.
4. **Otomatik Kutucuk İşaretleme:** Tüm testler geçtiğinde ajan şu üç dosyayı otomatik günceller:
   - İlgili `docs/roadmap/faz-X.md` dosyasındaki tamamlanan görevleri `[x]` olarak işaretler ve son test sonucunu yazar.
   - Kök dizindeki `ROADMAP.md` dosyasında ilgili fazın kutucuğunu `[x]` yapar (haftanın iki fazı da bittiyse ilgili M1–M4 kilometre taşını da `[x]` yapar).
   - Kök dizindeki `README.md` dosyasında ilgili fazın kutucuğunu `[x]` yapar.
5. **Güvenli GitHub Gönderimi:** `.env` ve yerel SQLite veritabanı (`.db`) dosyaları asla eklenmeden kullanıcıya yalnızca o faza ait kısa `git add`, `git commit` ve `git push` komutları sunulur.
