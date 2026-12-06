"""
Signals para dispatchar notificações automáticas de tarefas.

Este módulo captura eventos relacionados a tarefas e dispara notificações
para os usuários relevantes, trabalhando em conjunto com o sistema de auditoria.
"""

import logging
from django.db import transaction
from django.db.models.signals import post_save, pre_save, pre_delete, m2m_changed
from django.dispatch import receiver

from .models import Tarefa, ComentarioTarefa, StatusTarefa
from .notificacao_utils import (
    notificar_tarefa_criada,
    notificar_tarefa_editada,
    notificar_tarefa_concluida,
    notificar_tarefa_cancelada,
    notificar_tarefa_reaberta,
    notificar_tarefa_iniciada,
    notificar_tarefa_excluida,
    notificar_comentario_adicionado,
    notificar_comentario_editado,
    notificar_comentario_excluido,
    notificar_participante_adicionado,
    notificar_participante_removido,
    notificar_responsavel_alterado,
)

logger = logging.getLogger(__name__)



# Campos que geram notificações específicas
CAMPOS_RELEVANTES = {
    'titulo': 'Título',
    'descricao': 'Descrição',
    'categoria': 'Categoria',
    'nucleo': 'Núcleo',
    'responsavel': 'Responsável',
    'status': 'Status',
    'prioridade': 'Prioridade',
    'data_inicio': 'Data de Início',
    'prazo': 'Prazo',
    'observacoes': 'Observações',
}



@receiver(pre_save, sender=Tarefa)
def capturar_estado_anterior_notificacao(sender, instance, **kwargs):
    """
    Captura o estado anterior da tarefa para comparação nas notificações.
    
    Nota: Este signal trabalha em conjunto com o signal de auditoria,
    mas mantém dados separados em _notif_estado_anterior.
    """
    if instance.pk:
        try:
            tarefa_atual = Tarefa.objects.get(pk=instance.pk)
            instance._notif_estado_anterior = {}
            instance._notif_is_new = False
            
            for campo in CAMPOS_RELEVANTES.keys():
                instance._notif_estado_anterior[campo] = getattr(tarefa_atual, campo)
                
        except Tarefa.DoesNotExist:
            instance._notif_is_new = True
            instance._notif_estado_anterior = {}
    else:
        instance._notif_is_new = True
        instance._notif_estado_anterior = {}



@receiver(post_save, sender=Tarefa)
def notificar_alteracao_tarefa(sender, instance, created, **kwargs):
    """
    Dispara notificações quando uma tarefa é criada ou editada.
    
    Para criação: notifica sobre nova tarefa
    Para edição: notifica sobre campos alterados, conclusão, cancelamento, reabertura
    """
    if getattr(instance, '_skip_notifications', False):
        return
    
    usuario = getattr(instance, '_usuario_alteracao', None)
    
    if not usuario:
        # Na criação, usa criado_por como autor
        if created:
            usuario = instance.criado_por
        else:
            logger.warning(f"Tarefa {instance.id} alterada sem _usuario_alteracao definido")
            return
    
    # Usar transaction.on_commit para garantir que notificações só sejam
    # enviadas após a transação ser bem-sucedida
    if created:
        transaction.on_commit(
            lambda: _notificar_criacao(instance, usuario)
        )
    else:
        transaction.on_commit(
            lambda: _notificar_edicao(instance, usuario)
        )


def _notificar_criacao(tarefa, usuario):
    """Helper para notificar criação de tarefa."""
    try:
        notificar_tarefa_criada(tarefa, usuario)
    except Exception as e:
        logger.error(f"Erro ao notificar criação de tarefa {tarefa.id}: {e}")


def _notificar_edicao(tarefa, usuario):
    """Helper para notificar edição de tarefa."""
    try:
        estado_anterior = getattr(tarefa, '_notif_estado_anterior', {})
        
        status_anterior = estado_anterior.get('status')
        status_novo = tarefa.status
        
        if status_anterior != status_novo:
            # Início de tarefa (NOVA -> EM_ANDAMENTO com data_inicio_real definida)
            if status_anterior == StatusTarefa.NOVA and status_novo == StatusTarefa.EM_ANDAMENTO:
                if tarefa.data_inicio_real:
                    notificar_tarefa_iniciada(tarefa, usuario)
                    return  # Não notificar outras alterações junto com início
            
            if status_novo == StatusTarefa.CONCLUIDA:
                notificar_tarefa_concluida(tarefa, usuario)
                return  # Não notificar outras alterações junto com conclusão
            
            elif status_novo == StatusTarefa.CANCELADA:
                notificar_tarefa_cancelada(tarefa, usuario)
                return
            
            elif status_anterior in [StatusTarefa.CONCLUIDA, StatusTarefa.CANCELADA]:
                notificar_tarefa_reaberta(tarefa, usuario)
                # Continua para notificar as demais alterações
        
        responsavel_anterior = estado_anterior.get('responsavel')
        responsavel_novo = tarefa.responsavel
        
        if responsavel_anterior != responsavel_novo:
            notificar_responsavel_alterado(
                tarefa,
                responsavel_anterior,
                responsavel_novo,
                usuario
            )
        
        for campo, label in CAMPOS_RELEVANTES.items():
            # Pular status e responsável (já tratados acima)
            if campo in ['status', 'responsavel']:
                continue
            
            valor_anterior = estado_anterior.get(campo)
            valor_novo = getattr(tarefa, campo)
            
            # Comparar valores (considerando FKs)
            if hasattr(valor_anterior, 'pk'):
                anterior_id = valor_anterior.pk if valor_anterior else None
            else:
                anterior_id = valor_anterior
                
            if hasattr(valor_novo, 'pk'):
                novo_id = valor_novo.pk if valor_novo else None
            else:
                novo_id = valor_novo
            
            if anterior_id != novo_id:
                anterior_legivel = _get_valor_legivel_campo(campo, valor_anterior)
                novo_legivel = _get_valor_legivel_campo(campo, valor_novo)
                
                notificar_tarefa_editada(
                    tarefa,
                    usuario,
                    label,
                    anterior_legivel,
                    novo_legivel
                )
                
                # Notificar apenas a primeira alteração significativa
                # para evitar múltiplas notificações na mesma edição
                break
                
    except Exception as e:
        logger.error(f"Erro ao notificar edição de tarefa {tarefa.id}: {e}")


