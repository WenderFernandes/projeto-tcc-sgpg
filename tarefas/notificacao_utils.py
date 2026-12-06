"""
Funções utilitárias para criação de notificações de tarefas.

Este módulo fornece funções especializadas para notificar usuários sobre
eventos relacionados a tarefas, integrando-se com o sistema de notificações.
"""

import logging
from django.db import models
from django.urls import reverse
from notificacoes.utils import criar_notificacao
from notificacoes.constants import TipoNotificacao, CategoriaNotificacao

logger = logging.getLogger(__name__)


def obter_destinatarios_tarefa(
    tarefa, 
    incluir_criador=True, 
    incluir_responsavel=True, 
    incluir_participantes=True, 
    incluir_chefes=True,
    excluir_usuario=None
):
    """
    Obtém lista de usuários que devem ser notificados sobre uma tarefa.
    
    REGRA ESPECIAL: Administradores e Gerentes/Adjuntos sempre recebem 
    notificações de TODAS as tarefas, independentemente de participação.
    
    Args:
        tarefa: Instância da Tarefa
        incluir_criador: Se deve incluir o criador da tarefa
        incluir_responsavel: Se deve incluir o responsável
        incluir_participantes: Se deve incluir os participantes
        incluir_chefes: Se deve incluir os chefes do núcleo
        excluir_usuario: Usuário a ser excluído (geralmente quem fez a ação)
    
    Returns:
        Set de usuários únicos
    """
    from accounts.models import User, UserRole
    
    destinatarios = set()
    
    if incluir_responsavel and tarefa.responsavel:
        destinatarios.add(tarefa.responsavel)
    
    if incluir_criador and tarefa.criado_por:
        destinatarios.add(tarefa.criado_por)
    
    if incluir_participantes:
        for participante in tarefa.participantes.all():
            destinatarios.add(participante)
    
    if incluir_chefes and tarefa.nucleo:
        if hasattr(tarefa.nucleo, 'chefe') and tarefa.nucleo.chefe:
            destinatarios.add(tarefa.nucleo.chefe)
    
    # Administradores e Gerentes recebem notificações de todas as tarefas
    admins = User.objects.filter(
        models.Q(is_superuser=True) | models.Q(is_system_admin=True),
        is_active=True
    )
    for admin in admins:
        destinatarios.add(admin)
    
    gerentes = User.objects.filter(
        papel__in=[UserRole.GERENTE, UserRole.GERENTE_ADJUNTO],
        is_active=True
    )
    for gerente in gerentes:
        destinatarios.add(gerente)
    
    if excluir_usuario and excluir_usuario in destinatarios:
        destinatarios.remove(excluir_usuario)
    
    return destinatarios


def notificar_tarefa_criada(tarefa, usuario_autor):
    """
    Notifica sobre criação de nova tarefa.
    
    Destinatários:
    - Responsável designado
    - Participantes adicionados
    - Chefes do núcleo
    """
    try:
        destinatarios = obter_destinatarios_tarefa(
            tarefa,
            incluir_criador=False,  # Criador é quem criou, não notificar
            incluir_responsavel=True,
            incluir_participantes=True,
            incluir_chefes=True,
            excluir_usuario=usuario_autor
        )
        
        prazo_str = tarefa.prazo.strftime('%d/%m/%Y') if tarefa.prazo else 'Sem prazo'
        responsavel_str = tarefa.responsavel.get_full_name() or tarefa.responsavel.username if tarefa.responsavel else 'Não atribuído'
        
        titulo = f"Nova tarefa: {tarefa.titulo}"
        mensagem = (
            f"A tarefa \"{tarefa.titulo}\" foi criada por {usuario_autor.get_full_name() or usuario_autor.username}\n"
            f"Responsável: {responsavel_str}\n"
            f"Prazo: {prazo_str}"
        )
        
        link_url = reverse('tarefas:detail', args=[tarefa.pk])
        
        notificacoes_criadas = []
        for destinatario in destinatarios:
            notif = criar_notificacao(
                usuario=destinatario,
                tipo=TipoNotificacao.TAREFA_CRIADA,
                categoria=CategoriaNotificacao.TAREFA,
                titulo=titulo,
                mensagem=mensagem,
                link_url=link_url,
                objeto_relacionado=tarefa
            )
            if notif:
                notificacoes_criadas.append(notif)
        
        logger.info(f"Notificações de criação enviadas para tarefa {tarefa.id}: {len(notificacoes_criadas)} usuários")
        return notificacoes_criadas
        
    except Exception as e:
        logger.error(f"Erro ao notificar criação de tarefa {tarefa.id}: {e}")
        return []


