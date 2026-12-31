import time

from allauth.account import app_settings
from allauth.account.adapter import DefaultAccountAdapter
from allauth.account.internal.flows.login import get_authentication_records
from allauth.mfa.adapter import DefaultMFAAdapter
from cryptography.fernet import Fernet
from django.conf import settings
from django.http import HttpRequest


class AccountAdapter(DefaultAccountAdapter):  # type: ignore[misc]
    def is_open_for_signup(self, request: HttpRequest) -> bool:
        return False  # hesabı yalnızca yönetici açar

    def is_reauthentication_required(self, *, app: str, **kwargs: object) -> bool:
        """Az önce giriş yapan kişiye parolasını hemen ikinci kez sormam."""
        records = get_authentication_records(self.request, self.request.user)
        if records and time.time() - records[-1]["at"] < app_settings.REAUTHENTICATION_TIMEOUT:
            return False
        return bool(super().is_reauthentication_required(app=app, **kwargs))

    def send_mail(self, template_prefix: str, email: str, context: dict[str, object]) -> None:
        """Mail gönderimi ticket aşamasında gelecek, o zamana kadar hiçbir mail çıkmaz."""


class MfaAdapter(DefaultMFAAdapter):  # type: ignore[misc]
    """Telefon kodunun anahtarı veritabanında şifreli durur."""

    def encrypt(self, text: str) -> str:
        return Fernet(settings.MFA_KEY).encrypt(text.encode()).decode()

    def decrypt(self, encrypted_text: str) -> str:
        return Fernet(settings.MFA_KEY).decrypt(encrypted_text.encode()).decode()
