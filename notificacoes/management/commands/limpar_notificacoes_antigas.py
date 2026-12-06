from django.core.management.base import BaseCommand
from notificacoes.models import Notificacao

class Command(BaseCommand):
    help = 'Remove notificações lidas com mais de 90 dias'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--dias',
            type=int,
            default=90,
            help='Número de dias para considerar antigas'
        )
    
    def handle(self, *args, **options):
        dias = options['dias']
        from notificacoes.tasks import limpar_notificacoes_antigas_task
        resultado = limpar_notificacoes_antigas_task(dias=dias)
        self.stdout.write(self.style.SUCCESS(f'✓ {resultado}'))