def notificar_tarefa_editada(tarefa, usuario_autor, campo, anterior, novo):
    """
    Notifica sobre edição de campo da tarefa.
    
    Destinatários:
    - Responsável
    - Participantes
    - Criador
    - Chefes do núcleo
    """
    try:
        destinatarios = obter_destinatarios_tarefa(
            tarefa,
            incluir_criador=True,
            incluir_responsavel=True,
            incluir_participantes=True,
            incluir_chefes=True,
            excluir_usuario=usuario_autor
        )
        
        # Determinar tipo de notificação baseado no campo
        if campo == 'Prazo':
            tipo = TipoNotificacao.TAREFA_PRAZO_ALTERADO
            titulo = f"Prazo alterado: {tarefa.titulo}"
        elif campo == 'Prioridade':
            tipo = TipoNotificacao.TAREFA_PRIORIDADE_ALTERADA
            titulo = f"Prioridade alterada: {tarefa.titulo}"
        else:
            tipo = TipoNotificacao.TAREFA_EDITADA
            titulo = f"Tarefa editada: {tarefa.titulo}"
        
        mensagem = (
            f"A tarefa \"{tarefa.titulo}\" foi editada por {usuario_autor.get_full_name() or usuario_autor.username}\n"
            f"{campo}: {anterior} → {novo}"
        )
        
        link_url = reverse('tarefas:detail', args=[tarefa.pk])
        
        notificacoes_criadas = []
        for destinatario in destinatarios:
            notif = criar_notificacao(
                usuario=destinatario,
                tipo=tipo,
                categoria=CategoriaNotificacao.TAREFA,
                titulo=titulo,
                mensagem=mensagem,
                link_url=link_url,
                objeto_relacionado=tarefa
            )
            if notif:
                notificacoes_criadas.append(notif)
        
        logger.info(f"Notificações de edição enviadas para tarefa {tarefa.id}: {len(notificacoes_criadas)} usuários")
        return notificacoes_criadas
        
    except Exception as e:
        logger.error(f"Erro ao notificar edição de tarefa {tarefa.id}: {e}")
        return []


def notificar_tarefa_concluida(tarefa, usuario_autor):
    """
    Notifica sobre conclusão da tarefa.
    
    Destinatários:
    - Criador
    - Participantes
    - Chefes do núcleo
    """
    try:
        destinatarios = obter_destinatarios_tarefa(
            tarefa,
            incluir_criador=True,
            incluir_responsavel=True,
            incluir_participantes=True,
            incluir_chefes=True,
            excluir_usuario=usuario_autor
        )
        
        from django.utils import timezone
        data_conclusao = tarefa.data_conclusao or timezone.now()
        data_str = data_conclusao.strftime('%d/%m/%Y às %H:%M')
        
        titulo = f"✅ Tarefa concluída: {tarefa.titulo}"
        mensagem = (
            f"A tarefa \"{tarefa.titulo}\" foi concluída por {usuario_autor.get_full_name() or usuario_autor.username}\n"
            f"Data de conclusão: {data_str}"
        )
        
        link_url = reverse('tarefas:detail', args=[tarefa.pk])
        
        notificacoes_criadas = []
        for destinatario in destinatarios:
            notif = criar_notificacao(
                usuario=destinatario,
                tipo=TipoNotificacao.TAREFA_CONCLUIDA,
                categoria=CategoriaNotificacao.TAREFA,
                titulo=titulo,
                mensagem=mensagem,
                link_url=link_url,
                objeto_relacionado=tarefa
            )
            if notif:
                notificacoes_criadas.append(notif)
        
        logger.info(f"Notificações de conclusão enviadas para tarefa {tarefa.id}: {len(notificacoes_criadas)} usuários")
        return notificacoes_criadas
        
    except Exception as e:
        logger.error(f"Erro ao notificar conclusão de tarefa {tarefa.id}: {e}")
        return []


