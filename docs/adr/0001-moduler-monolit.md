# 0001 — Modüler monolit

Durum: Öneri · Tarih: 2026-12-31

## Bağlam
İki kullanıcılı bir iç araç yazıyorum. Aynı zamanda ticket kısmının ileride ayrı satılabilmesi isteniyor.

## Karar
Tek uygulama yazıyorum, içini modüllere ayırıyorum. `tickets`, `ipam` ve `vcenter` birbirini import edemez. Bunu CI'da import-linter denetler.

## Seçenekler
- **Mikroservis:** Her parça ayrı satılabilir, ama tek geliştirici için kurulum, izleme ve hata ayıklama yükü çok fazla.
- **Düz monolit:** Başta en hızlısı, ama ticket kısmını sonradan ayırmak baştan yazmaya döner.

## Sonuçlar
- Artı: Kurulum ve yedek tek parça. Ticket modülü diğerleri kapalıyken de çalışır.
- Eksi: Modül sınırını korumak disiplin istiyor, bu yüzden kontrolü CI'a bıraktım.
