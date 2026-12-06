from django.core.management.base import BaseCommand
from django.utils import timezone
from tarefas.models import Tarefa, StatusTarefa


class Command(BaseCommand):
    help = 'Atualiza status de tarefas com prazo vencido para ATRASADA'

    def handle(self, *args, **options):
        from tarefas.tasks import atualizar_status_atrasadas_task
        resultado = atualizar_status_atrasadas_task()
        self.stdout.write(self.style.SUCCESS(resultado))
