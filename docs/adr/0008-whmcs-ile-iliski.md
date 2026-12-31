# 0008 — WHMCS'in yerine ticket modülü

Durum: Öneri · Tarih: 2026-12-31

## Bağlam
WHMCS bugün yalnızca destek maillerini görmek ve cevaplamak için kullanılıyor. Satış ya da fatura tarafı bu ekipte kullanılmıyor. Yönetici ticket sistemini kesin istiyor.

## Karar
- Ticket modülünü yazıyorum. Geçiş gününden sonra destek mailleri için WHMCS kullanılmaz.
- WHMCS'e bağlantı yazmıyorum. Müşteriler elle ya da CSV ile girilir, vCenter gelince eşleşmeyen folder'lardan yeni müşteri önerilir.
- Geçişe kadar ekip WHMCS'te cevap yazmaya devam eder. Geçiş günü WHMCS'in destek kutusunu okuması kapatılır, çünkü iki sistem aynı kutuyu okursa talepler iki yerde açılır ya da ikiye bölünür.
- Eski ticket'lar taşınmaz, WHMCS'te arşiv olarak kalır.

## Seçenekler
- **WHMCS'te kalıp yalnızca vCenter ve IP ekranı yazmak:** En az iş, ama istenen tek ekran olmaz.
- **Eski ticket'ları da taşımak:** Mümkün, gerçekten aranıyorlarsa sonradan eklenebilir.

## Sonuçlar
- Artı: Bir bağlantı, bir şifre ve dışarıdan gelen bir veri kaynağı eksildi.
- Eksi: Eski yazışmaya bakmak için bir süre WHMCS'i açık tutmak gerekir.
