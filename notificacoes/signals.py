from django.db.models.signals import post_save, m2m_changed
from django.dispatch import receiver
from django.apps import apps
from tarefas.models import Tarefa, ComentarioTarefa
from .utils import (
    notificar_atribuicao_tarefa,
    notificar_comentario_tarefa
)

@receiver(post_save, sender=Tarefa)
def notificar_criacao_tarefa(sender, instance, created, **kwargs):
    """Notifica quando tarefa é criada"""
    if created:
        if instance.responsavel != instance.criado_por and instance.responsavel:
            notificar_atribuicao_tarefa(
                tarefa=instance,
                usuario=instance.responsavel,
                papel='responsavel'
            )


@receiver(m2m_changed, sender=Tarefa.participantes.through)
def notificar_participantes_adicionados(sender, instance, action, pk_set, **kwargs):
    """Notifica quando participantes são adicionados"""
    if action == 'post_add':
        from accounts.models import User
        for user_id in pk_set:
            try:
                usuario = User.objects.get(pk=user_id)
                if usuario != instance.criado_por:
                    notificar_atribuicao_tarefa(
                        tarefa=instance,
                        usuario=usuario,
                        papel='participante'
                    )
            except User.DoesNotExist:
                pass


# Notificações de comentários são tratadas em tarefas/notificacao_signals.py.