def notificar_tarefa_cancelada(tarefa, usuario_autor):
    """
    Notifica sobre cancelamento da tarefa.
    
    Destinatários:
    - Responsável
    - Participantes
    - Criador
    - Chefes do núcleo
    """
    try:
        destinatarios = obter_destinatarios_tarefa(
            tarefa,
            incluir_criador=True,
            incluir_responsavel=True,
            incluir_participantes=True,
            incluir_chefes=True,
            excluir_usuario=usuario_autor
        )
        
        titulo = f"❌ Tarefa cancelada: {tarefa.titulo}"
        mensagem = f"A tarefa \"{tarefa.titulo}\" foi cancelada por {usuario_autor.get_full_name() or usuario_autor.username}"
        
        link_url = reverse('tarefas:detail', args=[tarefa.pk])
        
        notificacoes_criadas = []
        for destinatario in destinatarios:
            notif = criar_notificacao(
                usuario=destinatario,
                tipo=TipoNotificacao.TAREFA_CANCELADA,
                categoria=CategoriaNotificacao.TAREFA,
                titulo=titulo,
                mensagem=mensagem,
                link_url=link_url,
                objeto_relacionado=tarefa
            )
            if notif:
                notificacoes_criadas.append(notif)
        
        logger.info(f"Notificações de cancelamento enviadas para tarefa {tarefa.id}: {len(notificacoes_criadas)} usuários")
        return notificacoes_criadas
        
    except Exception as e:
        logger.error(f"Erro ao notificar cancelamento de tarefa {tarefa.id}: {e}")
        return []


def notificar_tarefa_reaberta(tarefa, usuario_autor):
    """
    Notifica sobre reabertura da tarefa.
    
    Destinatários:
    - Responsável
    - Participantes
    - Chefes do núcleo
    """
    try:
        destinatarios = obter_destinatarios_tarefa(
            tarefa,
            incluir_criador=True,
            incluir_responsavel=True,
            incluir_participantes=True,
            incluir_chefes=True,
            excluir_usuario=usuario_autor
        )
        
        titulo = f"🔄 Tarefa reaberta: {tarefa.titulo}"
        mensagem = f"A tarefa \"{tarefa.titulo}\" foi reaberta por {usuario_autor.get_full_name() or usuario_autor.username}"
        
        link_url = reverse('tarefas:detail', args=[tarefa.pk])
        
        notificacoes_criadas = []
        for destinatario in destinatarios:
            notif = criar_notificacao(
                usuario=destinatario,
                tipo=TipoNotificacao.TAREFA_REABERTA,
                categoria=CategoriaNotificacao.TAREFA,
                titulo=titulo,
                mensagem=mensagem,
                link_url=link_url,
                objeto_relacionado=tarefa
            )
            if notif:
                notificacoes_criadas.append(notif)
        
        logger.info(f"Notificações de reabertura enviadas para tarefa {tarefa.id}: {len(notificacoes_criadas)} usuários")
        return notificacoes_criadas
        
    except Exception as e:
        logger.error(f"Erro ao notificar reabertura de tarefa {tarefa.id}: {e}")
        return []


def notificar_tarefa_iniciada(tarefa, usuario_autor):
    """
    Notifica sobre início da tarefa.
    
    Destinatários:
    - Criador da tarefa
    - Participantes
    - Chefes do núcleo
    - Gerentes e Adjuntos
    """
    try:
        destinatarios = obter_destinatarios_tarefa(
            tarefa,
            incluir_criador=True,
            incluir_responsavel=True,
            incluir_participantes=True,
            incluir_chefes=True,
            excluir_usuario=usuario_autor
        )
        
        # Inclui Gerentes e Adjuntos
        from accounts.models import User, UserRole
        gerentes_adjuntos = User.objects.filter(
            ativo=True,
            papel__in=[UserRole.GERENTE, UserRole.GERENTE_ADJUNTO]
        )
        for gerente in gerentes_adjuntos:
            if gerente != usuario_autor:
                destinatarios.add(gerente)
        
        from django.utils import timezone
        data_inicio = tarefa.data_inicio_real or timezone.now()
        data_str = data_inicio.strftime('%d/%m/%Y às %H:%M')
        
        titulo = f"▶️ Tarefa iniciada: {tarefa.titulo}"
        mensagem = (
            f"A tarefa \"{tarefa.titulo}\" foi iniciada por {usuario_autor.get_full_name() or usuario_autor.username}\n"
            f"Data de início: {data_str}"
        )
        
        link_url = reverse('tarefas:detail', args=[tarefa.pk])
        
        notificacoes_criadas = []
        for destinatario in destinatarios:
            notif = criar_notificacao(
                usuario=destinatario,
                tipo=TipoNotificacao.TAREFA_EDITADA,  # não há tipo específico; usa o de edição
                categoria=CategoriaNotificacao.TAREFA,
                titulo=titulo,
                mensagem=mensagem,
                link_url=link_url,
                objeto_relacionado=tarefa
            )
            if notif:
                notificacoes_criadas.append(notif)
        
        logger.info(f"Notificações de início enviadas para tarefa {tarefa.id}: {len(notificacoes_criadas)} usuários")
        return notificacoes_criadas
        
    except Exception as e:
        logger.error(f"Erro ao notificar início de tarefa {tarefa.id}: {e}")
        return []


