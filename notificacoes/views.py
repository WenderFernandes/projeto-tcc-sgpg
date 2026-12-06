import logging

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator
from django.contrib import messages
from django.http import JsonResponse
from .models import Notificacao, PreferenciasNotificacao, CategoriaNotificacao
from .forms import PreferenciasNotificacaoForm

logger = logging.getLogger('notificacoes')

@login_required
def notificacao_list(request):
    """Lista todas as notificações do usuário"""
    filtro = request.GET.get('filtro', 'todas')  # todas, nao_lidas, lidas
    categoria = request.GET.get('categoria', '')
    
    notificacoes = Notificacao.objects.filter(usuario=request.user)
    
    if filtro == 'nao_lidas':
        notificacoes = notificacoes.filter(lida=False)
    elif filtro == 'lidas':
        notificacoes = notificacoes.filter(lida=True)
    
    if categoria:
        notificacoes = notificacoes.filter(categoria=categoria)
    
    # Paginação - usar preferência do usuário
    try:
        preferencias = request.user.preferencias_notificacao
        items_por_pagina = preferencias.notificacoes_por_pagina
    except (AttributeError, PreferenciasNotificacao.DoesNotExist):
        items_por_pagina = 20
    
    paginator = Paginator(notificacoes, items_por_pagina)
    page = request.GET.get('page')
    notificacoes_page = paginator.get_page(page)
    
    context = {
        'notificacoes': notificacoes_page,
        'filtro_atual': filtro,
        'categoria_atual': categoria,
        'categorias': CategoriaNotificacao.choices,
        'total_nao_lidas': Notificacao.objects.nao_lidas(request.user).count(),
    }
    
    return render(request, 'notificacoes/notificacao_list.html', context)


@login_required
def notificacao_count_api(request):
    """Retorna contagem de notificações não lidas. Sempre responde com JSON."""
    try:
        count = Notificacao.objects.nao_lidas(request.user).count()
        return JsonResponse({'success': True, 'unread_count': count})
    except Exception as exc:
        logger.warning(
            "Falha ao consultar notificações (usuário=%s): %s",
            getattr(request.user, 'pk', '?'),
            type(exc).__name__,
        )
        return JsonResponse(
            {'success': False, 'unread_count': 0, 'error': 'database_unavailable'},
            status=200,
        )


@login_required
def marcar_como_lida(request, pk):
    """Marca notificação como lida"""
    notificacao = get_object_or_404(
        Notificacao,
        pk=pk,
        usuario=request.user
    )
    
    notificacao.marcar_como_lida()
    
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'lida': True,
            'total_nao_lidas': Notificacao.objects.nao_lidas(request.user).count()
        })
    
    # Se tem URL, redireciona para ela, senão volta para lista
    if notificacao.link_url:
        return redirect(notificacao.link_url)
    
    # Se não tem URL, tenta voltar para a página anterior ou lista
    return redirect(request.META.get('HTTP_REFERER', 'notificacoes:list'))


@login_required
@require_POST
def acoes_em_massa(request):
    """
    Aplica ação em massa nas notificações selecionadas.

    Ações: 'marcar_lidas' ou 'excluir' (campo 'acao'),
    sobre os IDs enviados no campo 'ids' (checkboxes).
    """
    acao = request.POST.get('acao')
    ids = request.POST.getlist('ids')

    if not ids:
        messages.warning(request, 'Selecione ao menos uma notificação.')
        return redirect('notificacoes:list')

    if acao == 'marcar_lidas':
        total = Notificacao.objects.marcar_como_lidas(request.user, ids)
        if total:
            messages.success(request, f'{total} notificação(ões) marcada(s) como lida(s).')
        else:
            messages.info(request, 'As notificações selecionadas já estavam lidas.')
    elif acao == 'excluir':
        total, _ = Notificacao.objects.excluir_por_ids(request.user, ids)
        messages.success(request, f'{total} notificação(ões) excluída(s).')
    else:
        messages.error(request, 'Ação inválida.')

    return redirect('notificacoes:list')


@login_required
def preferencias(request):
    """Gerencia preferências de notificações"""
    preferencias_obj, created = PreferenciasNotificacao.objects.get_or_create(
        usuario=request.user
    )
    
    if request.method == 'POST':
        form = PreferenciasNotificacaoForm(request.POST, instance=preferencias_obj)
        if form.is_valid():
            form.save()
            messages.success(request, 'Preferências atualizadas com sucesso!')
            return redirect('notificacoes:preferencias')
    else:
        form = PreferenciasNotificacaoForm(instance=preferencias_obj)
    
    return render(request, 'notificacoes/preferencias_form.html', {
        'form': form,
        'preferencias': preferencias_obj
    })

