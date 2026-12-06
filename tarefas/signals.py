"""
Signals para registro automático de histórico de tarefas.

Este módulo implementa o sistema de auditoria, registrando automaticamente
todas as alterações feitas em tarefas e comentários.
"""

from django.db.models.signals import post_save, pre_save, post_delete, m2m_changed
from django.dispatch import receiver
from django.utils import timezone

from .models import Tarefa, ComentarioTarefa, HistoricoTarefa, AcaoHistorico



# Campos registrados no histórico quando alterados
CAMPOS_MONITORADOS = {
    'titulo': 'Título',
    'descricao': 'Descrição',
    'categoria': 'Categoria',
    'nucleo': 'Núcleo',
    'responsavel': 'Responsável',
    'status': 'Status',
    'prioridade': 'Prioridade',
    'data_inicio': 'Data de Início',
    'prazo': 'Prazo',
    'data_conclusao': 'Data de Conclusão',
    'observacoes': 'Observações',
}



def _get_valor_legivel(tarefa, campo):
    """
    Retorna o valor de um campo de forma legível para o histórico.
    
    Converte ForeignKeys para nomes, datas para formatos legíveis, etc.
    """
    valor = getattr(tarefa, campo, None)
    
    if valor is None:
        return "(vazio)"
    
    if campo in ['categoria', 'nucleo', 'responsavel', 'criado_por']:
        return str(valor) if valor else "(vazio)"
    
    if campo == 'status':
        return tarefa.get_status_display()
    if campo == 'prioridade':
        return tarefa.get_prioridade_display()
    
    if campo in ['data_inicio', 'prazo']:
        return valor.strftime('%d/%m/%Y') if valor else "(vazio)"
    if campo == 'data_conclusao':
        return valor.strftime('%d/%m/%Y %H:%M') if valor else "(vazio)"
    
    if campo in ['descricao', 'observacoes']:
        texto = str(valor)
        if len(texto) > 100:
            return texto[:100] + "..."
        return texto
    
    return str(valor)



@receiver(pre_save, sender=Tarefa)
def capturar_estado_anterior(sender, instance, **kwargs):
    """
    Antes de salvar, captura o estado atual do banco para comparação.
    
    Armazena os valores em _estado_anterior para uso no post_save.
    """
    if instance.pk:
        try:
            tarefa_atual = Tarefa.objects.get(pk=instance.pk)
            instance._estado_anterior = {}
            instance._is_new = False
            
            for campo in CAMPOS_MONITORADOS.keys():
                instance._estado_anterior[campo] = getattr(tarefa_atual, campo)
                
        except Tarefa.DoesNotExist:
            instance._is_new = True
            instance._estado_anterior = {}
    else:
        instance._is_new = True
        instance._estado_anterior = {}



@receiver(post_save, sender=Tarefa)
def registrar_historico_tarefa(sender, instance, created, **kwargs):
    """
    Após salvar, registra as alterações no histórico.
    
    Para criação: registra ação CRIACAO
    Para edição: compara campos e registra cada alteração
    """
    # Evitar loop infinito e verificar se há usuário
    if getattr(instance, '_skip_history', False):
        return
    
    # A view deve definir o usuário antes de salvar
    usuario = getattr(instance, '_usuario_alteracao', None)
    
    if not usuario:
        # Na criação, usa criado_por como autor
        if created:
            usuario = instance.criado_por
        else:
            return
    
    if created:
        HistoricoTarefa.registrar(
            tarefa=instance,
            usuario=usuario,
            acao=AcaoHistorico.CRIACAO,
            descricao=f'Tarefa "{instance.titulo}" criada'
        )
    else:
        estado_anterior = getattr(instance, '_estado_anterior', {})
        
        # Uma ação de status gera uma única entrada, sem repetir os campos alterados junto
        status_changed = False
        status_action = None
        status_anterior = estado_anterior.get('status')
        status_novo = getattr(instance, 'status')
        
        if status_anterior != status_novo:
            status_changed = True
            from .models import StatusTarefa
            
            if status_novo == StatusTarefa.CONCLUIDA:
                status_action = AcaoHistorico.CONCLUSAO
            elif status_novo == StatusTarefa.CANCELADA:
                status_action = AcaoHistorico.CANCELAMENTO
            elif status_novo == StatusTarefa.EM_ANDAMENTO:
                # Se mudou para EM_ANDAMENTO, pode ser INICIO ou REABERTURA
                if status_anterior in [StatusTarefa.CONCLUIDA, StatusTarefa.CANCELADA]:
                    status_action = AcaoHistorico.REABERTURA
                else:
                    status_action = AcaoHistorico.INICIO
            elif status_anterior in [StatusTarefa.CONCLUIDA, StatusTarefa.CANCELADA]:
                # Se era CONCLUIDA/CANCELADA e mudou para outro status (mas não EM_ANDAMENTO)
                status_action = AcaoHistorico.REABERTURA
        
        # Campos automáticos ignorados em cada ação, para não duplicar a linha do tempo
        campos_automaticos_por_acao = {
            AcaoHistorico.CONCLUSAO: ['data_conclusao'],
            AcaoHistorico.INICIO: ['data_inicio'],
            AcaoHistorico.REABERTURA: ['data_conclusao'],
            AcaoHistorico.CANCELAMENTO: [],
        }
        
        campos_a_ignorar = []
        if status_action and status_action in campos_automaticos_por_acao:
            campos_a_ignorar = campos_automaticos_por_acao[status_action]
        
        for campo, label in CAMPOS_MONITORADOS.items():
            valor_anterior = estado_anterior.get(campo)
            valor_novo = getattr(instance, campo)
            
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
                if campo in campos_a_ignorar:
                    continue
                
                valor_anterior_legivel = _get_valor_legivel_from_value(campo, valor_anterior)
                valor_novo_legivel = _get_valor_legivel(instance, campo)
                
                acao = AcaoHistorico.EDICAO
                if campo == 'status' and status_action:
                    acao = status_action
                
                HistoricoTarefa.registrar(
                    tarefa=instance,
                    usuario=usuario,
                    acao=acao,
                    campo=label,
                    anterior=valor_anterior_legivel,
                    novo=valor_novo_legivel
                )



