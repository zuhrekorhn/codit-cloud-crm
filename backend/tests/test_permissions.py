"""Güvenlik kapısı (GUVENLIK.md, T1): teknik kullanıcı atanmadığı firmanın hiçbir verisini görmez.

Yeni bir uç yazdığında ACCESS tablosuna eklemezsen test_her_ucun_yetkisi_yazili kırılır.
"""

from enum import Enum
from typing import Any
from uuid import uuid4

import pytest
from django.apps import apps
from django.db import models
from django.test import Client

from accounts.models import User
from config.api import api
from customers.models import Assignment, Contact, Customer, CustomerDomain
from customers.scoping import CustomerOwned
from tests.conftest import fill, operations, signed_in
from vcenter.models import Folder, VirtualMachine


class Access(Enum):
    OPEN = 200  # Firma verisi vermez ya da yalnızca atanan firmaları listeler.
    SCOPED = 404  # Tek kayıt. Atanmamışsa kayıt hiç yokmuş gibi davranır.
    ADMIN = 403  # Teknik kullanıcı hiç kullanamaz.


ACCESS = {
    ("get", "/api/health"): Access.OPEN,
    ("get", "/api/session"): Access.OPEN,
    ("get", "/api/me"): Access.OPEN,
    ("get", "/api/customers"): Access.OPEN,
    ("post", "/api/customers"): Access.ADMIN,
    ("get", "/api/customers/import/template"): Access.ADMIN,
    ("post", "/api/customers/import"): Access.ADMIN,
    ("get", "/api/customers/{customer_id}"): Access.SCOPED,
    ("put", "/api/customers/{customer_id}"): Access.ADMIN,
    ("post", "/api/customers/{customer_id}/contacts"): Access.ADMIN,
    ("put", "/api/customers/{customer_id}/contacts/{contact_id}"): Access.ADMIN,
    ("get", "/api/team"): Access.ADMIN,
    ("put", "/api/team/{user_id}/customers"): Access.ADMIN,
    ("get", "/api/vcenter/state"): Access.OPEN,
    ("post", "/api/vcenter/sync"): Access.OPEN,
    ("get", "/api/customers/{customer_id}/machines"): Access.SCOPED,
    ("get", "/api/vcenter/folders"): Access.ADMIN,
    ("put", "/api/vcenter/folders/{folder_id}"): Access.ADMIN,
}

# Görülmemesi gereken firmanın bütün yazı alanlarında bu geçer. Cevapta görünürse sızıntı vardır.
MARK = "zzgizli"


def make_customer(mark: str) -> Customer:
    """Bütün yazı alanları dolu bir firma. Sonradan eklenen alanlar da kendiliğinden dolar."""

    def texts(model: type[models.Model]) -> dict[str, Any]:
        return {
            field.name: mark
            for field in model._meta.get_fields()
            if isinstance(field, models.CharField | models.TextField) and not field.choices
        }

    customer = Customer.unscoped.create(**texts(Customer))
    CustomerDomain.unscoped.create(customer=customer, domain=f"{mark}.example")
    Contact.unscoped.create(
        customer=customer, **{**texts(Contact), "email": f"{mark}@{mark}.example"}
    )
    folder = Folder.unscoped.create(customer=customer, **texts(Folder))
    VirtualMachine.unscoped.create(
        customer=customer,
        folder=folder,
        instance_uuid=uuid4(),
        is_on=True,
        cpu=1,
        memory_mb=1024,
        disk_gb=10,
        **texts(VirtualMachine),
    )
    return customer


@pytest.fixture
def hidden() -> Customer:
    return make_customer(MARK)


@pytest.fixture
def own(technician: User) -> Customer:
    customer = make_customer("benimki")
    Assignment.unscoped.create(user=technician, customer=customer)
    return customer


def call(client: Client, method: str, path: str, customer: Customer, user: User) -> Any:
    contact = Contact.unscoped.get(customer=customer)
    folder = Folder.unscoped.get(customer=customer)
    ids = {
        "customer_id": customer.pk,
        "contact_id": contact.pk,
        "user_id": user.pk,
        "folder_id": folder.pk,
    }
    return client.generic(method.upper(), fill(path, ids), "{}", "application/json")


def test_her_ucun_yetkisi_yazili() -> None:
    assert operations() == set(ACCESS), "Yeni ucu ACCESS tablosuna ekle ve kimin göreceğini yaz."


def test_semada_gorunmeyen_uc_yok() -> None:
    """Şemadan gizlenen bir uç, yukarıdaki denetimden de kaçardı."""
    hidden_operations = [
        operation.view_func.__name__
        for _, router in api._routers
        for view in router.path_operations.values()
        for operation in view.operations
        if not operation.include_in_schema
    ]
    assert hidden_operations == []