def notificar_tarefa_aceita(tarefa, usuario_que_aceitou):
    """
    Notifica sobre aceite da tarefa.
    
    Destinatários:
    - Criador da tarefa
    """
    try:
        criador = tarefa.criado_por
        
        if not criador or criador == usuario_que_aceitou:
            return []
        
        titulo = f"✅ Tarefa aceita: {tarefa.titulo}"
        mensagem = f"{usuario_que_aceitou.get_full_name() or usuario_que_aceitou.username} aceitou a tarefa \"{tarefa.titulo}\""
        
        link_url = reverse('tarefas:detail', args=[tarefa.pk])
        
        notif = criar_notificacao(
            usuario=criador,
            tipo=TipoNotificacao.TAREFA_EDITADA,
            categoria=CategoriaNotificacao.TAREFA,
            titulo=titulo,
            mensagem=mensagem,
            link_url=link_url,
            objeto_relacionado=tarefa
        )
        
        logger.info(f"Notificação de aceite enviada para criador da tarefa {tarefa.id}")
        return [notif] if notif else []
        
    except Exception as e:
        logger.error(f"Erro ao notificar aceite de tarefa {tarefa.id}: {e}")
        return []


def notificar_tarefa_recusada(tarefa, usuario_que_recusou, motivo=None):
    """
    Notifica sobre recusa da tarefa.
    
    Destinatários:
    - Criador da tarefa
    """
    try:
        criador = tarefa.criado_por
        
        if not criador or criador == usuario_que_recusou:
            return []
        
        titulo = f"❌ Tarefa recusada: {tarefa.titulo}"
        mensagem = f"{usuario_que_recusou.get_full_name() or usuario_que_recusou.username} recusou a tarefa \"{tarefa.titulo}\""
        
        if motivo:
            mensagem += f"\n\nMotivo: {motivo}"
        
        link_url = reverse('tarefas:detail', args=[tarefa.pk])
        
        notif = criar_notificacao(
            usuario=criador,
            tipo=TipoNotificacao.TAREFA_EDITADA,
            categoria=CategoriaNotificacao.TAREFA,
            titulo=titulo,
            mensagem=mensagem,
            link_url=link_url,
            objeto_relacionado=tarefa
        )
        
        logger.info(f"Notificação de recusa enviada para criador da tarefa {tarefa.id}")
        return [notif] if notif else []
        
    except Exception as e:
        logger.error(f"Erro ao notificar recusa de tarefa {tarefa.id}: {e}")
        return []


def notificar_decisao_pendente(tarefa):
    """
    Notifica criador que precisa tomar decisão sobre recusa.
    """
    try:
        criador = tarefa.criado_por
        if not criador:
            return []
        
        if tarefa.tipo_decisao_pendente == 'TODOS_RECUSARAM':
            titulo = "❌ URGENTE: Todos recusaram sua tarefa!"
            mensagem = f'Todos recusaram "{tarefa.titulo}". Clique para decidir: reativar, editar ou cancelar.'
        else:
            titulo = "⚠️ Decisão necessária sobre tarefa"
            mensagem = f'Um usuário recusou "{tarefa.titulo}". Clique para reatribuir.'
        
        link_url = reverse('tarefas:detail', args=[tarefa.pk])
        
        notif = criar_notificacao(
            usuario=criador,
            tipo=TipoNotificacao.TAREFA_EDITADA,
            categoria=CategoriaNotificacao.TAREFA,
            titulo=titulo,
            mensagem=mensagem,
            link_url=link_url,
            objeto_relacionado=tarefa
        )
        
        logger.info(f"Notificação de decisão pendente enviada para criador da tarefa {tarefa.id}")
        return [notif] if notif else []
    except Exception as e:
        logger.error(f"Erro ao notificar decisão pendente: {e}")
        return []


