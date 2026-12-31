import json
from typing import Any

import pytest
from django.test import Client

from accounts.models import AuditLog, User
from customers.models import Assignment, Customer
from tests.conftest import signed_in

DERYA = {
    "full_name": "Derya Aksoy",
    "job_title": "Bilgi işlem",
    "email": "derya@kuzey.example",
    "phone": "",
    "can_approve_access": True,
    "is_active": True,
}
KUZEY: dict[str, Any] = {
    "name": "Kuzey Lojistik",
    "legal_name": "Kuzey Lojistik A.Ş.",
    "tax_office": "Örnek",
    "tax_number": "0000000001",
    "phone": "0212 000 00 01",
    "address": "",
    "status": "active",
    "support_level": "business_hours",
    "backup": "none",
    "contract_start": None,
    "contract_end": None,
    "notes": "",
    "domains": ["kuzey.example"],
    "contacts": [DERYA],
}


@pytest.fixture
def boss(admin_user: User) -> Client:
    return signed_in(admin_user)


def create(client: Client, **changes: Any) -> Any:
    return client.post("/api/customers", {**KUZEY, **changes}, "application/json")


def put(client: Client, url: str, data: dict[str, Any]) -> Any:
    return client.put(url, data, "application/json")


def messages(response: Any) -> str:
    return " ".join(error["message"] for error in response.json()["errors"])


def test_firmanin_istedigi_kadar_yetkilisi_olur(boss: Client) -> None:
    ece = {**DERYA, "full_name": "Ece Yalın", "email": "ece@kuzey.example"}
    response = create(boss, contacts=[DERYA, ece])
    assert response.status_code == 201, response.content
    url = f"/api/customers/{response.json()['id']}"

    can = {**DERYA, "full_name": "Can Er", "email": "can@kuzey.example"}
    assert boss.post(url + "/contacts", can, "application/json").status_code == 201

    names = ["Derya Aksoy", "Ece Yalın", "Can Er"]
    assert [c["full_name"] for c in boss.get(url).json()["contacts"]] == names
    assert boss.get("/api/customers").json()[0]["contacts"] == names


def test_yetkilisiz_firma_eklenemez(boss: Client) -> None:
    assert create(boss, contacts=[]).status_code == 400
    assert not Customer.unscoped.exists()


def test_ayrilan_yetkili_silinmez_kapatilir(boss: Client) -> None:
    customer = create(boss).json()
    url = f"/api/customers/{customer['id']}/contacts/{customer['contacts'][0]['id']}"

    # Ayrılan kişi şifre isteyemez: işaret açık kalmışsa kayıt reddedilir.
    refused = put(boss, url, {**DERYA, "is_active": False})
    assert refused.status_code == 400
    assert "Firmadan ayrılan" in messages(refused)

    left = put(boss, url, {**DERYA, "is_active": False, "can_approve_access": False})
    assert left.status_code == 200
    assert [c["is_active"] for c in left.json()["contacts"]] == [False]
    assert boss.get("/api/customers").json()[0]["contacts"] == []
    assert boss.delete(url).status_code == 405


def test_yetkili_yalnizca_kendi_firmasinin_adresinden_duzenlenir(boss: Client) -> None:
    kuzey = create(boss).json()
    other = create(boss, name="Mavi Klinik", domains=[]).json()
    url = f"/api/customers/{other['id']}/contacts/{kuzey['contacts'][0]['id']}"
    assert put(boss, url, DERYA).status_code == 404


@pytest.mark.parametrize("domain", ["gmail.com", " @GMAIL.com ", "hotmail.com.tr"])
def test_ortak_mail_adresi_firmaya_baglanamaz(boss: Client, domain: str) -> None:
    response = create(boss, domains=["kuzey.example", domain])
    assert response.status_code == 400
    assert "herkese açık" in messages(response)
    assert not Customer.unscoped.exists()  # yarım kayıt kalmaz


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"name": "Kuzey Lojistik", "domains": []}, "Bu adla bir müşteri zaten var."),
        ({"name": "Başka", "domains": ["KUZEY.example"]}, "başka bir müşteride kayıtlı"),
        ({"name": "Başka", "domains": ["kuzey"]}, "Geçerli bir mail alan adı değil."),
        ({"name": " ", "domains": []}, "Firma adı"),
        (
            {
                "name": "Başka",
                "domains": [],
                "contract_start": "2026-02-01",
                "contract_end": "2026-01-01",
            },
            "Sözleşme bitişi başlangıçtan önce olamaz.",
        ),
        (
            {"name": "Başka", "domains": [], "contacts": [DERYA, {**DERYA, "full_name": "Kopya"}]},
            "Bu e-posta bu müşteride zaten kayıtlı.",
        ),
        ({"name": "Başka", "domains": [], "notes": "x" * 5001}, "Not"),
        ({"name": "Başka", "domains": [], "address": "x" * 501}, "Adres"),
    ],
)
def test_hatali_kayit_nedeniyle_birlikte_reddedilir(
    boss: Client, changes: dict[str, Any], message: str
) -> None:
    create(boss)
    response = create(boss, **changes)
    assert response.status_code == 400
    assert message in messages(response)
    assert Customer.unscoped.count() == 1