@pytest.mark.parametrize("has_own_customer", [False, True], ids=["atanmamis", "baska_firmada"])
def test_teknik_kullanici_atanmadigi_firmayi_goremez(
    technician: User, hidden: Customer, has_own_customer: bool
) -> None:
    if has_own_customer:
        Assignment.unscoped.create(user=technician, customer=make_customer("benimki"))
    client = signed_in(technician)
    before = Customer.unscoped.values().get(pk=hidden.pk)
    for (method, path), access in ACCESS.items():
        response = call(client, method, path, hidden, technician)
        assert response.status_code == access.value, f"{method} {path}"
        assert MARK not in response.content.decode(), f"{method} {path}"
    assert Customer.unscoped.values().get(pk=hidden.pk) == before
    assert not Assignment.unscoped.filter(customer=hidden).exists()


def test_yetkisiz_kayit_olmayan_kayittan_ayirt_edilemez(technician: User, hidden: Customer) -> None:
    client = signed_in(technician)
    real = client.get(f"/api/customers/{hidden.pk}")
    missing = client.get("/api/customers/999999")
    assert (real.status_code, real.content) == (missing.status_code, missing.content)


def test_teknik_kullanici_kendi_firmasini_gorur_ama_degistiremez(
    technician: User, own: Customer, hidden: Customer
) -> None:
    client = signed_in(technician)
    assert [row["id"] for row in client.get("/api/customers").json()] == [own.pk]
    detail = client.get(f"/api/customers/{own.pk}").json()
    assert detail["name"] == "benimki"
    assert len(detail["contacts"]) == 1
    # Şahıs firmasında vergi numarası kimlik numarasıdır, yalnızca yönetici görür.
    assert detail["tax_number"] is None
    assert detail["assigned_to"] is None

    for (method, path), access in ACCESS.items():
        if access is Access.ADMIN:
            assert call(client, method, path, own, technician).status_code == 403, (
                f"{method} {path}"
            )


def test_atama_kalkinca_erisim_hemen_biter(technician: User, own: Customer) -> None:
    client = signed_in(technician)
    assert client.get(f"/api/customers/{own.pk}").status_code == 200
    Assignment.unscoped.filter(user=technician).delete()
    assert client.get(f"/api/customers/{own.pk}").status_code == 404
    assert client.get("/api/customers").json() == []


def test_yonetici_hepsini_gorur(admin_user: User, own: Customer, hidden: Customer) -> None:
    client = signed_in(admin_user)
    assert {row["id"] for row in client.get("/api/customers").json()} == {own.pk, hidden.pk}
    detail = client.get(f"/api/customers/{hidden.pk}").json()
    assert detail["tax_number"] == MARK
    assert client.get(f"/api/customers/{own.pk}").json()["assigned_to"] == ["Teknik Kişi"]


def owned_models() -> list[type[CustomerOwned]]:
    return [m for m in apps.get_models() if issubclass(m, CustomerOwned)]


def test_firmaya_bagli_her_tablo_ortak_suzgecten_gecer() -> None:
    """Firmaya bağlanan yeni bir tablo CustomerOwned'dan türemezse burada yakalanır."""
    linked = {
        model
        for model in apps.get_models()
        for field in model._meta.get_fields()
        if isinstance(field, models.ForeignKey) and field.related_model is Customer
    }
    assert linked | {Customer} == set(owned_models())


@pytest.mark.parametrize("model", owned_models())
def test_suzgec_unutulursa_liste_bos_gelir(
    model: type[CustomerOwned], technician: User, own: Customer, hidden: Customer
) -> None:
    Assignment.unscoped.create(
        user=User.objects.create_user("diger@ornek.example", full_name="Diğer"), customer=hidden
    )
    assert model.unscoped.count() == 2
    assert model.objects.count() == 0
    rows = model.objects.for_user(technician)
    assert list(rows.values_list(model.customer_path, flat=True)) == [own.pk]


def test_kapatilan_kullaniciya_hicbir_satir_donmez(technician: User, own: Customer) -> None:
    technician.is_active = False
    assert not Customer.objects.for_user(technician).exists()
    technician.role = User.Role.ADMIN
    assert not Customer.objects.for_user(technician).exists()


def test_csrf_olmadan_degisiklik_yapilamaz(admin_user: User) -> None:
    normal = signed_in(admin_user)
    client = Client(enforce_csrf_checks=True)
    client.cookies = normal.cookies
    assert client.get("/api/customers").status_code == 200
    # CSRF geçseydi boş gövde 422 alırdı.
    assert client.post("/api/customers", {}, "application/json").status_code == 403
    assert normal.post("/api/customers", {}, "application/json").status_code == 422