def notificar_tarefa_reativada(tarefa):
    """
    Notifica usuários quando tarefa é reativada.
    """
    try:
        destinatarios = set()
        if tarefa.responsavel:
            destinatarios.add(tarefa.responsavel)
        for participante in tarefa.participantes.all():
            destinatarios.add(participante)
        
        if not destinatarios:
            return []
        
        titulo = f"🔄 Tarefa reativada: {tarefa.titulo}"
        mensagem = f'A tarefa "{tarefa.titulo}" foi reativada. Por favor, aceite ou recuse novamente.'
        link_url = reverse('tarefas:detail', args=[tarefa.pk])
        
        notificacoes_criadas = []
        for destinatario in destinatarios:
            notif = criar_notificacao(
                usuario=destinatario,
                tipo=TipoNotificacao.TAREFA_CRIADA,
                categoria=CategoriaNotificacao.TAREFA,
                titulo=titulo,
                mensagem=mensagem,
                link_url=link_url,
                objeto_relacionado=tarefa
            )
            if notif:
                notificacoes_criadas.append(notif)
        
        logger.info(f"Notificações de reativação enviadas para tarefa {tarefa.id}")
        return notificacoes_criadas
    except Exception as e:
        logger.error(f"Erro ao notificar reativação: {e}")
        return []


def notificar_tarefa_excluida(tarefa, usuario_autor):
    """
    Notifica sobre exclusão da tarefa.
    
    Destinatários:
    - Responsável
    - Participantes
    - Criador
    - Chefes do núcleo
    """
    try:
        destinatarios = obter_destinatarios_tarefa(
            tarefa,
            incluir_criador=True,
            incluir_responsavel=True,
            incluir_participantes=True,
            incluir_chefes=True,
            excluir_usuario=usuario_autor
        )
        
        titulo = f"🗑️ Tarefa excluída: {tarefa.titulo}"
        mensagem = f"A tarefa \"{tarefa.titulo}\" foi excluída por {usuario_autor.get_full_name() or usuario_autor.username}"
        
        # Não há link pois a tarefa foi excluída
        link_url = reverse('tarefas:list')
        
        notificacoes_criadas = []
        for destinatario in destinatarios:
            notif = criar_notificacao(
                usuario=destinatario,
                tipo=TipoNotificacao.TAREFA_EXCLUIDA,
                categoria=CategoriaNotificacao.TAREFA,
                titulo=titulo,
                mensagem=mensagem,
                link_url=link_url,
                objeto_relacionado=None
            )
            if notif:
                notificacoes_criadas.append(notif)
        
        logger.info(f"Notificações de exclusão enviadas para tarefa {tarefa.id}: {len(notificacoes_criadas)} usuários")
        return notificacoes_criadas
        
    except Exception as e:
        logger.error(f"Erro ao notificar exclusão de tarefa {tarefa.id}: {e}")
        return []


def notificar_comentario_adicionado(comentario):
    """
    Notifica sobre adição de comentário na tarefa.
    
    Destinatários:
    - Responsável
    - Participantes
    - Criador da tarefa
    - Chefes do núcleo
    (exceto autor do comentário)
    """
    try:
        tarefa = comentario.tarefa
        autor = comentario.usuario
        
        destinatarios = obter_destinatarios_tarefa(
            tarefa,
            incluir_criador=True,
            incluir_responsavel=True,
            incluir_participantes=True,
            incluir_chefes=True,
            excluir_usuario=autor
        )
        
        texto_preview = comentario.texto[:100] + "..." if len(comentario.texto) > 100 else comentario.texto
        
        titulo = f"💬 Novo comentário em: {tarefa.titulo}"
        mensagem = f"{autor.get_full_name() or autor.username} comentou:\n\n{texto_preview}"
        
        link_url = reverse('tarefas:detail', args=[tarefa.pk]) + '#comentarios'
        
        notificacoes_criadas = []
        for destinatario in destinatarios:
            notif = criar_notificacao(
                usuario=destinatario,
                tipo=TipoNotificacao.COMENTARIO_ADICIONADO,
                categoria=CategoriaNotificacao.COMENTARIO,
                titulo=titulo,
                mensagem=mensagem,
                link_url=link_url,
                objeto_relacionado=comentario
            )
            if notif:
                notificacoes_criadas.append(notif)
        
        logger.info(f"Notificações de comentário enviadas para tarefa {tarefa.id}: {len(notificacoes_criadas)} usuários")
        return notificacoes_criadas
        
    except Exception as e:
        logger.error(f"Erro ao notificar adição de comentário: {e}")
        return []


