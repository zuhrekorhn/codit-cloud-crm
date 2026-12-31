from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection
from django.http import HttpRequest, HttpResponse
from ninja import NinjaAPI

from accounts.api import router as accounts_router
from accounts.auth import MfaSession
from customers.api import router as customers_router
from customers.csv_import import describe
from vcenter.api import router as vcenter_router

# auth burada verildiği için yeni eklenen her uç kendiliğinden girişe kapalıdır.
api = NinjaAPI(
    title="Codit Cloud CRM",
    version="1",
    auth=MfaSession(),
    docs_url="/docs" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
)
api.add_router("", accounts_router)
api.add_router("", customers_router)
api.add_router("", vcenter_router)


@api.exception_handler(ValidationError)
def invalid(request: HttpRequest, error: ValidationError) -> HttpResponse:
    errors = [{"message": message} for message in describe(error)]
    return api.create_response(request, {"errors": errors}, status=400)


@api.get("/health", auth=None)
def health(request: HttpRequest) -> dict[str, str]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return {"status": "ok"}
