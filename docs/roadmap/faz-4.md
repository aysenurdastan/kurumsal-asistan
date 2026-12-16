# Faz 4 — AI Motoru

- **Planlanan Dönem:** 3. Hafta (H3-A)
- **Kilometre Taşı:** M3
- **Antigravity Komutu:** `/faz-4`
- **Durum: Tamamlandı (72 passed — Faz 4: 15/15 test hatasız geçti).**

## İlgili Dosyalar (Yalnızca `akilli-kurumsal-asistan/` Altında)

- `akilli-kurumsal-asistan/services/ai_service.py`
- `akilli-kurumsal-asistan/tests/test_ai_flow.py`

## Doğrulama ve Kabul Kriterleri (Görev Listesi)

- [x] Kılavuzda eşleşme yoksa LLM çağrılmadığı (0 token kuralı) doğrulanır.
- [x] Önbellek (cache) yanıtının 1 saniyeden kısa sürede döndüğü ve gereksiz çağrıyı önlediği test edilir.
- [x] Kurum bazlı token/çağrı kotasının ve her çağrının (başarısız dâhil) kayda geçtiği doğrulanır.
- [x] API erişimi olmadığında çevrimdışı modun (kılavuzdaki en yakın kayıt) devreye girdiği test edilir.

## Test ve Kapanış Kontrolü

- [x] `tests/test_ai_flow.py ve tüm test paketi (`pytest -q`)` doğrulandı (`15 passed` / toplam `72 passed`).
- [x] `akilli-kurumsal-asistan` dizininde tam test paketi (`pytest -q`) hatasız geçti.
- [x] `ROADMAP.md` ve `README.md` içindeki Faz 4 kutucuğu `[x]` olarak işaretlendi.
