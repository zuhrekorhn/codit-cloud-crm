from collections import defaultdict
from collections.abc import Iterable
from datetime import date
from typing import Any

from django.db.models import Prefetch
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from ninja import File, Form, Router, Schema, Status, UploadedFile
from ninja.errors import HttpError

from accounts.audit import record
from accounts.auth import AdminSession, session_user
from accounts.models import User
from customers import csv_import, services
from customers.models import Assignment, Contact, Customer

router = Router(tags=["customers"])
# Bunu taşıyan uçlar teknik kullanıcıya kayıt var mı yok mu bakmadan 403 döner. Ayrı bir router
# kullanmam: iki router aynı adresi paylaşırsa Django ilkinde durur, ikincisine hiç ulaşılamaz.
ADMIN_ONLY = AdminSession()


# Alanların varsayılanı yok: düzenlerken gönderilmeyen alan sessizce boşalmasın, istek reddedilsin.
class ContactIn(Schema):
    full_name: str
    email: str
    job_title: str
    phone: str
    can_approve_access: bool
    is_active: bool


class ContactOut(ContactIn):
    id: int


class CustomerFields(Schema):
    name: str
    legal_name: str
    tax_office: str
    phone: str
    address: str
    status: Customer.Status
    support_level: Customer.SupportLevel
    backup: Customer.Backup
    contract_start: date | None
    contract_end: date | None
    notes: str
    domains: list[str]


class CustomerIn(CustomerFields):
    tax_number: str


class CustomerCreate(CustomerIn):
    contacts: list[ContactIn]


class CustomerOut(CustomerFields):
    id: int
    contacts: list[ContactOut]
    # İkisi de yalnızca yöneticiye dolu gelir.
    tax_number: str | None
    assigned_to: list[str] | None


class CustomerRow(Schema):
    id: int
    name: str
    status: Customer.Status
    support_level: Customer.SupportLevel
    contract_end: date | None
    contacts: list[str]  # firmada çalışan yetkililerin adları, ilk eklenen başta


class TeamMember(Schema):
    id: int
    full_name: str
    email: str
    role: User.Role
    customer_ids: list[int]


class AssignmentIn(Schema):
    customer_ids: list[int]


class ImportResult(Schema):
    customers: int
    contacts: int


class ImportProblem(Schema):
    line: int
    message: str


class ImportErrors(Schema):
    errors: list[ImportProblem]


def _split(payload: CustomerIn) -> tuple[dict[str, Any], list[str]]:
    data = payload.dict(exclude={"contacts", "domains"})
    return {k: v.strip() if type(v) is str else v for k, v in data.items()}, payload.domains


def _contact_data(payload: ContactIn) -> dict[str, Any]:
    return {k: v.strip() if isinstance(v, str) else v for k, v in payload.dict().items()}


def _detail(customer: Customer, user: User) -> dict[str, Any]:
    names = [f for f in CustomerFields.model_fields if f != "domains"]
    return {
        **{name: getattr(customer, name) for name in names},
        "id": customer.pk,
        "domains": [d.domain for d in customer.domains.all()],
        "contacts": list(customer.contacts.all()),
        "tax_number": customer.tax_number if user.is_admin else None,
        "assigned_to": [
            a.user.full_name
            for a in customer.assignments.filter(
                user__is_active=True, user__role=User.Role.TECHNICIAN
            )
            .select_related("user")
            .order_by("user__full_name")
        ]
        if user.is_admin
        else None,
    }


def _visible(request: HttpRequest, customer_id: int) -> Customer:
    """Yetkisiz kayıt ile olmayan kayıt aynı cevabı verir: 404."""
    customer: Customer = get_object_or_404(
        Customer.objects.for_user(session_user(request)), pk=customer_id
    )
    return customer


@router.get("/customers", response=list[CustomerRow])
def list_customers(request: HttpRequest) -> list[dict[str, Any]]:
    active = Contact.unscoped.filter(is_active=True).order_by("id")
    rows = Customer.objects.for_user(session_user(request)).prefetch_related(
        Prefetch("contacts", queryset=active, to_attr="active_contacts")
    )
    return [
        {
            "id": c.pk,
            "name": c.name,
            "status": c.status,
            "support_level": c.support_level,
            "contract_end": c.contract_end,
            "contacts": [contact.full_name for contact in c.active_contacts],
        }
        for c in rows
    ]


