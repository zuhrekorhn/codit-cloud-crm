from collections.abc import Callable

from django.http import HttpRequest, HttpResponse, JsonResponse

from accounts.auth import has_passed_mfa

# Yalnızca kullandığım giriş uçları açık. Kütüphane güncellenip yeni uç getirse bile kapalı kalır.
# Telefonu kaldırma (DELETE totp) da kapalı: açık bir oturumu ele geçiren telefonu değiştirememeli.
ALLOWED = {
    "auth/session": {"GET", "DELETE"},
    "auth/login": {"POST"},
    "auth/reauthenticate": {"POST"},
    "auth/2fa/authenticate": {"POST"},
    "account/authenticators/totp": {"GET", "POST"},
    "account/authenticators/recovery-codes": {"GET"},
    "account/password/change": {"POST"},
}
# Kütüphane bunlar için yalnızca parolaya bakıyor. Parolayı bilen biri kurtarma kodlarını okuyup
# ikinci adımı aşabilirdi, bu yüzden oturumun telefon kodunu geçmiş olması da gerekir.
NEEDS_MFA = {"account/authenticators/recovery-codes", "account/password/change"}
PREFIX = "/_allauth/"


class AuthEndpointAllowlist:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if request.path.startswith(PREFIX):
            endpoint = request.path.removeprefix(PREFIX + "browser/v1/")
            if request.method not in ALLOWED.get(endpoint, set()):
                return JsonResponse({"status": 404}, status=404)
            if endpoint in NEEDS_MFA and not has_passed_mfa(request):
                return JsonResponse({"status": 401}, status=401)
        return self.get_response(request)