def _get_valor_legivel_from_value(campo, valor):
    """
    Converte um valor capturado para formato legível.
    """
    if valor is None:
        return "(vazio)"
    
    if hasattr(valor, '__str__'):
        if campo in ['categoria', 'nucleo', 'responsavel', 'criado_por']:
            return str(valor)
    
    if campo == 'status':
        from .models import StatusTarefa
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
    
    if campo in ['data_inicio', 'prazo'] and valor:
        return valor.strftime('%d/%m/%Y')
    if campo == 'data_conclusao' and valor:
        return valor.strftime('%d/%m/%Y %H:%M')
    
    texto = str(valor)
    if len(texto) > 100:
        return texto[:100] + "..."
    return texto




@receiver(post_save, sender=ComentarioTarefa)
def registrar_historico_comentario(sender, instance, created, **kwargs):
    """
    Registra adição de comentários no histórico da tarefa.
    
    NOTA: Este signal é APENAS para auditoria/histórico.
    Notificações são tratadas em tarefas/notificacao_signals.py
    """
    if created:
        HistoricoTarefa.registrar(
            tarefa=instance.tarefa,
            usuario=instance.usuario,
            acao=AcaoHistorico.EDICAO,
            campo='Comentário',
            novo=instance.texto[:100] + "..." if len(instance.texto) > 100 else instance.texto,
            descricao=f'Comentário adicionado por {instance.usuario.get_full_name() or instance.usuario.username}'
        )


@receiver(post_delete, sender=ComentarioTarefa)
def registrar_exclusao_comentario(sender, instance, **kwargs):
    """
    Registra exclusão de comentários no histórico.
    """
    # Obter usuário que excluiu (deve ser setado antes de deletar)
    usuario = getattr(instance, '_usuario_exclusao', None)
    
    if usuario:
        HistoricoTarefa.registrar(
            tarefa=instance.tarefa,
            usuario=usuario,
            acao=AcaoHistorico.EDICAO,
            campo='Comentário',
            anterior=instance.texto[:100] + "..." if len(instance.texto) > 100 else instance.texto,
            descricao=f'Comentário excluído'
        )



@receiver(m2m_changed, sender=Tarefa.participantes.through)
def registrar_alteracao_participantes(sender, instance, action, pk_set, **kwargs):
    """
    Registra adição/remoção de participantes no histórico.
    """
    from accounts.models import User
    
    usuario = getattr(instance, '_usuario_alteracao', None)
    if not usuario:
        return
    
    if action == 'post_add' and pk_set:
        participantes = User.objects.filter(pk__in=pk_set)
        nomes = ", ".join([p.get_full_name() or p.username for p in participantes])
        
        HistoricoTarefa.registrar(
            tarefa=instance,
            usuario=usuario,
            acao=AcaoHistorico.ATRIBUICAO,
            campo='Participantes',
            novo=nomes,
            descricao=f'Participante(s) adicionado(s): {nomes}'
        )
    
    elif action == 'post_remove' and pk_set:
        participantes = User.objects.filter(pk__in=pk_set)
        nomes = ", ".join([p.get_full_name() or p.username for p in participantes])
        
        HistoricoTarefa.registrar(
            tarefa=instance,
            usuario=usuario,
            acao=AcaoHistorico.EDICAO,
            campo='Participantes',
            anterior=nomes,
            descricao=f'Participante(s) removido(s): {nomes}'
        )
