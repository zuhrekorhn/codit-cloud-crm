"""İkinci adımı geçmemiş bir oturum uygulamanın hiçbir verisine ulaşamaz."""

from allauth.account.internal.flows.login import get_authentication_records
from allauth.mfa.utils import is_mfa_enabled
from django.conf import settings
from django.http import HttpRequest
from ninja.errors import HttpError
from ninja.security import APIKeyCookie

from accounts.models import User


def current_user(request: HttpRequest) -> User | None:
    return request.user if isinstance(request.user, User) else None


def has_passed_mfa(request: HttpRequest) -> bool:
    """Bu oturum telefon kodunu girdi mi?

    Kullanıcının telefonu kayıtlı mı diye bakmak yetmez: parolayı bilen biri, kişi telefonunu
    kaydetmeden önce oturum açmış olabilir. Bu yüzden oturumun kendisine bakılır.
    """
    user = current_user(request)
    if user is None or not user.is_active or not is_mfa_enabled(user):
        return False
    return any(r.get("method") == "mfa" for r in get_authentication_records(request, user))


class MfaSession(APIKeyCookie):
    """API'nin varsayılan kapısı. Çerezle çalıştığı için CSRF kontrolünü de yapar."""

    param_name = settings.SESSION_COOKIE_NAME

    def authenticate(self, request: HttpRequest, key: str | None) -> User | None:
        return current_user(request) if has_passed_mfa(request) else None


class AdminSession(MfaSession):
    """Yalnızca yöneticinin kullanabildiği uçların kapısı."""

    def authenticate(self, request: HttpRequest, key: str | None) -> User | None:
        user = super().authenticate(request, key)
        if user is not None and not user.is_admin:
            raise HttpError(403, "Bunu yalnızca yönetici yapabilir.")
        return user


def session_user(request: HttpRequest) -> User:
    """MfaSession kapısından geçmiş bir istekte girişi yapan kişi."""
    user = current_user(request)
    if user is None:
        raise HttpError(401, "Giriş gerekli.")
    return user
