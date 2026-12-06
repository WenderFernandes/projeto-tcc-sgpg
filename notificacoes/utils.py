from django.urls import reverse
from django.utils import timezone
from .models import Notificacao, PreferenciasNotificacao
from .constants import TipoNotificacao, CategoriaNotificacao

def criar_notificacao(
    usuario,
    tipo,
    categoria,
    titulo,
    mensagem,
    link_url=None,
    objeto_relacionado=None
):
    """
    Helper para criar notificações de forma padronizada.
    
    Verifica preferências do usuário antes de criar.
    """
    try:
        preferencias = usuario.preferencias_notificacao
        if not preferencias.aceita_categoria(categoria):
            return None
    except AttributeError:
        # Cria as preferências padrão se ainda não existirem
        PreferenciasNotificacao.objects.create(usuario=usuario)
    except PreferenciasNotificacao.DoesNotExist:
        PreferenciasNotificacao.objects.create(usuario=usuario)
    
    notificacao = Notificacao.objects.create(
        usuario=usuario,
        tipo=tipo,
        categoria=categoria,
        titulo=titulo,
        mensagem=mensagem,
        link_url=link_url or '',
        content_object=objeto_relacionado
    )
    
    return notificacao


def notificar_atribuicao_tarefa(tarefa, usuario, papel='responsavel'):
    """Notifica usuário sobre atribuição de tarefa"""
    if papel == 'responsavel':
        tipo = TipoNotificacao.TAREFA_ATRIBUIDA_RESPONSAVEL
        titulo = f"Nova tarefa: {tarefa.titulo}"
        mensagem = f"Você foi designado como responsável pela tarefa '{tarefa.titulo}'."
    else:
        tipo = TipoNotificacao.TAREFA_ATRIBUIDA_PARTICIPANTE
        titulo = f"Tarefa compartilhada: {tarefa.titulo}"
        mensagem = f"Você foi adicionado como participante na tarefa '{tarefa.titulo}'."
    
    return criar_notificacao(
        usuario=usuario,
        tipo=tipo,
        categoria=CategoriaNotificacao.TAREFA,
        titulo=titulo,
        mensagem=mensagem,
        link_url=reverse('tarefas:detail', args=[tarefa.pk]),
        objeto_relacionado=tarefa
    )


def notificar_comentario_tarefa(comentario):
    """Notifica participantes sobre novo comentário"""
    tarefa = comentario.tarefa
    autor = comentario.usuario
    
    # Todos os envolvidos, exceto o autor do comentário
    usuarios_notificar = set()
    
    if tarefa.responsavel and tarefa.responsavel != autor:
        usuarios_notificar.add(tarefa.responsavel)
    
    if tarefa.criado_por and tarefa.criado_por != autor:
        usuarios_notificar.add(tarefa.criado_por)
    
    for participante in tarefa.participantes.all():
        if participante != autor:
            usuarios_notificar.add(participante)
    
    notificacoes = []
    for usuario in usuarios_notificar:
        notif = criar_notificacao(
            usuario=usuario,
            tipo=TipoNotificacao.COMENTARIO_ADICIONADO,
            categoria=CategoriaNotificacao.COMENTARIO,
            titulo=f"Comentário em: {tarefa.titulo}",
            mensagem=f"{autor.get_full_name() or autor.username} comentou: {comentario.texto[:100]}...",
            link_url=reverse('tarefas:detail', args=[tarefa.pk]) + '#comentarios',
            objeto_relacionado=comentario
        )
        if notif:
            notificacoes.append(notif)
    
    return notificacoes


def notificar_prazo_proximo(tarefa, dias_restantes):
    """Notifica sobre prazo próximo"""
    if dias_restantes == 0:
        tipo = TipoNotificacao.TAREFA_VENCE_HOJE
        titulo = f"⚠️ Tarefa vence HOJE: {tarefa.titulo}"
    elif dias_restantes == 1:
        tipo = TipoNotificacao.TAREFA_VENCE_AMANHA
        titulo = f"⏰ Tarefa vence amanhã: {tarefa.titulo}"
    else:
        tipo = TipoNotificacao.TAREFA_VENCE_EM_3_DIAS
        titulo = f"📅 Tarefa vence em {dias_restantes} dias: {tarefa.titulo}"
    
    mensagem = f"A tarefa '{tarefa.titulo}' está próxima do prazo ({tarefa.prazo.strftime('%d/%m/%Y')})."
    
    if tarefa.responsavel:
        return criar_notificacao(
            usuario=tarefa.responsavel,
            tipo=tipo,
            categoria=CategoriaNotificacao.TAREFA,
            titulo=titulo,
            mensagem=mensagem,
            link_url=reverse('tarefas:detail', args=[tarefa.pk]),
            objeto_relacionado=tarefa
        )
    return None


def notificar_tarefa_atrasada(tarefa):
    """Notifica sobre tarefa atrasada"""
    dias_atraso = (timezone.now().date() - tarefa.prazo).days
    
    if tarefa.responsavel:
        return criar_notificacao(
            usuario=tarefa.responsavel,
            tipo=TipoNotificacao.TAREFA_ATRASADA,
            categoria=CategoriaNotificacao.TAREFA,
            titulo=f"🚨 Tarefa ATRASADA: {tarefa.titulo}",
            mensagem=f"A tarefa está atrasada há {dias_atraso} dia(s). Prazo era {tarefa.prazo.strftime('%d/%m/%Y')}.",
            link_url=reverse('tarefas:detail', args=[tarefa.pk]),
            objeto_relacionado=tarefa
        )
    return None
