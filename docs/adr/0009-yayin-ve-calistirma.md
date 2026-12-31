# 0009 — Docker Compose ile tek sunucu

Durum: Öneri · Tarih: 2026-12-31

## Bağlam
Uygulama vCenter'a ve posta sunucusuna erişmeli. İkisi de Codit'in ağında.

## Karar
Uygulama Codit'in ağındaki bir sanal makinede Docker Compose ile çalışır: Caddy, API, mail worker'ı, eşitleme worker'ı, ClamAV ve PostgreSQL. Ekler ayrı bir diskte durur ve veritabanıyla birlikte yedeklenir. İmajları GitHub Actions üretir, sunucu onları kendisi çeker. GitHub'a iç ağdan kapı açmam. Panel yalnızca VPN'den ya da ofis ağından açılır.

## Seçenekler
- **Kubernetes:** Tek sunucu için fazla.
- **Dışarıdaki bir bulut:** vCenter'a dışarıdan yol açmak gerekir.

## Sonuçlar
- Artı: Başka bir firmaya kurulum aynı dosyayla yapılır.
- Eksi: Sunucu kapanırsa uygulama da kapanır. Gecelik yedek başka bir makinede durmalı.
