"""Giriş olaylarını denetim kaydına yazar."""

from typing import Any

from allauth.account.internal.flows.login import record_authentication
from allauth.account.signals import password_changed
from allauth.mfa.models import Authenticator
from allauth.mfa.signals import authentication_failed, authenticator_added
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver
from django.http import HttpRequest

from accounts.audit import record
from accounts.models import User


@receiver(user_logged_in)
def on_login(request: HttpRequest, user: User, **kwargs: Any) -> None:
    record("login", actor=user, request=request, target=user)


@receiver(user_logged_out)
def on_logout(request: HttpRequest, user: User | None, **kwargs: Any) -> None:
    if user is not None:
        record("logout", actor=user, request=request, target=user)


@receiver(user_login_failed)
def on_login_failed(
    credentials: dict[str, Any], request: HttpRequest | None = None, **kwargs: Any
) -> None:
    # Yazılan adresi değil, yalnızca eşleşen hesabı saklarım: insanlar yanlışlıkla bu kutuya
    # parolasını da yazabiliyor.
    email = str(credentials.get("email") or "").strip().lower()
    user = User.objects.filter(email=email).first()
    record("login.failed", request=request, target=user)


@receiver(authentication_failed)
def on_mfa_failed(request: HttpRequest, user: User, **kwargs: Any) -> None:
    record("mfa.failed", request=request, target=user)


@receiver(authenticator_added)
def on_mfa_added(
    request: HttpRequest, user: User, authenticator: Authenticator, **kwargs: Any
) -> None:
    if authenticator.type == Authenticator.Type.TOTP:
        # Telefonu tanıtırken kodu girdi, bu oturum ikinci adımı geçmiş sayılır.
        record_authentication(request, user, method="mfa", type="totp")
        record("mfa.enrolled", actor=user, request=request, target=user)


@receiver(password_changed)
def on_password_changed(request: HttpRequest, user: User, **kwargs: Any) -> None:
    record("password.changed", actor=user, request=request, target=user)
