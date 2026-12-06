import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'sgpg.settings')

app = Celery('sgpg')

# As opções com prefixo CELERY_ vêm do settings do Django
app.config_from_object('django.conf:settings', namespace='CELERY')

# Descobre os módulos tasks.py dos apps instalados
app.autodiscover_tasks()


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Tarefa de depuração para testar o Celery."""
    print(f'Request: {self.request!r}')
