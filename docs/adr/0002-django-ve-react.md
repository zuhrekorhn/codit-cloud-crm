# 0002 — Backend Django, arayüz React

Durum: Öneri · Tarih: 2026-12-31

## Bağlam
İşin çoğu kayıt, liste, yetki ve arka plan işi. Arayüzün de özenli ve hızlı olması isteniyor. VMware'in SDK'sı pyVmomi Python için.

## Karar
- **Backend:** Python 3.12, Django 5.2 LTS, API için Django Ninja. 6.2 LTS çıkınca ona geçerim.
- **Arayüz:** React, TypeScript, Vite, Tailwind ve shadcn/ui (Radix). Sunucu verisi için TanStack Query.
- **Aradaki sözleşme:** TypeScript türleri API'nin OpenAPI çıktısından üretilir.
- **Giriş:** Django'nun oturum çerezi (`HttpOnly`, `Secure`, `SameSite`) ve CSRF koruması. Arayüz ve API aynı adreste olduğu için tarayıcıda token saklamam.

## Seçenekler
- **FastAPI:** Akan cevap gibi yoğun asenkron işlerde güçlü. Burada kullanıcı, oturum, yetki, migration ve yönetim ekranını tek tek kurmam gerekirdi, Django'da hazır geliyor.
- **Next.js:** Arama motoruna açık ve sunucuda çizilen sayfalarda iyi. Girişin arkasındaki bir panelde bunun faydası az, fazladan bir sunucu çalıştırmak gerekir.
- **Yalnızca Django şablonları:** Daha az kod, ama üç sütunlu ticket ekranı ve IP haritası gibi etkileşimli ekranlarda zorlar.
- **.NET ya da Java:** İkisi de bu işi yapar. pyVmomi'nin rahatlığını kaybederim, karşılığında bu ölçekte bir kazanç yok.

## Sonuçlar
- Artı: Oturmuş araçlar. Oturum, CSRF ve parola saklama Django'da denenmiş halde geliyor. İki adımlı giriş gelmiyor, onu ADR 0010'da seçtim.
- Eksi: İki dil var. Django benim için yeni.
