# Carrega o app Celery junto com o Django para registrar as tasks.

from .celery import app as celery_app

__all__ = ('celery_app',)
