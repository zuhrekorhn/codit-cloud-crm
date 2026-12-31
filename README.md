# Codit Cloud CRM

Codit'in bulut ekibi için müşteri, ticket, sanal makine ve IP takibini tek ekranda toplayan iç uygulama.

Çalışanlar: iki adımlı giriş, kullanıcı yönetimi, denetim kaydı, müşteriler ve yetkilileri, CSV ile toplu giriş, teknik kişiye firma atama, vCenter'dan makineleri okuma (şimdilik sahte vCenter ile). Sırada ilk sunucu kurulumu ve gerçek vCenter hesabı var.

## Bilgisayarında çalıştırma

Docker, [uv](https://docs.astral.sh/uv/) ve Node 24 veya üstü gerekir.

1. `.env.example` dosyasını `.env` adıyla kopyala, içindeki `degistir` yazan yerleri doldur.
2. Veritabanını aç: `docker compose up -d --wait`
3. `backend` klasöründe tabloları ve ilk yöneticiyi oluştur:
   - `uv run manage.py migrate`
   - `uv run manage.py createcachetable`
   - `uv run manage.py createsuperuser`
4. Yine `backend` içinde sunucuyu başlat: `uv run manage.py runserver 8001`
5. `frontend` klasöründe: `npm ci`, sonra `npm run dev`

Panel http://localhost:5173 adresinde açılır. İlk girişte telefonunu tanıtman istenir. 8001 kullanılıyor, çünkü 8000'i Codit AI kullanıyor.

### Sahte vCenter

Gerçek vCenter'a erişim gelene kadar VMware'in deneme sunucusunu (vcsim) kullanıyorum. İçindeki firmalar uydurma.

1. Başlat: `docker compose up -d vcsim`
2. `backend` içinde doldur: `uv run python -m tests.vcsim ../vcsim.pem`. Sertifikasını da `vcsim.pem` dosyasına yazar.
3. `.env` içindeki `VCENTER_` satırlarını `.env.example`'dan al, `VCENTER_CA_FILE`'a `vcsim.pem` dosyasının tam yolunu yaz.
4. Ayrı bir terminalde, `backend` içinde worker'ı başlat: `uv run manage.py procrastinate worker --queues=vcenter --concurrency=1 --delete-jobs=successful`

Worker her 15 dakikada bir okur, paneldeki "Şimdi yenile" beklemeden okutur. Sahte sunucu kapanınca içi sıfırlanır, 2. adımı tekrarla.

### Testler

`backend` içinde `uv run pytest`, `frontend` içinde `npm test`. Sahte vCenter kapalıysa ona bağlanan testler atlanır, CI'da atlanmaz.

API'de bir alan ya da uç değişirse `frontend` içinde `npm run api` çalıştır. Arayüzün türlerini yeniden üretir, unutursan testler kırılır.

Telefonunu ve kurtarma kodlarını kaybeden kişi için: `uv run manage.py reset_mfa kisi@firma.com`

## Belgeler

| Belge | Ne anlatıyor |
| --- | --- |
| [Mimari](docs/MIMARI.md) | Parçalar, veri modeli, akışlar |
| [Veritabanı](docs/VERITABANI.md) | Bütün tablolar ve alanları |
| [Kararlar (ADR)](docs/adr/) | Hangi teknolojiyi neden seçtim |
| [Güvenlik](docs/GUVENLIK.md) | Tehdit modeli, önlemler, aşama kapıları |
| [İnceleme](docs/INCELEME.md) | Tasarıma gelen itirazlar ve verdiğim kararlar |
| [CI/CD](docs/CI_CD.md) | Kodun kontrol edilip sunucuya çıkması |
| [Yol haritası](docs/YOL_HARITASI.md) | Aşamalar ve her birinin bitti sayılma ölçütü |
| [Tasarım](docs/tasarim/TASARIM.md) | Arayüz kuralları ve [tıklanabilir ekranlar](docs/tasarim/ekranlar.html) |
