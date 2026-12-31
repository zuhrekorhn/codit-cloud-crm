from typing import Any

from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.forms import AdminUserCreationForm
from django.contrib.auth.models import Group
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from procrastinate.contrib.django.models import ProcrastinateJob

from accounts.audit import record
from accounts.auth import current_user, has_passed_mfa
from accounts.models import AuditLog, User

admin.site.site_header = "Codit Cloud CRM"
admin.site.site_title = "Codit Cloud CRM"
admin.site.index_title = "Yönetim"


def _has_permission(request: HttpRequest) -> bool:
    user = current_user(request)
    return user is not None and user.is_admin and has_passed_mfa(request)


def _login(request: HttpRequest, extra_context: dict[str, Any] | None = None) -> HttpResponse:
    # Ayrı bir giriş ekranı yok, herkes iki adımlı girişten geçer.
    return HttpResponseRedirect("/")


admin.site.has_permission = _has_permission  # type: ignore[method-assign]
admin.site.login = _login  # type: ignore[method-assign]

for model in (Group, EmailAddress, Authenticator, ProcrastinateJob):
    if admin.site.is_registered(model):
        admin.site.unregister(model)


class UserCreateForm(AdminUserCreationForm):
    usable_password = None  # type: ignore[assignment]

    class Meta:
        model = User
        fields = ("email", "full_name", "role")


@admin.register(User)
class UserAdmin(DjangoUserAdmin):  # type: ignore[type-arg]
    list_display = ("full_name", "email", "role", "is_active", "last_login")
    list_filter = ("role", "is_active")
    search_fields = ("full_name", "email")
    ordering = ("full_name",)
    filter_horizontal = ()
    fieldsets = (
        (None, {"fields": ("email", "full_name", "role", "can_triage", "is_active", "password")}),
    )
    add_form = UserCreateForm
    add_fieldsets = ((None, {"fields": ("email", "full_name", "role", "password1", "password2")}),)

    def has_delete_permission(self, request: HttpRequest, obj: User | None = None) -> bool:
        return False  # ayrılan kişi silinmez, kapatılır

    def save_model(self, request: HttpRequest, obj: User, form: Any, change: bool) -> None:
        super().save_model(request, obj, form, change)
        changes = {
            name: form.cleaned_data[name]
            for name in form.changed_data
            if name in {"role", "can_triage", "is_active"}
        }
        record(
            "user.updated" if change else "user.created",
            actor=current_user(request),
            request=request,
            target=obj,
            **changes,
        )

    def log_change(self, request: HttpRequest, obj: User, message: Any) -> Any:
        if "/password/" in request.path:
            record("password.reset", actor=current_user(request), request=request, target=obj)
        return super().log_change(request, obj, message)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    list_display = ("created_at", "actor", "action", "target_type", "target_id", "ip")
    list_filter = ("action",)
    date_hierarchy = "created_at"

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: object = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: object = None) -> bool:
        return False
