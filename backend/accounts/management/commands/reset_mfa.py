from typing import Any

from allauth.mfa.models import Authenticator
from django.contrib.sessions.models import Session
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction

from accounts.audit import record
from accounts.models import User


class Command(BaseCommand):
    help = "Telefonunu ve kurtarma kodlarını kaybeden kişinin ikinci adımını sıfırlar."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("email")

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        user = User.objects.filter(email=options["email"].strip().lower()).first()
        if user is None:
            raise CommandError("Bu adresle bir kullanıcı yok.")
        Authenticator.objects.filter(user=user).delete()
        for session in Session.objects.iterator():
            if session.get_decoded().get("_auth_user_id") == str(user.pk):
                session.delete()
        record("mfa.reset", target=user, source="command")
        self.stdout.write("Sıfırlandı. Kişi bir sonraki girişinde telefonunu yeniden tanıtacak.")
