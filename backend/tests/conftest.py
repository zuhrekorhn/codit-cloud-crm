import re
import time
from typing import Any

import pytest
from allauth.mfa.totp.internal.auth import format_hotp_value, hotp_value
from django.core.cache import cache
from django.db import transaction
from django.test import Client

from accounts.models import User
from config.api import api

PASSWORD = "uzun-bir-test-parolasi"
AUTH = "/_allauth/browser/v1/"


def totp_code(secret: str) -> str:
    # Kod 30 saniyede bir değişir. Son anda hesaplanan kod sunucuya varana kadar eskirdi.
    left = 30 - time.time() % 30
    if left < 2:
        time.sleep(left)
    return str(format_hotp_value(hotp_value(secret, int(time.time()) // 30)))


def login(client: Client, email: str, password: str = PASSWORD) -> Any:
    return client.post(
        AUTH + "auth/login", {"email": email, "password": password}, "application/json"
    )


def enroll(client: Client) -> str:
    """Telefonu tanıtır ve gizli anahtarı döner."""
    secret = client.get(AUTH + "account/authenticators/totp").json()["meta"]["secret"]
    response = client.post(
        AUTH + "account/authenticators/totp", {"code": totp_code(secret)}, "application/json"
    )
    assert response.status_code == 200, response.content
    return str(secret)


def signed_in(user: User) -> Client:
    """İki adımı da geçmiş bir tarayıcı."""
    client = Client()
    assert login(client, user.email).status_code == 200
    enroll(client)
    return client


def operations() -> set[tuple[str, str]]:
    """API'deki bütün uçlar. Listeyi elle tutmam, OpenAPI'den okurum: yeni uç gözden kaçmasın."""
    paths = api.get_openapi_schema()["paths"]
    return {(method, path) for path, methods in paths.items() for method in methods}


def fill(path: str, values: dict[str, int]) -> str:
    """/api/customers/{customer_id} içindeki yerlere numara koyar."""
    return re.sub(r"\{(\w+)\}", lambda match: str(values[match[1]]), path)


@pytest.fixture(autouse=True)
def _setup(db: None, monkeypatch: pytest.MonkeyPatch) -> None:
    # Testler tek bir açık işlemde çalışır ve o işlem hiç onaylanmaz. Onayı bekleyen işler,
    # örneğin "telefon tanıtıldı" sinyali, gerçekteki gibi istek bitmeden çalışsın.
    monkeypatch.setattr(transaction, "on_commit", lambda func, **kwargs: func())
    cache.clear()  # deneme sayaçları testten teste taşınmasın


@pytest.fixture
def admin_user() -> User:
    return User.objects.create_superuser("yonetici@ornek.example", PASSWORD, full_name="Yönetici")


@pytest.fixture
def technician() -> User:
    return User.objects.create_user("teknik@ornek.example", PASSWORD, full_name="Teknik Kişi")
