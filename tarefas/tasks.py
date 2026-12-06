from celery import shared_task
from django.utils import timezone
from tarefas.models import Tarefa, StatusTarefa
import logging

logger = logging.getLogger(__name__)

@shared_task
def atualizar_status_atrasadas_task():
    """
    Atualiza status de tarefas com prazo vencido para ATRASADA.
    """
    hoje = timezone.now().date()
    qs = Tarefa.objects.filter(
        status__in=[StatusTarefa.NOVA, StatusTarefa.EM_ANDAMENTO],
        prazo__lt=hoje
    )
    count = qs.count()
    if count > 0:
        qs.update(status=StatusTarefa.ATRASADA)
        mensagem = f'{count} tarefa(s) atualizada(s) para ATRASADA'
    else:
        mensagem = 'Nenhuma tarefa precisou ser atualizada'
    
    logger.info(mensagem)
    return mensagem
