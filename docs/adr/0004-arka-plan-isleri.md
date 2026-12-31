# 0004 — Arka plan işleri Procrastinate ile

Durum: Öneri · Tarih: 2026-12-31

## Bağlam
Mail okumak, mail göndermek ve vCenter'ı taramak ekranı bekletmemeli. Gönderim başarısız olursa yeniden denenmeli.

## Karar
İş kuyruğu olarak Procrastinate kullanıyorum. Kuyruğu PostgreSQL'de tutuyor, Django eklentisi ve zamanlanmış işleri hazır geliyor.

Mail ve eşitleme ayrı kuyruklarda, ayrı worker'larda çalışır. Çöken worker'ın yarım bıraktığı işleri toplayan zamanlanmış görevi ben eklerim. Giden cevabın `Message-ID` değeri kuyruğa girmeden üretilir. Durumu `sırada`, `gönderiliyor`, `gitti` ya da `belirsiz` olur. Belirsiz olanı sistem yeniden yollamaz, kararı kişi verir.

## Seçenekler
- **Celery ve Redis:** En bilineni, ama çalıştırılacak ve izlenecek bir sunucu daha demek.
- **Sunucunun cron'u:** Basit, ama yeniden deneme ve hata takibi elle yazılır.

## Sonuçlar
- Artı: Ticket kaydı ile "cevabı gönder" işi aynı veritabanı işleminde yazılır. Biri olup diğeri kaybolmaz.
- Eksi: Çok yüksek iş sayıları için uygun değil. Bizim yükümüz bunun çok altında.
