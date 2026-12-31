import pytest
from django.contrib import admin
from django.db import DatabaseError, IntegrityError, transaction
from django.test import Client

from accounts.audit import record
from accounts.models import AuditLog, User
from tests.conftest import PASSWORD, enroll, login


def test_eposta_buyuk_kucuk_harf_ayirmaz(technician: User) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_user("TEKNIK@ornek.example", PASSWORD, full_name="Kopya")


@pytest.mark.parametrize("operation", ["update", "delete"])
def test_denetim_kaydi_degistirilemez(technician: User, operation: str) -> None:
    record("login", actor=technician)
    rows = AuditLog.objects.all()
    with pytest.raises(DatabaseError, match="değiştirilemez"), transaction.atomic():
        rows.update(action="x") if operation == "update" else rows.delete()
    assert AuditLog.objects.get().action == "login"


def test_yonetim_ekrani_yalnizca_ikinci_adimi_gecen_yoneticiye_acik(
    admin_user: User, technician: User
) -> None:
    client = Client()
    login(client, admin_user.email)
    assert client.get("/admin/").status_code == 302  # parola tek başına yetmez
    enroll(client)
    assert client.get("/admin/").status_code == 200

    other = Client()
    login(other, technician.email)
    enroll(other)
    assert other.get("/admin/").status_code == 302


def test_yonetici_kullanici_acar_ve_kayda_gecer(admin_user: User) -> None:
    client = Client()
    login(client, admin_user.email)
    enroll(client)
    data = {
        "email": "Yeni@Ornek.example",
        "full_name": "Yeni Kişi",
        "role": "technician",
        "password1": "baska-uzun-bir-parola",
        "password2": "baska-uzun-bir-parola",
    }
    response = client.post("/admin/accounts/user/add/", data)
    assert response.status_code == 302, response.content.decode()
    user = User.objects.get(email="yeni@ornek.example")
    entry = AuditLog.objects.filter(action="user.created").get()
    assert (entry.actor, entry.target_id) == (admin_user, str(user.pk))

    page = client.get(f"/admin/accounts/user/{user.pk}/change/")
    assert page.status_code == 200
    data = {"email": user.email, "full_name": user.full_name, "role": "technician"}
    client.post(f"/admin/accounts/user/{user.pk}/change/", data)  # "etkin" işareti kalktı
    assert AuditLog.objects.filter(action="user.updated").get().details == {"is_active": False}


def test_yonetim_ekranindan_kimse_silinemez(admin_user: User, technician: User) -> None:
    client = Client()
    login(client, admin_user.email)
    enroll(client)
    assert client.post(f"/admin/accounts/user/{technician.pk}/delete/").status_code == 403


def test_saglik_adresi(client: Client) -> None:
    assert client.get("/api/health").json() == {"status": "ok"}


def test_yonetim_ekraninda_yalnizca_kendi_tablolarim_var() -> None:
    """allauth'un ekranı açık kalsaydı ikinci adım iz bırakmadan silinebilirdi."""
    assert set(admin.site._registry) == {User, AuditLog}


def test_yonetici_yeni_parola_verince_kayda_gecer_ve_oturum_duser(
    admin_user: User, technician: User
) -> None:
    boss, other = Client(), Client()
    login(boss, admin_user.email)
    enroll(boss)
    login(other, technician.email)
    enroll(other)
    data = {"password1": "yepyeni-uzun-parola", "password2": "yepyeni-uzun-parola"}
    response = boss.post(f"/admin/accounts/user/{technician.pk}/password/", data)
    assert response.status_code == 302
    assert AuditLog.objects.filter(action="password.reset", actor=admin_user).count() == 1
    assert other.get("/api/me").status_code == 401


def test_guvenlik_basliklari(client: Client) -> None:
    headers = client.get("/api/health").headers
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Referrer-Policy"] == "same-origin"