def notificar_comentario_editado(comentario, usuario_autor):
    """
    Notifica sobre edição de comentário.
    
    Destinatários:
    - Responsável da tarefa
    - Participantes
    - Criador da tarefa
    """
    try:
        tarefa = comentario.tarefa
        
        destinatarios = obter_destinatarios_tarefa(
            tarefa,
            incluir_criador=True,
            incluir_responsavel=True,
            incluir_participantes=True,
            incluir_chefes=False,  # Não notificar chefes para edição de comentário
            excluir_usuario=usuario_autor
        )
        
        titulo = f"Comentário editado em: {tarefa.titulo}"
        mensagem = f"{usuario_autor.get_full_name() or usuario_autor.username} editou um comentário"
        
        link_url = reverse('tarefas:detail', args=[tarefa.pk]) + '#comentarios'
        
        notificacoes_criadas = []
        for destinatario in destinatarios:
            notif = criar_notificacao(
                usuario=destinatario,
                tipo=TipoNotificacao.COMENTARIO_ADICIONADO,  # Usando mesmo tipo
                categoria=CategoriaNotificacao.COMENTARIO,
                titulo=titulo,
                mensagem=mensagem,
                link_url=link_url,
                objeto_relacionado=comentario
            )
            if notif:
                notificacoes_criadas.append(notif)
        
        logger.info(f"Notificações de edição de comentário enviadas: {len(notificacoes_criadas)} usuários")
        return notificacoes_criadas
        
    except Exception as e:
        logger.error(f"Erro ao notificar edição de comentário: {e}")
        return []


def notificar_comentario_excluido(tarefa, usuario_autor, texto_preview):
    """
    Notifica sobre exclusão de comentário.
    
    Destinatários:
    - Responsável da tarefa
    - Participantes
    - Criador da tarefa
    """
    try:
        destinatarios = obter_destinatarios_tarefa(
            tarefa,
            incluir_criador=True,
            incluir_responsavel=True,
            incluir_participantes=True,
            incluir_chefes=False,
            excluir_usuario=usuario_autor
        )
        
        titulo = f"Comentário removido de: {tarefa.titulo}"
        mensagem = f"{usuario_autor.get_full_name() or usuario_autor.username} removeu um comentário"
        
        link_url = reverse('tarefas:detail', args=[tarefa.pk]) + '#comentarios'
        
        notificacoes_criadas = []
        for destinatario in destinatarios:
            notif = criar_notificacao(
                usuario=destinatario,
                tipo=TipoNotificacao.COMENTARIO_ADICIONADO,  # Usando mesmo tipo
                categoria=CategoriaNotificacao.COMENTARIO,
                titulo=titulo,
                mensagem=mensagem,
                link_url=link_url,
                objeto_relacionado=None
            )
            if notif:
                notificacoes_criadas.append(notif)
        
        logger.info(f"Notificações de exclusão de comentário enviadas: {len(notificacoes_criadas)} usuários")
        return notificacoes_criadas
        
    except Exception as e:
        logger.error(f"Erro ao notificar exclusão de comentário: {e}")
        return []


