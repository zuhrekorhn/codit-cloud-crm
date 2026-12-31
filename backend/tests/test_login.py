"""Güvenlik kapısı (GUVENLIK.md, 1. aşama): iki adımlı giriş atlanamaz."""

import pytest
from allauth.mfa.models import Authenticator
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client

from accounts.models import AuditLog, User
from tests.conftest import AUTH, enroll, fill, login, operations, totp_code


def actions() -> list[str]:
    return list(AuditLog.objects.order_by("id").values_list("action", flat=True))


def test_ilk_giris_telefonu_tanitmadan_veri_vermez(client: Client, technician: User) -> None:
    assert client.get("/api/session").json()["state"] == "anonymous"
    assert login(client, technician.email).status_code == 200
    assert client.get("/api/session").json() == {"state": "mfa_setup", "user": None}
    assert client.get("/api/me").status_code == 401

    enroll(client)

    assert client.get("/api/session").json()["state"] == "ready"
    assert client.get("/api/me").json()["email"] == technician.email
    assert actions() == ["login", "mfa.enrolled"]


def test_sonraki_giris_kod_ister(client: Client, technician: User) -> None:
    login(client, technician.email)
    secret = enroll(client)
    cache.clear()  # aynı 30 saniyenin kodu ikinci kez kabul edilmiyor, testte beklemeyelim

    other = Client()
    response = login(other, technician.email)
    assert response.status_code == 401
    pending = [f["id"] for f in response.json()["data"]["flows"] if f.get("is_pending")]
    assert pending == ["mfa_authenticate"]
    assert other.get("/api/me").status_code == 401

    url = AUTH + "auth/2fa/authenticate"
    assert other.post(url, {"code": "000000"}, "application/json").status_code == 400
    assert other.get("/api/me").status_code == 401
    assert other.post(url, {"code": totp_code(secret)}, "application/json").status_code == 200
    assert other.get("/api/me").status_code == 200
    assert "mfa.failed" in actions()


def test_kurtarma_kodu_bir_kez_calisir(client: Client, technician: User) -> None:
    login(client, technician.email)
    enroll(client)
    codes = client.get(AUTH + "account/authenticators/recovery-codes").json()["data"]
    code = codes["unused_codes"][0]

    for expected in (200, 400):
        other = Client()
        login(other, technician.email)
        response = other.post(AUTH + "auth/2fa/authenticate", {"code": code}, "application/json")
        assert response.status_code == expected


def test_telefon_tanitilmadan_acilan_eski_oturum_iceri_giremez(technician: User) -> None:
    attacker, owner = Client(), Client()
    login(attacker, technician.email)
    login(owner, technician.email)
    enroll(owner)

    assert owner.get("/api/me").status_code == 200
    assert attacker.get("/api/me").status_code == 401
    # Kurtarma kodlarını okuyabilseydi ikinci adımı onlarla aşardı.
    url = AUTH + "account/authenticators/recovery-codes"
    assert attacker.get(url).status_code == 401
    assert owner.get(url).status_code == 200
    # Eski oturum ikinci bir telefon da tanıtamaz.
    assert (
        attacker.post(
            AUTH + "account/authenticators/totp", {"code": "123456"}, "application/json"
        ).status_code
        != 200
    )


def test_kapatilan_hesabin_acik_oturumu_hemen_duser(client: Client, technician: User) -> None:
    login(client, technician.email)
    enroll(client)
    User.objects.filter(pk=technician.pk).update(is_active=False)
    assert client.get("/api/me").status_code == 401
    assert login(Client(), technician.email).status_code != 200


def test_parola_denemesi_sinirli(client: Client, technician: User) -> None:
    for _ in range(5):
        login(client, technician.email, "yanlis")
    response = login(client, technician.email)  # doğru parola bile artık geçmez
    assert response.status_code in (400, 429)
    assert client.get("/api/session").json()["state"] == "anonymous"


def test_telefon_kodu_denemesi_sinirli(client: Client, technician: User) -> None:
    login(client, technician.email)
    secret = enroll(client)
    cache.clear()
    other = Client()
    login(other, technician.email)
    url = AUTH + "auth/2fa/authenticate"
    for _ in range(12):
        other.post(url, {"code": "000000"}, "application/json")
    assert other.post(url, {"code": totp_code(secret)}, "application/json").status_code != 200


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "auth/signup"),
        ("post", "auth/password/request"),
        ("post", "auth/password/reset"),
        ("post", "account/email"),
        ("delete", "account/authenticators/totp"),
        ("post", "account/authenticators/recovery-codes"),
    ],
)
def test_kullanmadigim_giris_uclari_kapali(client: Client, method: str, path: str) -> None:
    assert getattr(client, method)(AUTH + path).status_code == 404
    assert getattr(client, method)(AUTH + path + "/").status_code == 404


def test_csrf_olmadan_giris_yapilamaz(technician: User) -> None:
    client = Client(enforce_csrf_checks=True)
    assert login(client, technician.email).status_code == 403


def test_telefon_anahtari_sifreli_durur(client: Client, technician: User) -> None:
    login(client, technician.email)
    secret = enroll(client)
    stored = Authenticator.objects.get(user=technician, type="totp").data
    assert secret not in str(stored)


def test_sifirlama_komutu_oturumu_ve_telefonu_siler(client: Client, technician: User) -> None:
    login(client, technician.email)
    enroll(client)
    call_command("reset_mfa", technician.email)
    assert not Authenticator.objects.filter(user=technician).exists()
    assert client.get("/api/session").json()["state"] == "anonymous"
    assert actions()[-1] == "mfa.reset"


def test_api_uclari_varsayilan_olarak_kapali(client: Client) -> None:
    """Bilerek açtığım iki uç dışında her uç girişsiz 401 döner. Yeni uçlar da buraya girer."""
    public = {("get", "/api/health"), ("get", "/api/session")}
    assert public < operations()
    ids = {"customer_id": 1, "contact_id": 1, "user_id": 1, "folder_id": 1}
    for method, path in sorted(operations() - public):
        response = getattr(client, method)(fill(path, ids))
        assert response.status_code == 401, f"{method} {path}"
