"""
Configuração usada só para rodar os testes automatizados:
    python manage.py test --settings=config.settings_teste

Os testes rodam num banco SQLite temporário, na memória do computador. Nada é gravado
no banco da nuvem: nem no de demonstração nem no de produção. O banco some ao fim dos testes.
"""
from .settings import *  # noqa: F401,F403

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # só acelera os testes
