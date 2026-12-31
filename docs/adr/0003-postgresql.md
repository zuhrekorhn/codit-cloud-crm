# 0003 — Veritabanı PostgreSQL

Durum: Öneri · Tarih: 2026-12-31

## Bağlam
IP adresleri, ağ blokları ve ticket metinleri saklanacak. Aynı IP'nin iki kez verilmemesi gerekiyor.

## Karar
PostgreSQL kullanıyorum. IP'ler `inet`, bloklar `cidr` türünde durur. Tekilliği `(address_space, address)` üzerindeki veritabanı kısıtı sağlar. Yalnızca ağa göre tekil yapsaydım, üst üste binen iki bloktan aynı genel IP iki kez verilebilirdi.

## Seçenekler
- **MySQL:** Yaygın, ama ağ adresi için ayrı bir türü yok.
- **SQLite:** Kurulumu en kolayı, ama API ve worker aynı anda yazarken sıkıntı çıkarır.

## Sonuçlar
- Artı: "Bu IP bu bloğun içinde mi" sorusunu veritabanı cevaplar. İki kişi aynı anda aynı IP'yi verse de ikincisi reddedilir.
- Eksi: Yedeğini ve güncellemesini ben takip edeceğim.