def test_bilgiler_duzenlenir(boss: Client) -> None:
    customer = create(boss).json()
    url = f"/api/customers/{customer['id']}"
    data = {**KUZEY, "status": "suspended", "domains": ["yeni.example"], "tax_number": "2"}
    response = put(boss, url, data)
    assert response.status_code == 200
    assert response.json() == boss.get(url).json()
    assert response.json()["domains"] == ["yeni.example"]
    assert (response.json()["status"], response.json()["tax_number"]) == ("suspended", "2")
    assert len(response.json()["contacts"]) == 1


def test_eksik_gonderilen_alan_sessizce_silinmez(boss: Client) -> None:
    url = f"/api/customers/{create(boss).json()['id']}"
    data = {name: value for name, value in KUZEY.items() if name != "domains"}
    assert put(boss, url, data).status_code == 422
    assert boss.get(url).json()["domains"] == ["kuzey.example"]


def test_atama(boss: Client, admin_user: User, technician: User) -> None:
    ids = [create(boss, name=n, domains=[]).json()["id"] for n in ("A", "B", "C")]
    url = f"/api/team/{technician.pk}/customers"
    assert put(boss, url, {"customer_ids": ids[:2]}).json()["customer_ids"] == ids[:2]
    assert put(boss, url, {"customer_ids": ids[1:]}).json()["customer_ids"] == ids[1:]

    team = {m["full_name"]: m["customer_ids"] for m in boss.get("/api/team").json()}
    assert team == {"Yönetici": [], "Teknik Kişi": ids[1:]}
    assert {a.assigned_by for a in Assignment.unscoped.all()} == {admin_user}
    log = AuditLog.objects.filter(action__startswith="assignment.").order_by("id")
    assert list(log.values_list("action", "customer_id", "target_id")) == [
        ("assignment.added", ids[0], str(technician.pk)),
        ("assignment.added", ids[1], str(technician.pk)),
        ("assignment.added", ids[2], str(technician.pk)),
        ("assignment.removed", ids[0], str(technician.pk)),
    ]


def test_gecersiz_atama_reddedilir(boss: Client, admin_user: User, technician: User) -> None:
    pk = create(boss).json()["id"]
    url = f"/api/team/{technician.pk}/customers"
    assert put(boss, url, {"customer_ids": [pk, 999999]}).status_code == 400
    # Yönetici zaten hepsini görür, ona atama yapılmaz.
    admin_url = f"/api/team/{admin_user.pk}/customers"
    assert put(boss, admin_url, {"customer_ids": [pk]}).status_code == 404
    assert not Assignment.unscoped.exists()


def test_denetim_kaydi_neyin_degistigini_yazar_kisisel_bilgiyi_yazmaz(
    boss: Client, admin_user: User
) -> None:
    customer = create(boss).json()
    url = f"/api/customers/{customer['id']}"
    boss.get(url)
    put(boss, url, {**KUZEY, "phone": "0216 999 99 99", "tax_number": "7777", "backup": "daily"})
    put(boss, url, {**KUZEY, "phone": "0216 999 99 99", "tax_number": "7777", "backup": "daily"})
    contact_url = f"{url}/contacts/{customer['contacts'][0]['id']}"
    put(boss, contact_url, {**DERYA, "phone": "0555 111 22 33", "can_approve_access": False})

    log = AuditLog.objects.filter(customer_id=customer["id"]).order_by("id")
    assert list(log.values_list("action", "details")) == [
        ("contact.created", {"can_approve_access": True}),
        ("customer.created", {"source": "panel"}),
        ("customer.view", {}),
        # Aynı bilgiyle ikinci kez kaydetmek iz bırakmaz, değişen bir şey yok.
        (
            "customer.updated",
            {"phone": "değişti", "tax_number": "değişti", "backup": ["none", "daily"]},
        ),
        ("contact.updated", {"phone": "değişti", "can_approve_access": [True, False]}),
    ]
    assert {entry.actor for entry in log} == {admin_user}
    written = json.dumps(list(AuditLog.objects.values_list("details", flat=True)))
    for personal in ("Derya", "derya@", "0212", "0216", "0555", "7777", "0000000001"):
        assert personal not in written


def test_ayrilan_kisi_firmaya_bakiyor_gorunmez(boss: Client, technician: User) -> None:
    pk = create(boss).json()["id"]
    put(boss, f"/api/team/{technician.pk}/customers", {"customer_ids": [pk]})
    assert boss.get(f"/api/customers/{pk}").json()["assigned_to"] == ["Teknik Kişi"]
    User.objects.filter(pk=technician.pk).update(is_active=False)
    assert boss.get(f"/api/customers/{pk}").json()["assigned_to"] == []
