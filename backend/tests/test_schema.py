import json

from django.conf import settings

from config.api import api


def test_arayuzun_kullandigi_sema_guncel() -> None:
    """Arayüzün türleri bu dosyadan üretilir. Eskirse arayüz olmayan bir alana güvenir."""
    path = settings.BASE_DIR.parent / "frontend" / "openapi.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    current = json.loads(json.dumps(api.get_openapi_schema(), default=str))
    assert saved == current, "frontend klasöründe `npm run api` çalıştır."
