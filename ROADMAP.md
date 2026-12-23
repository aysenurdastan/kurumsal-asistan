# Yol Haritası — Akıllı Kurumsal Destek ve Görsel Arıza Çözüm Asistanı

Bu dosya projenin 4 haftalık (Faz 0 – Faz 7) genel ilerleme takibini tutar. Her fazın detaylı adımları, kontrol edilecek dosyaları ve kabul kriterleri `docs/roadmap/faz-X.md` dosyalarındadır.

> **Çalışma Kuralı:** Tüm uygulama kodları ve testler yalnızca `akilli-kurumsal-asistan/` klasöründe yürütülür. `fazlar/` klasöründeki kopya dosyalara dokunulmaz.

## Kilometre Taşları (Milestones)

| Kod | Hedef Zaman | Tamamlanma Ölçütü | Durum |
| :--- | :--- | :--- | :--- |
| **M1** | 1. Hafta Sonu | Şema ve güvenlik testleri geçer (Faz 0 + Faz 1) | [x] Tamamlandı |
| **M2** | 2. Hafta Sonu | Kurum kaydı ve şifreli arama çalışır (Faz 2 + Faz 3) | [x] Tamamlandı |
| **M3** | 3. Hafta Sonu | Yapay zekâ ve kayıt akışı uçtan uca çalışır (Faz 4 + Faz 5) | [x] Tamamlandı |
| **M4** | 4. Hafta Sonu | Teslim ve demo (Faz 6 + Faz 7) | [x] Tamamlandı |

## Faz Takip Listesi (Faz 0 – Faz 7)

- [x] **Faz 0 — Altyapı ve Şema** (`1. Hafta / H1-A`) — Detay: [`docs/roadmap/faz-0.md`](docs/roadmap/faz-0.md) | Komut: `/faz-0`
- [x] **Faz 1 — Güvenlik Çekirdeği** (`1. Hafta / H1-B`) — Detay: [`docs/roadmap/faz-1.md`](docs/roadmap/faz-1.md) | Komut: `/faz-1`
- [x] **Faz 2 — Kurum, Davet Kodu ve Kimlik** (`2. Hafta / H2-A`) — Detay: [`docs/roadmap/faz-2.md`](docs/roadmap/faz-2.md) | Komut: `/faz-2`
- [x] **Faz 3 — Bilgi Bankası ve Arama** (`2. Hafta / H2-B`) — Detay: [`docs/roadmap/faz-3.md`](docs/roadmap/faz-3.md) | Komut: `/faz-3`
- [x] **Faz 4 — AI Motoru** (`3. Hafta / H3-A`) — Detay: [`docs/roadmap/faz-4.md`](docs/roadmap/faz-4.md) | Komut: `/faz-4`
- [x] **Faz 5 — Ticket Yaşam Döngüsü** (`3. Hafta / H3-B`) — Detay: [`docs/roadmap/faz-5.md`](docs/roadmap/faz-5.md) | Komut: `/faz-5`
- [x] **Faz 6 — Arayüz (UI)** (`4. Hafta / H4-A`) — Detay: [`docs/roadmap/faz-6.md`](docs/roadmap/faz-6.md) | Komut: `/faz-6`
- [x] **Faz 7 — KVKK, Docker ve Operasyon** (`4. Hafta / H4-B`) — Detay: [`docs/roadmap/faz-7.md`](docs/roadmap/faz-7.md) | Komut: `/faz-7`

## Riskler ve Önlemler Özeti

- **Yapay zekâ servisine erişilememe veya kota:** Çevrimdışı mod (kılavuzdaki en yakın kayıt), önbellek ve kurum başına kota.
- **Zaman yetersizliği:** Fazlar sıralı ve kendi içinde tamamlanır; çekirdek işlevler ilk 3 haftada biter.
- **Kurumlar arası veri sızıntısı:** Kurum başına şifreleme anahtarı, her sorguda kurum filtresi ve otomatik izolasyon testleri.
- **KVKK uyumsuzluğu:** Aydınlatma metni, açık rıza, geri döndürülemez siyah kutu sansürü, silme ve anonimleştirme.
- **Modelin kullanımdan kalkması:** Model adı ortam değişkeninden okunur, tek yerden değiştirilir.
- **Ana anahtarın kaybı:** Anahtar veritabanından ayrı yedeklenir, rotasyon betiği hazırdır.
