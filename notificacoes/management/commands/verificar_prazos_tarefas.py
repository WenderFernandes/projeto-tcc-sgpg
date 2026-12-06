from django.core.management.base import BaseCommand
from django.utils import timezone
from tarefas.models import Tarefa
from notificacoes.utils import (
    notificar_prazo_proximo,
    notificar_tarefa_atrasada
)

class Command(BaseCommand):
    help = 'Verifica prazos de tarefas e cria notificações'
    
    def handle(self, *args, **options):
        from notificacoes.tasks import verificar_prazos_tarefas_task
        resultado = verificar_prazos_tarefas_task()
        self.stdout.write(self.style.SUCCESS(f'✓ {resultado}'))
