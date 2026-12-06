from celery import shared_task
from django.utils import timezone
import logging

logger = logging.getLogger(__name__)

@shared_task
def verificar_prazos_tarefas_task():
    from tarefas.models import Tarefa, StatusTarefa
    from notificacoes.utils import (
        notificar_prazo_proximo,
        notificar_tarefa_atrasada
    )

    hoje = timezone.now().date()
    tarefas = Tarefa.objects.exclude(status__in=[StatusTarefa.CONCLUIDA, StatusTarefa.CANCELADA])

    notificacoes_criadas = 0

    for tarefa in tarefas:
        if not tarefa.prazo:
            continue

        dias_restantes = (tarefa.prazo - hoje).days

        if dias_restantes < 0:
            notif = notificar_tarefa_atrasada(tarefa)
            if notif:
                notificacoes_criadas += 1
        elif dias_restantes in [0, 1, 3]:
            notif = notificar_prazo_proximo(tarefa, dias_restantes)
            if notif:
                notificacoes_criadas += 1
                
    mensagem = f'{notificacoes_criadas} notificações de prazo criadas'
    logger.info(mensagem)
    return mensagem

@shared_task
def limpar_notificacoes_antigas_task(dias=90):
    from notificacoes.models import Notificacao
    
    quantidade, _ = Notificacao.objects.limpar_antigas(dias=dias)
    mensagem = f'{quantidade} notificações antigas removidas'
    logger.info(mensagem)
    return mensagem
