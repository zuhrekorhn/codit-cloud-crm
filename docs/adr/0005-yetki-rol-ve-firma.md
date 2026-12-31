# 0005 — Yetki: rol ve firma ataması

Durum: Öneri · Tarih: 2026-12-31

## Bağlam
Yönetici her şeyi görmeli. Yeni gelen bir teknik kişiye "şu üç firma senin" denebilmeli.

## Karar
İki rol var: **yönetici** ve **teknik**. Teknik kullanıcı yalnızca kendisine atanan firmaların ticket, makine ve IP kayıtlarını görür. Bir firmaya birden çok kişi atanabilir.

Süzme her modülde tek bir ortak sorgudan geçer ve varsayılanı "hiçbir şey gösterme"dir. Süzgeç unutulursa liste boş gelir, herkesin verisi görünmez. Ekranda düğmeyi gizlemek yetki sayılmaz.

| İşlem | Yönetici | Teknik |
| --- | --- | --- |
| Atanan firmanın kayıtlarını görmek | Hepsi | Evet |
| Ticket cevaplamak, not yazmak, üstlenmek | Evet | Evet |
| Kişi, alan adı, folder eşleştirmesi | Evet | Hayır |
| IP atamak, firma atamak, kullanıcı açmak | Evet | Hayır |
| Eşleşmeyen ticket'ları görmek | Evet | Yönetici izin verirse |

IP haritasında başka firmanın adresi yalnızca "dolu" görünür, kimin olduğu yazmaz. İki adımlı giriş herkes için zorunludur.

## Seçenekler
- **Tek tek işaretlenen ayrıntılı izinler:** Esnek, ama iki kişilik ekipte kimse yönetmez.
- **Yalnızca rol:** Firma bazında ayrım yapamaz.

## Sonuçlar
- Artı: Tek cümleyle anlatılıyor. Yeni bir rol gerekirse eklenebilir.
- Eksi: "Görsün ama cevap yazamasın" gibi ara yetkiler ilk sürümde yok.
