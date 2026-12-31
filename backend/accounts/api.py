from typing import Literal

from allauth.mfa.utils import is_mfa_enabled
from django.http import HttpRequest
from django.middleware.csrf import get_token
from ninja import Router, Schema

from accounts.auth import current_user, has_passed_mfa

router = Router(tags=["accounts"])


class UserOut(Schema):
    id: int
    email: str
    full_name: str
    role: Literal["admin", "technician"]


class SessionOut(Schema):
    # anonymous: giriş yapmamış, mfa_setup: telefonunu tanıtmalı, ready: içeride
    state: Literal["anonymous", "mfa_setup", "ready"]
    user: UserOut | None


@router.get("/session", response=SessionOut, auth=None)
def session(request: HttpRequest) -> dict[str, object]:
    """Arayüz açılışta hangi ekranı göstereceğini buradan öğrenir. CSRF çerezini de verir."""
    get_token(request)
    user = current_user(request)
    if has_passed_mfa(request):
        return {"state": "ready", "user": user}
    if user is not None and not is_mfa_enabled(user):
        return {"state": "mfa_setup", "user": None}
    return {"state": "anonymous", "user": None}


@router.get("/me", response=UserOut)
def me(request: HttpRequest) -> object:
    return request.user