@router.post("/customers", response={201: CustomerOut}, auth=ADMIN_ONLY)
def create_customer(request: HttpRequest, payload: CustomerCreate) -> Status[dict[str, Any]]:
    if not payload.contacts:
        raise HttpError(400, "En az bir yetkili gerekli.")
    user = session_user(request)
    data, domains = _split(payload)
    contacts = [_contact_data(c) for c in payload.contacts]
    customer = services.create_customer(request, user, data, domains, contacts)
    return Status(201, _detail(customer, user))


@router.get("/customers/import/template", response=None, auth=ADMIN_ONLY)
def import_template(request: HttpRequest) -> HttpResponse:
    return HttpResponse(
        csv_import.template(),
        content_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="musteri-sablonu.csv"'},
    )


@router.post("/customers/import", response={200: ImportResult, 400: ImportErrors}, auth=ADMIN_ONLY)
def import_customers(
    request: HttpRequest, file: File[UploadedFile], dry_run: Form[bool]
) -> Status[dict[str, Any]]:
    # Büyük dosyanın tamamını belleğe almam, sınırı aştığını görmek için bir bayt fazlası yeter.
    content = file.read(csv_import.MAX_BYTES + 1)
    try:
        customers, contacts = csv_import.import_customers(
            request, session_user(request), content, dry_run=dry_run
        )
    except csv_import.CsvImportError as error:
        return Status(400, {"errors": error.errors})
    return Status(200, {"customers": customers, "contacts": contacts})


@router.get("/customers/{int:customer_id}", response=CustomerOut)
def get_customer(request: HttpRequest, customer_id: int) -> dict[str, Any]:
    customer = _visible(request, customer_id)
    user = session_user(request)
    record("customer.view", actor=user, request=request, target=customer, customer_id=customer.pk)
    return _detail(customer, user)


@router.put("/customers/{int:customer_id}", response=CustomerOut, auth=ADMIN_ONLY)
def update_customer(request: HttpRequest, customer_id: int, payload: CustomerIn) -> dict[str, Any]:
    customer = _visible(request, customer_id)
    user = session_user(request)
    data, domains = _split(payload)
    services.update_customer(request, user, customer, data, domains)
    return _detail(customer, user)


@router.post("/customers/{int:customer_id}/contacts", response={201: CustomerOut}, auth=ADMIN_ONLY)
def add_contact(
    request: HttpRequest, customer_id: int, payload: ContactIn
) -> Status[dict[str, Any]]:
    customer = _visible(request, customer_id)
    user = session_user(request)
    services.save_contact(request, user, Contact(customer=customer), _contact_data(payload))
    return Status(201, _detail(customer, user))


@router.put(
    "/customers/{int:customer_id}/contacts/{int:contact_id}", response=CustomerOut, auth=ADMIN_ONLY
)
def update_contact(
    request: HttpRequest, customer_id: int, contact_id: int, payload: ContactIn
) -> dict[str, Any]:
    customer = _visible(request, customer_id)
    user = session_user(request)
    contact = get_object_or_404(Contact.objects.for_user(user), pk=contact_id, customer=customer)
    services.save_contact(request, user, contact, _contact_data(payload))
    return _detail(customer, user)


def _members(actor: User, users: Iterable[User]) -> list[dict[str, Any]]:
    customers: dict[int, list[int]] = defaultdict(list)
    assignments = Assignment.objects.for_user(actor).filter(user__in=users).order_by("customer_id")
    for user_id, customer_id in assignments.values_list("user_id", "customer_id"):
        customers[user_id].append(customer_id)
    return [
        {
            "id": user.pk,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
            "customer_ids": customers[user.pk],
        }
        for user in users
    ]


@router.get("/team", response=list[TeamMember], auth=ADMIN_ONLY)
def team(request: HttpRequest) -> list[dict[str, Any]]:
    users = User.objects.filter(is_active=True).order_by("full_name")
    return _members(session_user(request), users)


@router.put("/team/{int:user_id}/customers", response=TeamMember, auth=ADMIN_ONLY)
def assign_customers(request: HttpRequest, user_id: int, payload: AssignmentIn) -> dict[str, Any]:
    member = get_object_or_404(User, pk=user_id, is_active=True, role=User.Role.TECHNICIAN)
    actor = session_user(request)
    ids = set(payload.customer_ids)
    if Customer.objects.for_user(actor).filter(pk__in=ids).count() != len(ids):
        raise HttpError(400, "Listede artık olmayan bir müşteri var. Sayfayı yenile.")
    services.set_assignments(request, actor, member, ids)
    return _members(actor, [member])[0]