def notificar_participante_adicionado(tarefa, participante, usuario_autor):
    """
    Notifica sobre adição de participante na tarefa.
    
    Destinatários:
    - Novo participante (notificação especial)
    - Responsável
    - Outros participantes
    - Chefes do núcleo
    """
    try:
        link_url = reverse('tarefas:detail', args=[tarefa.pk])
        
        # Notificação para o novo participante (APENAS se não for o autor da ação)
        if participante != usuario_autor:
            titulo_novo = f"Você foi adicionado como participante"
            mensagem_novo = f"Você foi adicionado como participante na tarefa \"{tarefa.titulo}\""
            
            criar_notificacao(
                usuario=participante,
                tipo=TipoNotificacao.TAREFA_PARTICIPANTE_ADICIONADO,
                categoria=CategoriaNotificacao.TAREFA,
                titulo=titulo_novo,
                mensagem=mensagem_novo,
                link_url=link_url,
                objeto_relacionado=tarefa
            )
        
        # Notificação para outros usuários
        destinatarios = obter_destinatarios_tarefa(
            tarefa,
            incluir_criador=True,
            incluir_responsavel=True,
            incluir_participantes=True,
            incluir_chefes=True,
            excluir_usuario=usuario_autor
        )
        
        # Remover o próprio participante adicionado (já foi notificado acima)
        if participante in destinatarios:
            destinatarios.remove(participante)
        
        titulo_outros = f"Participante adicionado: {tarefa.titulo}"
        mensagem_outros = f"{participante.get_full_name() or participante.username} foi adicionado como participante"
        
        notificacoes_criadas = []
        for destinatario in destinatarios:
            notif = criar_notificacao(
                usuario=destinatario,
                tipo=TipoNotificacao.TAREFA_PARTICIPANTE_ADICIONADO,
                categoria=CategoriaNotificacao.TAREFA,
                titulo=titulo_outros,
                mensagem=mensagem_outros,
                link_url=link_url,
                objeto_relacionado=tarefa
            )
            if notif:
                notificacoes_criadas.append(notif)
        
        logger.info(f"Notificações de adição de participante enviadas para tarefa {tarefa.id}: {len(notificacoes_criadas) + 1} usuários")
        return notificacoes_criadas
        
    except Exception as e:
        logger.error(f"Erro ao notificar adição de participante: {e}")
        return []


def notificar_participante_removido(tarefa, participante, usuario_autor):
    """
    Notifica sobre remoção de participante da tarefa.
    
    Destinatários:
    - Participante removido
    - Responsável
    - Outros participantes
    - Chefes do núcleo
    """
    try:
        if participante != usuario_autor:
            titulo_removido = f"Você foi removido como participante"
            mensagem_removido = f"Você foi removido como participante da tarefa \"{tarefa.titulo}\""
            
            link_url = reverse('tarefas:list')
            
            criar_notificacao(
                usuario=participante,
                tipo=TipoNotificacao.TAREFA_PARTICIPANTE_REMOVIDO,
                categoria=CategoriaNotificacao.TAREFA,
                titulo=titulo_removido,
                mensagem=mensagem_removido,
                link_url=link_url,
                objeto_relacionado=None
            )
        
        destinatarios = obter_destinatarios_tarefa(
            tarefa,
            incluir_criador=True,
            incluir_responsavel=True,
            incluir_participantes=True,
            incluir_chefes=True,
            excluir_usuario=usuario_autor
        )
        
        titulo_outros = f"Participante removido: {tarefa.titulo}"
        mensagem_outros = f"{participante.get_full_name() or participante.username} foi removido como participante"
        
        link_url = reverse('tarefas:detail', args=[tarefa.pk])
        
        notificacoes_criadas = []
        for destinatario in destinatarios:
            if destinatario != participante:  # Já foi notificado acima
                notif = criar_notificacao(
                    usuario=destinatario,
                    tipo=TipoNotificacao.TAREFA_PARTICIPANTE_REMOVIDO,
                    categoria=CategoriaNotificacao.TAREFA,
                    titulo=titulo_outros,
                    mensagem=mensagem_outros,
                    link_url=link_url,
                    objeto_relacionado=tarefa
                )
                if notif:
                    notificacoes_criadas.append(notif)
        
        logger.info(f"Notificações de remoção de participante enviadas para tarefa {tarefa.id}: {len(notificacoes_criadas) + 1} usuários")
        return notificacoes_criadas
        
    except Exception as e:
        logger.error(f"Erro ao notificar remoção de participante: {e}")
        return []


