from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from accounts.models import AuditLog, User
from customers import csv_import
from customers.models import Contact, Customer
from tests.conftest import signed_in

HEADER = (
    "Firma adı;Durum;Sözleşme bitişi;Mail alan adları;Yetkili adı;Yetkili e-postası;Şifre onayı"
)
GOOD = [
    "Kuzey Lojistik;Aktif;31.12.2027;kuzey.example, kuzey2.example;Derya;derya@kuzey.example;Evet",
    "Mavi Klinik;Deneme;;;Ece Yalın;ece@mavi.example;",
    "KUZEY LOJİSTİK;;;;Can Er;can@kuzey.example;Hayır",
]


@pytest.fixture
def boss(admin_user: User) -> Client:
    return signed_in(admin_user)


def upload(client: Client, content: str | bytes, *, dry_run: bool = False) -> Any:
    data = content.encode() if isinstance(content, str) else content
    file = SimpleUploadedFile("musteriler.csv", data, "text/csv")
    return client.post("/api/customers/import", {"file": file, "dry_run": str(dry_run).lower()})


def lines(*rows: str) -> str:
    return "\r\n".join([HEADER, *rows])


def test_ayni_firmanin_satirlari_birden_cok_yetkili_olur(boss: Client) -> None:
    response = upload(boss, lines(*GOOD))
    assert response.status_code == 200, response.content
    assert response.json() == {"customers": 2, "contacts": 3}

    kuzey = Customer.unscoped.get(name="Kuzey Lojistik")
    assert str(kuzey.contract_end) == "2027-12-31"
    assert {d.domain for d in kuzey.domains.all()} == {"kuzey.example", "kuzey2.example"}
    assert list(kuzey.contacts.values_list("full_name", "can_approve_access")) == [
        ("Derya", True),
        ("Can Er", False),
    ]
    assert Customer.unscoped.get(name="Mavi Klinik").status == "trial"
    created = AuditLog.objects.filter(action="customer.created")
    assert [entry.details for entry in created] == [{"source": "csv"}] * 2


def test_onizleme_hicbir_sey_kaydetmez(boss: Client) -> None:
    before = AuditLog.objects.count()
    response = upload(boss, lines(*GOOD), dry_run=True)
    assert response.json() == {"customers": 2, "contacts": 3}
    assert not Customer.unscoped.exists()
    assert not Contact.unscoped.exists()
    assert AuditLog.objects.count() == before


@pytest.mark.parametrize("dry_run", [True, False])
def test_tek_hata_varsa_hicbir_satir_girmez(boss: Client, dry_run: bool) -> None:
    bad = [
        *GOOD,
        ";;;;Sahipsiz Kişi;kisi@ornek.example;",
        "Taş Mimarlık;Belki;;;Selin Koç;selin@tas.example;",
        "Ova Gıda;;32.13.2027;;Mert Uz;mert@ova.example;",
        "Pusula;;;gmail.com;Tuna Alkan;tuna@pusula.example;",
        "Mavi Klinik;;;;Kaan Bulut;adres-degil;",
        "Liman;;;;Suna Eren;suna@liman.example;Belki",
    ]
    response = upload(boss, lines(*bad), dry_run=dry_run)
    assert response.status_code == 400
    errors = {e["line"]: e["message"] for e in response.json()["errors"]}
    assert set(errors) == {5, 6, 7, 8, 9, 10}  # hatalı yetkilinin kendi satırı yazar
    assert "Firma adı boş" in errors[5]
    assert "Aktif, Deneme, Askıda, Ayrıldı" in errors[6]
    assert "Tarih anlaşılmadı" in errors[7]
    assert "herkese açık" in errors[8]
    assert errors[9].startswith("E-posta")
    assert "Evet ya da Hayır" in errors[10]
    assert not Customer.unscoped.exists()


def test_kayitli_firma_ikinci_kez_girmez(boss: Client) -> None:
    assert upload(boss, lines(*GOOD)).status_code == 200
    response = upload(boss, lines(GOOD[1]))
    assert response.status_code == 400
    assert response.json()["errors"] == [{"line": 2, "message": "Bu adla bir müşteri zaten var."}]


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"", "Eksik sütun"),
        ("Firma adı;Yetkili adı\nA;B", "Eksik sütun: Yetkili e-postası"),
        (HEADER + ";Şifre\nA;;;;B;b@a.example;;gizli", "Tanımadığım sütun: Şifre"),
        (HEADER, "Dosyada müşteri yok."),
        (lines("A;;;;B;b@a.example;;fazla"), "fazla sütun"),
        (b"PK\x03\x04\x00\x00\xff", "Bu bir CSV dosyası değil"),
        (b"x" * (csv_import.MAX_BYTES + 1), "1 MB"),
    ],
)
def test_okunamayan_dosya_anlasilir_hata_verir(
    boss: Client, content: str | bytes, message: str
) -> None:
    response = upload(boss, content)
    assert response.status_code == 400
    assert message in response.json()["errors"][0]["message"]


def test_excelin_turkce_kaydettigi_dosya_okunur(boss: Client) -> None:
    content = (
        "Firma adı,Yetkili adı,Yetkili e-postası\r\nÇınar Şirketi,Işıl Öğüt,isil@cinar.example"
    )
    assert upload(boss, content.encode("cp1254")).status_code == 200
    assert Contact.unscoped.get().full_name == "Işıl Öğüt"
    assert Customer.unscoped.get().name == "Çınar Şirketi"


def test_sablon_oldugu_gibi_geri_yuklenebilir(boss: Client) -> None:
    response = boss.get("/api/customers/import/template")
    assert response["Content-Disposition"].startswith("attachment")
    header = response.content.decode("utf-8-sig").strip()
    assert header.split(";") == csv_import.COLUMNS
    row = dict.fromkeys(csv_import.COLUMNS, "")
    row |= {"Firma adı": "A", "Yetkili adı": "B", "Yetkili e-postası": "b@a.example"}
    assert upload(boss, response.content + ";".join(row.values()).encode()).status_code == 200
