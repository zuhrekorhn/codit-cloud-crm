# 0006 — Mail bağlantısı: IMAP ve SMTP

Durum: Öneri · Tarih: 2026-12-31

## Bağlam
Destek adresi Codit'in kendi posta sunucusunda. DNS kayıtları Microsoft Exchange'i düşündürüyor, bunu henüz doğrulamadım.

## Karar
Gelen maili IMAP ile dakikada bir okurum, giden maili SMTP ile yollarım. İkisi de yaygın standartlar, dışarıya satışta da aynı kod çalışır.

1. **Tekrar:** Mail, kutudaki sıra numarasıyla (UIDVALIDITY ve UID) tanınır. `Message-ID` değerini gönderen yazdığı için tek başına güvenmem. Aynı `Message-ID` farklı içerikle gelirse mail atılmaz, işaretlenir.
2. **Eşleştirme:** Önce `In-Reply-To` ve `References` başlıklarına, sonra konudaki `#1042` numarasına bakılır. İkisi de tek başına yetmez, gönderen o ticket'ı açan kişi ya da firmasından kayıtlı biri olmalı. Değilse yeni ticket açılır.
3. **Müşteriyi bulma:** Önce yetkili kişinin adresi, sonra firmanın alan adı. Bulunamazsa ticket "Eşleşmeyenler"e düşer.
4. **Taklit:** Sonuç üç durumludur. Taklit çıkan mail müşteriye bağlanmaz. Doğrulanamayan mail uyarıyla bağlanır. Bu kural cevap maillerinde de geçerlidir.
5. **Alıcı:** Cevap firmanın kayıtlı kişilerine gider. Kayıtlı olmayan birine ilk cevap yöneticinin onayını ister, onay istenirse kişiyi de kaydeder. Yeni CC adresi de aynı kurala uyar.
6. **Otomatik cevap:** "Talebiniz alındı" yalnızca kayıtlı ve doğrulanmış kişiye gider. Otomatik maillere (`Auto-Submitted`, tatil mesajı) hiç gitmez.
7. **Kayıp:** Mail kutudan silinmez, ticket kaydedildikten sonra işlendi sayılır. Üç kez işlenemeyen mail karantinaya alınır.
8. **İçerik:** HTML temizlenir, uzaktaki görseller yüklenmez, ekler sınırlanır ve taranır.

## Seçenekler
- **Exchange'in kendi API'si (EWS):** Yalnızca Exchange'de çalışır.
- **Üçüncü taraf mail servisi:** Müşteri yazışması dışarı çıkar.

## Sonuçlar
- Artı: Farklı posta sunucularında çalışır.
- Eksi: Yeni mail yaklaşık bir dakika gecikir. Exchange'de IMAP genelde kapalı gelir, birinin açması gerekir.