def notificar_responsavel_alterado(tarefa, responsavel_anterior, responsavel_novo, usuario_autor):
    """
    Notifica sobre alteração de responsável pela tarefa.
    
    Destinatários:
    - Novo responsável (notificação especial)
    - Responsável anterior (notificação especial)
    - Participantes
    - Chefes do núcleo
    """
    try:
        link_url = reverse('tarefas:detail', args=[tarefa.pk])
        notificacoes_criadas = []
        
        if responsavel_novo and responsavel_novo != usuario_autor:
            titulo_novo = f"Você foi designado responsável"
            mensagem_novo = (
                f"Você agora é responsável pela tarefa \"{tarefa.titulo}\"\n"
                f"Transferida por: {usuario_autor.get_full_name() or usuario_autor.username}"
            )
            
            notif = criar_notificacao(
                usuario=responsavel_novo,
                tipo=TipoNotificacao.TAREFA_RESPONSAVEL_ALTERADO,
                categoria=CategoriaNotificacao.TAREFA,
                titulo=titulo_novo,
                mensagem=mensagem_novo,
                link_url=link_url,
                objeto_relacionado=tarefa
            )
            if notif:
                notificacoes_criadas.append(notif)
        
        if responsavel_anterior and responsavel_anterior != usuario_autor:
            responsavel_novo_nome = responsavel_novo.get_full_name() or responsavel_novo.username if responsavel_novo else "Não atribuído"
            
            titulo_anterior = f"Responsável alterado: {tarefa.titulo}"
            mensagem_anterior = (
                f"Você não é mais responsável pela tarefa \"{tarefa.titulo}\"\n"
                f"Novo responsável: {responsavel_novo_nome}"
            )
            
            notif = criar_notificacao(
                usuario=responsavel_anterior,
                tipo=TipoNotificacao.TAREFA_RESPONSAVEL_ALTERADO,
                categoria=CategoriaNotificacao.TAREFA,
                titulo=titulo_anterior,
                mensagem=mensagem_anterior,
                link_url=link_url,
                objeto_relacionado=tarefa
            )
            if notif:
                notificacoes_criadas.append(notif)
        
        destinatarios = obter_destinatarios_tarefa(
            tarefa,
            incluir_criador=True,
            incluir_responsavel=False,  # Já notificamos acima
            incluir_participantes=True,
            incluir_chefes=True,
            excluir_usuario=usuario_autor
        )
        
        destinatarios.discard(responsavel_novo)
        destinatarios.discard(responsavel_anterior)
        
        anterior_nome = responsavel_anterior.get_full_name() or responsavel_anterior.username if responsavel_anterior else "Não atribuído"
        novo_nome = responsavel_novo.get_full_name() or responsavel_novo.username if responsavel_novo else "Não atribuído"
        
        titulo_outros = f"Responsável alterado: {tarefa.titulo}"
        mensagem_outros = f"Responsável da tarefa alterado: {anterior_nome} → {novo_nome}"
        
        for destinatario in destinatarios:
            notif = criar_notificacao(
                usuario=destinatario,
                tipo=TipoNotificacao.TAREFA_RESPONSAVEL_ALTERADO,
                categoria=CategoriaNotificacao.TAREFA,
                titulo=titulo_outros,
                mensagem=mensagem_outros,
                link_url=link_url,
                objeto_relacionado=tarefa
            )
            if notif:
                notificacoes_criadas.append(notif)
        
        logger.info(f"Notificações de alteração de responsável enviadas para tarefa {tarefa.id}: {len(notificacoes_criadas)} usuários")
        return notificacoes_criadas
        
    except Exception as e:
        logger.error(f"Erro ao notificar alteração de responsável: {e}")
        return []


def notificar_aceite_pendente(aceite):
    """
    Notifica um usuário que precisa aceitar/recusar uma tarefa.
    
    Args:
        aceite: Objeto TarefaAceite com status PENDENTE
    """
    try:
        tarefa = aceite.tarefa
        usuario = aceite.usuario
        criador = tarefa.criado_por
        
        cargo = "responsável" if aceite.is_responsavel else "participante"
        
        titulo = f"📋 Tarefa atribuída: {tarefa.titulo}"
        mensagem = f'{criador.get_full_name() or criador.username} atribuiu você como {cargo} da tarefa "{tarefa.titulo}". Por favor, aceite ou recuse.'
        link_url = reverse('tarefas:detail', args=[tarefa.pk])
        
        notif = criar_notificacao(
            usuario=usuario,
            tipo=TipoNotificacao.TAREFA_CRIADA,
            categoria=CategoriaNotificacao.TAREFA,
            titulo=titulo,
            mensagem=mensagem,
            link_url=link_url,
            objeto_relacionado=tarefa
        )
        
        if notif:
            logger.info(f"Notificação de aceite pendente enviada para {usuario.username}")
            return notif
        return None
        
    except Exception as e:
        logger.error(f"Erro ao notificar aceite pendente: {e}")
        return None