def _get_valor_legivel_campo(campo, valor):
    """Converte valor de campo para formato legível."""
    if valor is None:
        return "(vazio)"
    
    if hasattr(valor, '__str__') and campo in ['categoria', 'nucleo', 'responsavel']:
        return str(valor)
    
    if campo == 'status':
        for choice_value, choice_label in StatusTarefa.choices:
            if choice_value == valor:
                return choice_label
        return str(valor)
    
    if campo == 'prioridade':
        from .models import PrioridadeTarefa
        for choice_value, choice_label in PrioridadeTarefa.choices:
            if choice_value == valor:
                return choice_label
        return str(valor)
    
    if campo in ['data_inicio', 'prazo'] and hasattr(valor, 'strftime'):
        return valor.strftime('%d/%m/%Y')
    
    texto = str(valor)
    if len(texto) > 100:
        return texto[:100] + "..."
    return texto



@receiver(pre_delete, sender=Tarefa)
def notificar_exclusao_tarefa(sender, instance, **kwargs):
    """
    Notifica antes de excluir uma tarefa.
    
    Usa pre_delete porque precisamos dos dados da tarefa ainda no banco
    para obter participantes, responsável, etc.
    """
    usuario = getattr(instance, '_usuario_exclusao', None)
    
    if not usuario:
        logger.warning(f"Tarefa {instance.id} excluída sem _usuario_exclusao definido")
        return
    
    try:
        # Notificar imediatamente (pre_delete, não precisamos de on_commit)
        notificar_tarefa_excluida(instance, usuario)
    except Exception as e:
        logger.error(f"Erro ao notificar exclusão de tarefa {instance.id}: {e}")



@receiver(post_save, sender=ComentarioTarefa)
def notificar_comentario(sender, instance, created, **kwargs):
    """
    Notifica sobre adição ou edição de comentário.
    """
    try:
        if created:
            transaction.on_commit(
                lambda: notificar_comentario_adicionado(instance)
            )
        else:
            usuario = getattr(instance, '_usuario_alteracao', instance.usuario)
            transaction.on_commit(
                lambda: notificar_comentario_editado(instance, usuario)
            )
    except Exception as e:
        logger.error(f"Erro ao notificar comentário: {e}")


@receiver(pre_delete, sender=ComentarioTarefa)
def notificar_exclusao_comentario(sender, instance, **kwargs):
    """
    Notifica sobre exclusão de comentário.
    """
    usuario = getattr(instance, '_usuario_exclusao', None)
    
    if not usuario:
        return
    
    try:
        # Capturar informações antes da exclusão
        tarefa = instance.tarefa
        texto_preview = instance.texto[:100] + "..." if len(instance.texto) > 100 else instance.texto
        
        notificar_comentario_excluido(tarefa, usuario, texto_preview)
    except Exception as e:
        logger.error(f"Erro ao notificar exclusão de comentário: {e}")



@receiver(m2m_changed, sender=Tarefa.participantes.through)
def notificar_alteracao_participantes(sender, instance, action, pk_set, **kwargs):
    """
    Notifica sobre adição ou remoção de participantes.
    """
    from accounts.models import User
    
    usuario = getattr(instance, '_usuario_alteracao', None)
    if not usuario:
        return
    
    try:
        if action == 'post_add' and pk_set:
            participantes = User.objects.filter(pk__in=pk_set)
            
            for participante in participantes:
                transaction.on_commit(
                    lambda p=participante: notificar_participante_adicionado(instance, p, usuario)
                )
        
        elif action == 'post_remove' and pk_set:
            participantes = User.objects.filter(pk__in=pk_set)
            
            for participante in participantes:
                transaction.on_commit(
                    lambda p=participante: notificar_participante_removido(instance, p, usuario)
                )
                
    except Exception as e:
        logger.error(f"Erro ao notificar alteração de participantes: {e}")
