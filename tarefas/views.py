import unicodedata
from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.core.exceptions import PermissionDenied
from django.db.models import Q, Count
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from accounts.models import UserRole
from .models import Tarefa, StatusTarefa, PrioridadeTarefa, ComentarioTarefa
from .forms import TarefaCreateForm, TarefaUpdateForm, ComentarioTarefaForm
from analytics.constants import PeriodoAnalise
from analytics.forms import FiltroRelatorioForm
from analytics.services import AnalyticsService
from auditoria.models import AcaoAuditoria
from auditoria.utils import registrar_acao, registrar_mudancas


def _tarefa_info(tarefa):
    """Retorna dict rico com identificação completa de uma tarefa para auditoria."""
    try:
        criador = tarefa.criado_por
        responsavel = tarefa.responsavel
        nucleo = tarefa.nucleo
        categoria = tarefa.categoria
        return {
            "tarefa_id":   tarefa.pk,
            "titulo":      tarefa.titulo,
            "status":      getattr(tarefa, 'status', ''),
            "criado_por":  f"{criador.get_full_name() or criador.matricula} ({criador.matricula})" if criador else None,
            "responsavel": f"{responsavel.get_full_name() or responsavel.matricula} ({responsavel.matricula})" if responsavel else None,
            "nucleo":      str(nucleo) if nucleo else None,
            "categoria":   str(categoria) if categoria else None,
        }
    except Exception:
        return {"tarefa_id": tarefa.pk}


def usuario_pode_gerenciar_tarefas(user):
    """
    Verifica se o usuário pode criar tarefas.
    
    Hierarquia:
    - Superuser/Admin: SEMPRE
    - Gerente/Adjunto/Chefe/Agente: SIM (todos podem criar tarefas)
    """
    if user.is_superuser or user.is_system_admin:
        return True
    
    # Usuário sem papel definido não cria tarefas
    if not hasattr(user, 'papel') or not user.papel:
        return False
    
    if user.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO, UserRole.CHEFE_NUCLEO, UserRole.AGENTE]:
        return True
    
    return False



def get_tarefas_permitidas(user):
    """
    Retorna QuerySet de tarefas que o usuário pode visualizar.
    
    REGRAS:
    - Superuser/Admin: todas
    - Gerente/Adjunto: todas
    - Chefe: tarefas do seu núcleo
    - Agente: tarefas onde é responsável, participante ou criador
    """
    if user.is_superuser or user.is_system_admin:
        return Tarefa.objects.all()
    
    if user.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO]:
        return Tarefa.objects.all()
    
    if user.papel == UserRole.CHEFE_NUCLEO:
        return Tarefa.objects.filter(nucleo=user.nucleo)
    
    return Tarefa.objects.filter(
        Q(responsavel=user) |
        Q(participantes=user) |
        Q(criado_por=user)
    ).distinct()


@login_required
def tarefa_list(request):
    """
    Lista as tarefas visíveis ao usuário, 25 por página.

    O período padrão (Este Mês) é aplicado antes dos demais filtros, e as
    permissões de edição e exclusão são calculadas só para a página atual.
    O filtro "Usuário" cobre responsável ou participante.
    """

    busca = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    prioridade = request.GET.get("prioridade", "")
    nucleo_id = request.GET.get("nucleo", "")
    usuario_id = request.GET.get("usuario", "")
    categoria_id = request.GET.get("categoria", "")

    periodo = request.GET.get("periodo", PeriodoAnalise.ESTE_MES)
    data_inicio_raw = request.GET.get("data_inicio", "")
    data_fim_raw = request.GET.get("data_fim", "")

    periodo_form_data = {"periodo": periodo}
    if data_inicio_raw:
        periodo_form_data["data_inicio"] = data_inicio_raw
    if data_fim_raw:
        periodo_form_data["data_fim"] = data_fim_raw

    periodo_form = FiltroRelatorioForm(periodo_form_data)

    data_inicio_validada = None
    data_fim_validada = None
    periodo_invalido = False

    if periodo_form.is_valid():
        data_inicio_validada = periodo_form.cleaned_data.get("data_inicio")
        data_fim_validada = periodo_form.cleaned_data.get("data_fim")
    else:
        # Formulário inválido: volta para Este Mês, sem listar fora de um período
        periodo = PeriodoAnalise.ESTE_MES
        periodo_invalido = True

    periodos_validos = [valor for valor, _ in PeriodoAnalise.CHOICES]
    if periodo not in periodos_validos:
        periodo = PeriodoAnalise.ESTE_MES
        periodo_invalido = True

    service = AnalyticsService(request.user)
    data_inicio_periodo, data_fim_periodo = service.get_periodo_datas(
        periodo,
        data_inicio=data_inicio_validada,
        data_fim=data_fim_validada,
    )

    tarefas = get_tarefas_permitidas(request.user)

    if data_inicio_periodo and data_fim_periodo:
        # Converte date → datetime aware para aproveitar índice sem cast
        inicio_dt = timezone.make_aware(
            timezone.datetime.combine(data_inicio_periodo, timezone.datetime.min.time())
        )
        # Limite superior exclusivo: início do dia seguinte
        from datetime import timedelta
        fim_dt = timezone.make_aware(
            timezone.datetime.combine(data_fim_periodo + timedelta(days=1), timezone.datetime.min.time())
        )
        tarefas = tarefas.filter(criado_em__gte=inicio_dt, criado_em__lt=fim_dt)

    if busca:
        tarefas = tarefas.filter(
            Q(titulo__icontains=busca)
            | Q(descricao__icontains=busca)
            | Q(observacoes__icontains=busca)
        )

    if status:
        tarefas = tarefas.filter(status=status)

    if prioridade:
        tarefas = tarefas.filter(prioridade=prioridade)

    if nucleo_id:
        tarefas = tarefas.filter(nucleo_id=nucleo_id)

    if categoria_id:
        tarefas = tarefas.filter(categoria_id=categoria_id)

    if usuario_id:
        tarefas = tarefas.filter(
            Q(responsavel_id=usuario_id) | Q(participantes__id=usuario_id)
        ).distinct()


    # Whitelist explícita — nenhum valor externo chega diretamente ao ORM.
    _SORT_MAP = {
        "titulo":      "titulo",
        "nucleo":      "nucleo__sigla",
        "responsavel": "responsavel__matricula",
        "status":      "status",
        "prioridade":  "prioridade",
        "prazo":       "prazo",
        "criado_em":   "criado_em",
    }

    sort_param = request.GET.get("sort", "criado_em")
    direction = request.GET.get("direction", "desc")

    # Sanitização: valores fora da whitelist voltam ao padrão
    if sort_param not in _SORT_MAP:
        sort_param = "criado_em"
        direction = "desc"
    if direction not in ("asc", "desc"):
        direction = "desc"

    sort_field = _SORT_MAP[sort_param]
    sort_expr = f"-{sort_field}" if direction == "desc" else sort_field

    # Ordenação secundária sempre por -pk para estabilidade entre páginas
    tarefas = tarefas.select_related(
        "categoria", "nucleo", "responsavel", "criado_por"
    ).order_by(sort_expr, "-pk")


    # O QuerySet só é avaliado a partir da paginação
    paginator = Paginator(tarefas, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    for tarefa in page_obj.object_list:
        tarefa.pode_editar = tarefa.pode_ser_editada_por(request.user)
        tarefa.pode_deletar = tarefa.pode_ser_excluida_por(request.user)

    from organizacao.models import Nucleo
    from accounts.models import User
    from categorias.models import CategoriaTarefa

    nucleos = Nucleo.objects.filter(ativo=True).order_by("nome")
    categorias = CategoriaTarefa.objects.filter(ativo=True).order_by("nome")
    usuarios = User.objects.filter(ativo=True, is_superuser=False).order_by("matricula")

    # Restrição para Chefe de Núcleo (não se aplica se for Admin)
    if request.user.papel == UserRole.CHEFE_NUCLEO and not (
        request.user.is_superuser or request.user.is_system_admin
    ):
        nucleos = nucleos.filter(id=request.user.nucleo_id)
        usuarios = usuarios.filter(nucleo=request.user.nucleo)

    pode_gerenciar = usuario_pode_gerenciar_tarefas(request.user)

    tem_filtro_extra = bool(
        busca
        or status
        or prioridade
        or nucleo_id
        or categoria_id
        or usuario_id
    )
    mostrar_limpar = tem_filtro_extra or periodo != PeriodoAnalise.ESTE_MES

    context = {
        "tarefas": page_obj,       # iterável no template (compatível com {% for tarefa in tarefas %})
        "page_obj": page_obj,
        "paginator": paginator,
        "total_tarefas": paginator.count,

        "periodo": periodo,
        "periodo_choices": PeriodoAnalise.CHOICES,
        "data_inicio": data_inicio_validada or data_inicio_raw,
        "data_fim": data_fim_validada or data_fim_raw,
        "periodo_invalido": periodo_invalido,

        "busca": busca,
        "status_selecionado": status,
        "prioridade_selecionada": prioridade,
        "nucleo_selecionado": nucleo_id,
        "usuario_selecionado": usuario_id,
        "categoria_selecionada": categoria_id,

        "status_choices": StatusTarefa.choices,
        "prioridade_choices": PrioridadeTarefa.choices,

        "nucleos": nucleos,
        "usuarios": usuarios,
        "categorias": categorias,

        "pode_gerenciar": pode_gerenciar,

        "mostrar_limpar": mostrar_limpar,

        "sort_param": sort_param,
        "direction": direction,
    }

    return render(request, "tarefas/tarefa_list.html", context)



@login_required
def tarefa_minhas(request):
    """
    Lista as tarefas em que o usuário é responsável ou participante.

    Os cards de resumo consideram todas as tarefas do usuário,
    independentemente do filtro de período aplicado à listagem.
    """

    busca = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    prioridade = request.GET.get("prioridade", "")
    nucleo_id = request.GET.get("nucleo", "")
    categoria_id = request.GET.get("categoria", "")
    papel = request.GET.get("papel", "")

    periodo = request.GET.get("periodo", PeriodoAnalise.ESTE_MES)
    data_inicio_raw = request.GET.get("data_inicio", "")
    data_fim_raw = request.GET.get("data_fim", "")

    periodo_form_data = {"periodo": periodo}
    if data_inicio_raw:
        periodo_form_data["data_inicio"] = data_inicio_raw
    if data_fim_raw:
        periodo_form_data["data_fim"] = data_fim_raw

    periodo_form = FiltroRelatorioForm(periodo_form_data)

    data_inicio_validada = None
    data_fim_validada = None
    periodo_invalido = False

    if periodo_form.is_valid():
        data_inicio_validada = periodo_form.cleaned_data.get("data_inicio")
        data_fim_validada = periodo_form.cleaned_data.get("data_fim")
    else:
        periodo = PeriodoAnalise.ESTE_MES
        periodo_invalido = True

    periodos_validos = [valor for valor, _ in PeriodoAnalise.CHOICES]
    if periodo not in periodos_validos:
        periodo = PeriodoAnalise.ESTE_MES
        periodo_invalido = True

    service = AnalyticsService(request.user)
    data_inicio_periodo, data_fim_periodo = service.get_periodo_datas(
        periodo,
        data_inicio=data_inicio_validada,
        data_fim=data_fim_validada,
    )

    # Cards de resumo: todas as tarefas do usuário, sem filtro de período
    tarefas_usuario = Tarefa.objects.filter(
        Q(responsavel=request.user) | Q(participantes=request.user)
    ).distinct()

    tarefas_base = tarefas_usuario.exclude(status=StatusTarefa.CANCELADA)

    total_responsavel = Tarefa.objects.filter(
        responsavel=request.user
    ).exclude(status=StatusTarefa.CANCELADA).count()

    total_participante = Tarefa.objects.filter(
        participantes=request.user
    ).exclude(
        responsavel=request.user  # Evita contar duas vezes
    ).exclude(status=StatusTarefa.CANCELADA).distinct().count()

    total_atrasadas = tarefas_base.filter(
        Q(status=StatusTarefa.ATRASADA) |
        Q(
            prazo__lt=timezone.localdate(),
            status__in=[StatusTarefa.NOVA, StatusTarefa.EM_ANDAMENTO],
        )
    ).count()

    total_concluidas = tarefas_base.filter(
        status=StatusTarefa.CONCLUIDA
    ).count()

    total_canceladas = tarefas_usuario.filter(
        status=StatusTarefa.CANCELADA
    ).count()

    tarefas = Tarefa.objects.filter(
        Q(responsavel=request.user) | Q(participantes=request.user)
    ).distinct()

    if data_inicio_periodo and data_fim_periodo:
        from datetime import timedelta
        inicio_dt = timezone.make_aware(
            timezone.datetime.combine(data_inicio_periodo, timezone.datetime.min.time())
        )
        fim_dt = timezone.make_aware(
            timezone.datetime.combine(data_fim_periodo + timedelta(days=1), timezone.datetime.min.time())
        )
        tarefas = tarefas.filter(criado_em__gte=inicio_dt, criado_em__lt=fim_dt)

    if busca:
        tarefas = tarefas.filter(
            Q(titulo__icontains=busca) | Q(descricao__icontains=busca)
        )

    if status:
        tarefas = tarefas.filter(status=status)

    if prioridade:
        tarefas = tarefas.filter(prioridade=prioridade)

    if nucleo_id:
        tarefas = tarefas.filter(nucleo_id=nucleo_id)

    if categoria_id:
        tarefas = tarefas.filter(categoria_id=categoria_id)

    if papel == "responsavel":
        tarefas = tarefas.filter(responsavel=request.user)
    elif papel == "participante":
        tarefas = tarefas.filter(participantes=request.user).exclude(responsavel=request.user)

    _SORT_MAP = {
        "titulo":     "titulo",
        "nucleo":     "nucleo__sigla",
        "status":     "status",
        "prioridade": "prioridade",
        "prazo":      "prazo",
        "criado_em":  "criado_em",
    }

    sort_param = request.GET.get("sort", "criado_em")
    direction = request.GET.get("direction", "desc")

    if sort_param not in _SORT_MAP:
        sort_param = "criado_em"
        direction = "desc"
    if direction not in ("asc", "desc"):
        direction = "desc"

    sort_field = _SORT_MAP[sort_param]
    sort_expr = f"-{sort_field}" if direction == "desc" else sort_field

    tarefas = tarefas.select_related(
        "categoria", "nucleo", "responsavel", "criado_por"
    ).order_by(sort_expr, "-pk")

    paginator = Paginator(tarefas, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    for tarefa in page_obj.object_list:
        tarefa.pode_editar = tarefa.pode_ser_editada_por(request.user)

    from organizacao.models import Nucleo
    from categorias.models import CategoriaTarefa

    nucleos = Nucleo.objects.filter(ativo=True).order_by("nome")
    categorias = CategoriaTarefa.objects.filter(ativo=True).order_by("nome")

    pode_criar = usuario_pode_gerenciar_tarefas(request.user)

    tem_filtro_extra = bool(
        busca or status or prioridade or nucleo_id or categoria_id or papel
    )
    mostrar_limpar = tem_filtro_extra or periodo != PeriodoAnalise.ESTE_MES

    context = {
        "tarefas": page_obj,
        "page_obj": page_obj,
        "paginator": paginator,
        "total_tarefas": paginator.count,

        "periodo": periodo,
        "periodo_choices": PeriodoAnalise.CHOICES,
        "data_inicio": data_inicio_validada or data_inicio_raw,
        "data_fim": data_fim_validada or data_fim_raw,
        "periodo_invalido": periodo_invalido,

        "busca": busca,
        "status_selecionado": status,
        "prioridade_selecionada": prioridade,
        "nucleo_selecionado": nucleo_id,
        "categoria_selecionada": categoria_id,
        "papel_selecionado": papel,

        "status_choices": StatusTarefa.choices,
        "prioridade_choices": PrioridadeTarefa.choices,

        "nucleos": nucleos,
        "categorias": categorias,

        "pode_criar": pode_criar,

        "mostrar_limpar": mostrar_limpar,

        "sort_param": sort_param,
        "direction": direction,

        "total_responsavel": total_responsavel,
        "total_participante": total_participante,
        "total_atrasadas": total_atrasadas,
        "total_concluidas": total_concluidas,
        "total_canceladas": total_canceladas,
    }

    return render(request, "tarefas/tarefa_minha.html", context)



@login_required
def tarefa_detail(request, pk):
    """
    Detalhes de uma tarefa específica.
    """
    from .models import StatusAceite
    
    tarefa = get_object_or_404(Tarefa, pk=pk)
    
    # Verificar permissão de visualização
    if not tarefa.pode_ser_visualizada_por(request.user):
        raise PermissionDenied("Você não tem permissão para visualizar esta tarefa.")
    
    
    # Ordenação configurável (padrão: mais recentes primeiro)
    ordem = request.GET.get('ordem', 'recentes')
    if ordem == 'antigos':
        comentarios_qs = tarefa.comentarios.select_related('usuario').order_by('criado_em')
    else:
        comentarios_qs = tarefa.comentarios.select_related('usuario').order_by('-criado_em')
    
    # Paginação de comentários
    from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
    
    COMENTARIOS_POR_PAGINA = 10
    paginator = Paginator(comentarios_qs, COMENTARIOS_POR_PAGINA)
    pagina = request.GET.get('pagina', 1)
    
    try:
        comentarios = paginator.page(pagina)
    except PageNotAnInteger:
        comentarios = paginator.page(1)
    except EmptyPage:
        comentarios = paginator.page(paginator.num_pages)
    
    total_comentarios = comentarios_qs.count()
    
    if request.method == "POST":
        if not tarefa.pode_comentar(request.user):
            messages.error(request, tarefa.motivo_bloqueio_comentario())
            return redirect("tarefas:detail", pk=pk)
        
        form_comentario = ComentarioTarefaForm(request.POST)
        if form_comentario.is_valid():
            comentario = form_comentario.save(commit=False)
            comentario.tarefa = tarefa
            comentario.usuario = request.user
            comentario.save()
            registrar_acao(
                request, AcaoAuditoria.CRIACAO, "tarefas",
                f"Adicionou comentário na tarefa: {tarefa.titulo}",
                objeto=tarefa,
                dados_extras={**_tarefa_info(tarefa), "comentario_id": comentario.pk},
            )
            messages.success(request, "Comentário adicionado com sucesso!")
            return redirect("tarefas:detail", pk=pk)
    else:
        registrar_acao(
            request, AcaoAuditoria.ACESSO, "tarefas",
            f"Visualizou a tarefa: {tarefa.titulo}",
            objeto=tarefa,
            dados_extras=_tarefa_info(tarefa),
        )
        form_comentario = ComentarioTarefaForm()
    
    pode_deletar = tarefa.pode_ser_excluida_por(request.user)
    
    context = {
        "tarefa": tarefa,
        "comentarios": comentarios,
        "total_comentarios": total_comentarios,
        "ordem_comentarios": ordem,
        "form_comentario": form_comentario,
        "pode_editar": tarefa.pode_ser_editada_por(request.user),
        "pode_concluir": tarefa.pode_ser_concluida_por(request.user),
        "pode_iniciar": tarefa.pode_iniciar_tarefa(request.user),
        "pode_comentar": tarefa.pode_comentar(request.user),
        "pode_reabrir": tarefa.pode_reabrir(request.user),
        "pode_deletar": pode_deletar,
        "participantes": tarefa.participantes.all(),
        "precisa_aceitar": tarefa.usuario_precisa_aceitar(request.user) and tarefa.get_status_aceite_usuario(request.user) == StatusAceite.PENDENTE,
        "status_aceite_usuario": tarefa.get_status_aceite_usuario(request.user),
        "decisao_pendente": tarefa.decisao_criador_pendente and request.user == tarefa.criado_por,
        "tipo_decisao": tarefa.tipo_decisao_pendente,
        "historico": tarefa.historico.all().order_by('-data_hora')[:20],  # Últimos 20 eventos
    }
    
    return render(request, "tarefas/tarefa_detail.html", context)


@login_required
def comentario_editar(request, pk):
    """
    Edita um comentário existente.
    
    REGRAS:
    - Criador pode editar até 5 minutos após criação
    - Gerente/Adjunto podem editar sempre
    """
    comentario = get_object_or_404(ComentarioTarefa, pk=pk)
    tarefa = comentario.tarefa
    
    if tarefa.esta_concluida():
        messages.error(request, 'Não é possível editar comentários em tarefas concluídas.')
        return redirect("tarefas:detail", pk=tarefa.pk)
    
    if not comentario.pode_ser_editado_por(request.user):
        minutos = comentario.minutos_desde_criacao()
        if minutos > 5 and comentario.usuario == request.user:
            messages.error(
                request,
                f'O prazo de 5 minutos para edição expirou (passaram-se {minutos} minutos).'
            )
        else:
            messages.error(request, 'Você não tem permissão para editar este comentário.')
        return redirect("tarefas:detail", pk=tarefa.pk)
    
    if request.method == "POST":
        texto_anterior = comentario.texto
        novo_texto = request.POST.get('texto', '').strip()
        
        if novo_texto:
            # Usuário lido pelos signals de notificação
            comentario._usuario_alteracao = request.user
            comentario.texto = novo_texto
            comentario.save()
            
            # Registra no histórico apenas se houve mudança
            if texto_anterior != novo_texto:
                from .models import HistoricoTarefa, AcaoHistorico
                HistoricoTarefa.registrar(
                    tarefa=tarefa,
                    usuario=request.user,
                    acao=AcaoHistorico.EDICAO,
                    campo='Comentário',
                    anterior=texto_anterior[:100] + "..." if len(texto_anterior) > 100 else texto_anterior,
                    novo=novo_texto[:100] + "..." if len(novo_texto) > 100 else novo_texto,
                    descricao=f'Comentário editado por {request.user.get_full_name() or request.user.username}'
                )
            
            from auditoria.models import AcaoAuditoria
            registrar_acao(request, AcaoAuditoria.EDICAO, "tarefas",
                f"Editou comentário na tarefa: {tarefa.titulo}",
                objeto=tarefa, dados_extras=_tarefa_info(tarefa))
            
            messages.success(request, 'Comentário atualizado com sucesso!')
        else:
            messages.error(request, 'O comentário não pode estar vazio.')
    
    return redirect("tarefas:detail", pk=tarefa.pk)


@login_required
def comentario_excluir(request, pk):
    """
    Exclui um comentário.
    
    REGRAS:
    - Criador pode excluir até 5 minutos após criação
    - Gerente/Adjunto podem excluir sempre
    """
    comentario = get_object_or_404(ComentarioTarefa, pk=pk)
    tarefa = comentario.tarefa
    
    if tarefa.esta_concluida():
        messages.error(request, 'Não é possível excluir comentários em tarefas concluídas.')
        return redirect("tarefas:detail", pk=tarefa.pk)
    
    if not comentario.pode_ser_excluido_por(request.user):
        minutos = comentario.minutos_desde_criacao()
        if minutos > 5 and comentario.usuario == request.user:
            messages.error(
                request,
                f'O prazo de 5 minutos para exclusão expirou (passaram-se {minutos} minutos).'
            )
        else:
            messages.error(request, 'Você não tem permissão para excluir este comentário.')
        return redirect("tarefas:detail", pk=tarefa.pk)
    
    if request.method == "POST":
        texto_excluido = comentario.texto
        usuario_comentario = comentario.usuario
        
        # Usuário lido pelo signal de exclusão
        comentario._usuario_exclusao = request.user
        comentario.delete()
        
        from auditoria.models import AcaoAuditoria
        registrar_acao(request, AcaoAuditoria.EXCLUSAO, "tarefas",
            f"Excluiu comentário na tarefa: {tarefa.titulo}",
            objeto=tarefa, dados_extras=_tarefa_info(tarefa))
        
        messages.success(request, 'Comentário excluído com sucesso!')
    
    return redirect("tarefas:detail", pk=tarefa.pk)


@login_required
def tarefa_concluir(request, pk):
    """
    Conclui uma tarefa diretamente (sem passar pelo formulário de edição).
    
    Permite que usuários com permissão marquem a tarefa como concluída
    de forma rápida, diretamente da tela de detalhes.
    """
    tarefa = get_object_or_404(Tarefa, pk=pk)
    
    if not tarefa.pode_ser_concluida_por(request.user):
        raise PermissionDenied("Você não tem permissão para concluir esta tarefa.")
    
    if tarefa.status in [StatusTarefa.CONCLUIDA, StatusTarefa.CANCELADA]:
        status_atual = tarefa.get_status_display()
        messages.warning(
            request,
            f'Esta tarefa já está com status "{status_atual}" e não pode ser concluída novamente.'
        )
        return redirect("tarefas:detail", pk=pk)
    
    # Apenas POST para evitar conclusão acidental via GET
    if request.method == "POST":
        # Usuário lido pelo signal de histórico
        tarefa._usuario_alteracao = request.user
        tarefa.status = StatusTarefa.CONCLUIDA
        tarefa.data_conclusao = timezone.now()
        tarefa.save()
        
        from auditoria.models import AcaoAuditoria
        registrar_acao(request, AcaoAuditoria.EDICAO, "tarefas",
            f"Concluiu a tarefa: {tarefa.titulo}",
            objeto=tarefa, dados_extras=_tarefa_info(tarefa))
        
        messages.success(
            request,
            f'Tarefa "{tarefa.titulo}" concluída com sucesso!'
        )
    
    return redirect("tarefas:detail", pk=pk)


@login_required
def tarefa_reabrir(request, pk):
    """
    Reabre uma tarefa concluída.
    
    Apenas usuários com permissão adequada podem reabrir tarefas.
    Ao reabrir:
    - Status muda para EM_ANDAMENTO
    - data_conclusao é limpa
    - Registra no histórico
    - Notifica envolvidos
    """
    tarefa = get_object_or_404(Tarefa, pk=pk)
    
    if not tarefa.pode_reabrir(request.user):
        raise PermissionDenied("Você não tem permissão para reabrir esta tarefa.")
    
    if not tarefa.esta_concluida():
        messages.warning(request, "Esta tarefa não está concluída e não pode ser reaberta.")
        return redirect("tarefas:detail", pk=pk)
    
    # Apenas POST para evitar reabertura acidental
    if request.method == "POST":
        # Usuário lido pelo signal de histórico
        tarefa._usuario_alteracao = request.user
        tarefa.status = StatusTarefa.EM_ANDAMENTO
        tarefa.data_conclusao = None
        tarefa.save()
        
        from auditoria.models import AcaoAuditoria
        registrar_acao(request, AcaoAuditoria.EDICAO, "tarefas",
            f"Reabriu a tarefa: {tarefa.titulo}",
            objeto=tarefa, dados_extras=_tarefa_info(tarefa))
        
        messages.success(
            request,
            f'Tarefa "{tarefa.titulo}" reaberta com sucesso!'
        )
    
    return redirect("tarefas:detail", pk=pk)


@login_required
def tarefa_iniciar(request, pk):
    """
    Inicia uma tarefa, mudando status de NOVA para EM_ANDAMENTO.
    
    Permite que responsáveis e participantes declarem formalmente
    quando começam a trabalhar em uma tarefa.
    
    Registra:
    - data_inicio_real
    - usuario_que_iniciou
    - Entrada no HistoricoTarefa
    - Notificações aos envolvidos
    """
    tarefa = get_object_or_404(Tarefa, pk=pk)
    
    if not tarefa.pode_iniciar_tarefa(request.user):
        raise PermissionDenied("Você não tem permissão para iniciar esta tarefa.")
    
    if tarefa.status == StatusTarefa.NOVA:
        pass
    elif tarefa.status == StatusTarefa.ATRASADA and not tarefa.data_inicio_real:
        pass  # Tarefa auto-atualizada de NOVA para ATRASADA, pode iniciar
    else:
        messages.warning(
            request,
            f'Esta tarefa já está com status "{tarefa.get_status_display()}" e não pode ser iniciada.'
        )
        return redirect("tarefas:detail", pk=pk)
    
    # Apenas POST para evitar início acidental
    if request.method == "POST":
        status_anterior = tarefa.status
        
        tarefa.data_inicio_real = timezone.now()
        tarefa.usuario_que_iniciou = request.user
        
        # NOVA passa a EM_ANDAMENTO; ATRASADA permanece ATRASADA
        if tarefa.status == StatusTarefa.NOVA:
            tarefa.status = StatusTarefa.EM_ANDAMENTO
        
        # O início tem registro explícito abaixo, inclusive quando já está atrasada.
        # Suprimir apenas o histórico automático deste save; manter os demais signals.
        tarefa._usuario_alteracao = request.user
        skip_history_anterior = getattr(tarefa, '_skip_history', False)
        tarefa._skip_history = True
        try:
            tarefa.save()
        finally:
            tarefa._skip_history = skip_history_anterior
        
        from .models import HistoricoTarefa, AcaoHistorico
        HistoricoTarefa.registrar(
            tarefa=tarefa,
            usuario=request.user,
            acao=AcaoHistorico.INICIO,
            campo='status',
            anterior=status_anterior,
            novo=tarefa.status,
            descricao=f'Tarefa iniciada por {request.user.get_full_name() or request.user.username}'
        )
        
        from auditoria.models import AcaoAuditoria
        registrar_acao(request, AcaoAuditoria.EDICAO, "tarefas",
            f"Iniciou a tarefa: {tarefa.titulo}",
            objeto=tarefa, dados_extras=_tarefa_info(tarefa))
        
        messages.success(
            request,
            f'Tarefa "{tarefa.titulo}" iniciada com sucesso!'
        )
    
    return redirect("tarefas:detail", pk=pk)


@login_required
def tarefa_aceitar(request, pk):
    """
    Aceita uma tarefa que foi atribuída ao usuário.
    
    O usuário deve ter um aceite pendente para esta tarefa.
    """
    tarefa = get_object_or_404(Tarefa, pk=pk)
    
    from .models import TarefaAceite, StatusAceite, AcaoHistorico, HistoricoTarefa
    
    try:
        aceite = TarefaAceite.objects.get(tarefa=tarefa, usuario=request.user)
    except TarefaAceite.DoesNotExist:
        messages.error(request, "Você não tem um aceite pendente para esta tarefa.")
        return redirect("tarefas:detail", pk=pk)
    
    if aceite.status != StatusAceite.PENDENTE:
        messages.warning(request, f"Você já {aceite.get_status_display().lower()} esta tarefa.")
        return redirect("tarefas:detail", pk=pk)
    
    if request.method == "POST":
        aceite.status = StatusAceite.ACEITO
        aceite.data_decisao = timezone.now()
        aceite.save()
        
        tipo_aceite = "responsável" if aceite.is_responsavel else "participante"
        HistoricoTarefa.registrar(
            tarefa=tarefa,
            usuario=request.user,
            acao=AcaoHistorico.EDICAO,
            campo='aceite',
            anterior=None,
            novo='ACEITO',
            descricao=f"{request.user.get_full_name() or request.user.username} aceitou a tarefa como {tipo_aceite}"
        )
        
        from auditoria.models import AcaoAuditoria
        registrar_acao(request, AcaoAuditoria.EDICAO, "tarefas",
            f"Aceitou a tarefa: {tarefa.titulo}",
            objeto=tarefa, dados_extras=_tarefa_info(tarefa))
        
        from .notificacao_utils import notificar_tarefa_aceita
        notificar_tarefa_aceita(tarefa, request.user)
        
        messages.success(request, f'Você aceitou a tarefa "{tarefa.titulo}"!')
    
    return redirect("tarefas:detail", pk=pk)


@login_required
def tarefa_recusar(request, pk):
    """
    Recusa uma tarefa que foi atribuída ao usuário.
    
    O usuário pode informar um motivo opcional para a recusa.
    """
    tarefa = get_object_or_404(Tarefa, pk=pk)
    
    from .models import TarefaAceite, StatusAceite, AcaoHistorico, HistoricoTarefa
    
    try:
        aceite = TarefaAceite.objects.get(tarefa=tarefa, usuario=request.user)
    except TarefaAceite.DoesNotExist:
        messages.error(request, "Você não tem um aceite pendente para esta tarefa.")
        return redirect("tarefas:detail", pk=pk)
    
    if aceite.status != StatusAceite.PENDENTE:
        messages.warning(request, f"Você já {aceite.get_status_display().lower()} esta tarefa.")
        return redirect("tarefas:detail", pk=pk)
    
    if request.method == "POST":
        # Motivo opcional, enviado pelo SweetAlert
        motivo = request.POST.get('motivo', '').strip()
        
        aceite.status = StatusAceite.RECUSADO
        aceite.data_decisao = timezone.now()
        aceite.motivo_recusa = motivo
        aceite.save()
        
        tipo_aceite = "responsável" if aceite.is_responsavel else "participante"
        descricao = f"{request.user.get_full_name() or request.user.username} recusou a tarefa como {tipo_aceite}"
        if motivo:
            descricao += f". Motivo: {motivo}"
        
        HistoricoTarefa.registrar(
            tarefa=tarefa,
            usuario=request.user,
            acao=AcaoHistorico.EDICAO,
            campo='aceite',
            anterior=None,
            novo='RECUSADO',
            descricao=descricao
        )
        
        from auditoria.models import AcaoAuditoria
        registrar_acao(request, AcaoAuditoria.EDICAO, "tarefas",
            f"Recusou a tarefa: {tarefa.titulo}",
            objeto=tarefa, dados_extras=_tarefa_info(tarefa))
        
        from .notificacao_utils import notificar_tarefa_recusada
        notificar_tarefa_recusada(tarefa, request.user, motivo)
        
        # Fluxo condicional após a recusa
        
        # Se é o responsável que recusou, marcar para reatribuição
        if aceite.is_responsavel:
            tarefa.necessita_reatribuicao = True
            tarefa.save()
        
        if tarefa.todos_recusaram() and not tarefa.tem_aceite_pendente():
            # Se todos recusaram, cancela a tarefa automaticamente
            tarefa.status = StatusTarefa.CANCELADA
            tarefa.save()
            
            HistoricoTarefa.registrar(
                tarefa=tarefa,
                usuario=request.user,
                acao=AcaoHistorico.CANCELAMENTO,
                campo='status',
                anterior=tarefa.get_status_display(),
                novo='CANCELADA',
                descricao='Tarefa cancelada automaticamente - todos os usuários designados recusaram'
            )
            
            messages.warning(
                request,
                f'Você recusou a tarefa "{tarefa.titulo}". Como todos os designados recusaram, ela foi cancelada automaticamente.'
            )
        elif aceite.is_responsavel:
            messages.warning(
                request,
                f'Você recusou a tarefa "{tarefa.titulo}" como responsável. Ela precisa ser reatribuída.'
            )
        else:
            # Apenas notificação padrão se não foi cancelada
            messages.warning(request, f'Você recusou a tarefa "{tarefa.titulo}".')
        
        # Sinaliza ao criador que há uma decisão pendente
        tarefa.decisao_criador_pendente = True
        
        if tarefa.todos_recusaram() and not tarefa.tem_aceite_pendente():
            tarefa.tipo_decisao_pendente = 'TODOS_RECUSARAM'
        else:
            tarefa.tipo_decisao_pendente = 'RECUSA_INDIVIDUAL'
        
        tarefa.save()
        
        from .notificacao_utils import notificar_decisao_pendente
        notificar_decisao_pendente(tarefa)
    
    return redirect("tarefas:detail", pk=pk)


@login_required
def tarefa_reativar(request, pk):
    """
    Reativa uma tarefa cancelada.
    
    - Volta status para NOVA
    - Reseta todos os aceites para PENDENTE
    - Limpa motivos de recusa
    - Notifica usuários novamente
    """
    tarefa = get_object_or_404(Tarefa, pk=pk)
    
    # Verificar permissão (apenas criador)
    if request.user != tarefa.criado_por:
        raise PermissionDenied("Apenas o criador pode reativar esta tarefa.")
    
    if request.method == "POST":
        from .models import StatusTarefa, StatusAceite, AcaoHistorico, HistoricoTarefa
        
        tarefa.status = StatusTarefa.NOVA
        tarefa.decisao_criador_pendente = False
        tarefa.tipo_decisao_pendente = None
        tarefa.save()
        
        aceites = tarefa.aceites.all()
        for aceite in aceites:
            aceite.status = StatusAceite.PENDENTE
            aceite.data_decisao = None
            aceite.motivo_recusa = None
            aceite.save()
        
        HistoricoTarefa.registrar(
            tarefa=tarefa,
            usuario=request.user,
            acao=AcaoHistorico.EDICAO,
            campo='status',
            anterior='CANCELADA',
            novo='NOVA',
            descricao=f'Tarefa reativada por {request.user.get_full_name() or request.user.username}. Aceites resetados.'
        )
        
        from auditoria.models import AcaoAuditoria
        registrar_acao(request, AcaoAuditoria.EDICAO, "tarefas",
            f"Reativou a tarefa: {tarefa.titulo}",
            objeto=tarefa, dados_extras=_tarefa_info(tarefa))
        
        from .notificacao_utils import notificar_tarefa_reativada
        notificar_tarefa_reativada(tarefa)
        
        messages.success(
            request,
            f'✅ Tarefa "{tarefa.titulo}" reativada! Usuários foram notificados novamente.'
        )
    
    return redirect("tarefas:detail", pk=pk)


@login_required
def tarefa_manter_cancelada(request, pk):
    """
    Mantém tarefa cancelada e remove flag de decisão pendente.
    """
    tarefa = get_object_or_404(Tarefa, pk=pk)
    
    # Verificar permissão (apenas criador)
    if request.user != tarefa.criado_por:
        raise PermissionDenied("Apenas o criador pode tomar esta decisão.")
    
    if request.method == "POST":
        tarefa.decisao_criador_pendente = False
        tarefa.tipo_decisao_pendente = None
        tarefa.save()
        
        from auditoria.models import AcaoAuditoria
        registrar_acao(request, AcaoAuditoria.EDICAO, "tarefas",
            f"Manteve a tarefa cancelada: {tarefa.titulo}",
            objeto=tarefa, dados_extras=_tarefa_info(tarefa))
        
        messages.info(
            request,
            f'Tarefa "{tarefa.titulo}" permanece cancelada.'
        )
    
    return redirect("tarefas:detail", pk=pk)


@login_required
def tarefa_iniciar_reatribuicao(request, pk):
    """
    Remove flag de decisão pendente e redireciona para edição.
    """
    tarefa = get_object_or_404(Tarefa, pk=pk)
    
    # Verificar permissão (apenas criador)
    if request.user != tarefa.criado_por:
        raise PermissionDenied("Apenas o criador pode reatribuir esta tarefa.")
    
    tarefa.decisao_criador_pendente = False
    tarefa.tipo_decisao_pendente = None
    tarefa.save()
    
    from auditoria.models import AcaoAuditoria
    registrar_acao(request, AcaoAuditoria.EDICAO, "tarefas",
        f"Iniciou reatribuição da tarefa: {tarefa.titulo}",
        objeto=tarefa, dados_extras=_tarefa_info(tarefa))
    
    messages.info(request, 'Reatribua a tarefa editando responsável e participantes.')
    return redirect("tarefas:update", pk=pk)


@login_required
def tarefa_create(request):
    """
    Cria uma nova tarefa.
    """
    if not usuario_pode_gerenciar_tarefas(request.user):
        raise PermissionDenied("Você não tem permissão para criar tarefas.")
    
    if request.method == "POST":
        form = TarefaCreateForm(request.POST, user_logado=request.user)
        if form.is_valid():
            tarefa = form.save(commit=False)
            tarefa.criado_por = request.user
            # Usuário lido pelo signal de histórico
            tarefa._usuario_alteracao = request.user
            tarefa.save()
            
            # Também usado no histórico das alterações M2M de participantes
            tarefa._usuario_alteracao = request.user
            form.save_m2m()
            
            tarefa.criar_aceites_pendentes()
            
            messages.success(
                request,
                f'Tarefa "{tarefa.titulo}" criada com sucesso!'
            )
            registrar_acao(request, AcaoAuditoria.CRIACAO, "tarefas",
                f"Criou a tarefa: {tarefa.titulo}",
                objeto=tarefa, dados_extras=_tarefa_info(tarefa))
            return redirect("tarefas:detail", pk=tarefa.pk)
    else:
        form = TarefaCreateForm(user_logado=request.user)
    
    context = {
        "form": form,
        "title": "Nova Tarefa",
        "action": "create"
    }
    
    return render(request, "tarefas/tarefa_form.html", context)


@login_required
def tarefa_update(request, pk):
    """
    Edita uma tarefa existente.
    """
    tarefa = get_object_or_404(Tarefa, pk=pk)
    
    # Tarefas concluídas precisam ser reabertas antes da edição
    if tarefa.esta_concluida():
        raise PermissionDenied("Não é possível editar tarefas concluídas. Reabra a tarefa primeiro.")
    
    if not tarefa.pode_ser_editada_por(request.user):
        raise PermissionDenied("Você não tem permissão para editar esta tarefa.")
    
    if request.method == "POST":
        tarefa_antiga = Tarefa.objects.get(pk=pk)
        form = TarefaUpdateForm(request.POST, instance=tarefa, user_logado=request.user)
        if form.is_valid():
            # Usuário lido pelo signal de histórico
            tarefa._usuario_alteracao = request.user
            tarefa = form.save()
            
            tarefa._usuario_alteracao = request.user
            
            # Ao editar, aceites não aceitos voltam a PENDENTE e as notificações são reenviadas
            from .models import StatusAceite
            registrar_mudancas(request, "tarefas", tarefa_antiga, tarefa)
            from .notificacao_utils import notificar_aceite_pendente
            
            todos_aceites = tarefa.aceites.all()
            aceites_nao_aceitos = todos_aceites.exclude(status=StatusAceite.ACEITO)
            
            if aceites_nao_aceitos.exists():
                usuarios_notificados = []
                for aceite in aceites_nao_aceitos:
                    aceite.status = StatusAceite.PENDENTE
                    aceite.data_decisao = None
                    aceite.motivo_recusa = None
                    aceite.save()
                    
                    notificar_aceite_pendente(aceite)
                    usuarios_notificados.append(aceite.usuario.get_full_name() or aceite.usuario.username)
                
                if tarefa.decisao_criador_pendente:
                    tarefa.decisao_criador_pendente = False
                    tarefa.tipo_decisao_pendente = None
                    tarefa.save()
                
                if usuarios_notificados:
                    nomes = ", ".join(usuarios_notificados[:3])
                    if len(usuarios_notificados) > 3:
                        nomes += f" e mais {len(usuarios_notificados) - 3}"
                    messages.success(
                        request,
                        f'✅ Tarefa "{tarefa.titulo}" atualizada! Notificações reenviadas para: {nomes}'
                    )
                else:
                    messages.success(
                        request,
                        f'Tarefa "{tarefa.titulo}" atualizada com sucesso!'
                    )
            else:
                messages.success(
                    request,
                    f'Tarefa "{tarefa.titulo}" atualizada com sucesso!'
                )
            return redirect("tarefas:detail", pk=pk)
    else:
        form = TarefaUpdateForm(instance=tarefa, user_logado=request.user)
        registrar_acao(
            request, AcaoAuditoria.ACESSO, "tarefas",
            f"Abriu edição da tarefa: {tarefa.titulo}",
            objeto=tarefa,
            dados_extras=_tarefa_info(tarefa),
        )

    context = {
        "form": form,
        "title": f"Editar: {tarefa.titulo}",
        "action": "update",
        "tarefa": tarefa
    }
    
    return render(request, "tarefas/tarefa_form.html", context)


@login_required
def tarefa_delete(request, pk):
    """
    Exclui uma tarefa.

    Permissões centralizadas em Tarefa.pode_ser_excluida_por().
    """
    tarefa = get_object_or_404(Tarefa, pk=pk)

    # Tarefas concluídas precisam ser reabertas antes da exclusão
    if tarefa.esta_concluida():
        raise PermissionDenied("Não é possível excluir tarefas concluídas. Reabra a tarefa primeiro se necessário.")

    if not tarefa.pode_ser_excluida_por(request.user):
        if request.user.papel == UserRole.CHEFE_NUCLEO:
            raise PermissionDenied("Você só pode excluir tarefas do seu núcleo.")
        if request.user.papel == UserRole.AGENTE:
            raise PermissionDenied("Agentes só podem excluir tarefas que eles mesmos criaram.")
        raise PermissionDenied("Você não tem permissão para excluir tarefas.")
    
    total_comentarios = tarefa.comentarios.count()
    tem_comentarios = total_comentarios > 0
    
    if request.method == "POST":
        titulo = tarefa.titulo
        
        # Definir usuário para notificações de exclusão
        tarefa._usuario_exclusao = request.user
        tarefa.delete()
        registrar_acao(request, AcaoAuditoria.EXCLUSAO, "tarefas", f"Excluiu a tarefa: {titulo}")
        
        messages.success(request, f'Tarefa "{titulo}" excluída com sucesso!')
        return redirect("tarefas:list")
    
    context = {
        "tarefa": tarefa,
        "tem_comentarios": tem_comentarios,
        "total_comentarios": total_comentarios,
    }
    
    return render(request, "tarefas/tarefa_confirm_delete.html", context)


@login_required
def api_usuarios_por_nucleo(request, nucleo_id):
    """
    API endpoint que retorna usuários ativos de um núcleo específico.
    
    Usado para popular dinamicamente o dropdown de responsável e participantes
    quando o usuário seleciona um núcleo no formulário de tarefa.
    
    Retorna JSON com lista de usuários: [{"id": 1, "nome": "Nome Completo"}, ...]
    """
    from django.http import JsonResponse
    from accounts.models import User
    
    if not usuario_pode_gerenciar_tarefas(request.user):
        return JsonResponse({"error": "Sem permissão"}, status=403)
    
    # Buscar usuários ativos do núcleo (excluir superusers)
    usuarios = User.objects.filter(
        ativo=True,
        is_superuser=False,
        nucleo_id=nucleo_id
    ).order_by('matricula')
    
    resultado = []
    for u in usuarios:
        nome = u.get_full_name() or u.username
        resultado.append({
            "id": u.id,
            "nome": nome
        })
    
    return JsonResponse({"usuarios": resultado})


def _montar_detalhamento_categorias(categorias, distribuicao):
    """
    Prepara as contagens completas e o detalhamento vertical do relatório.

    A contagem completa mantém todas as categorias ativas no contexto. O
    detalhamento mostrado na tela e na impressão contém somente categorias
    com movimento no período e também preserva categorias históricas que
    tenham sido desativadas depois da criação das tarefas.
    """
    distribuicao = list(distribuicao)
    totais_por_nome = {
        item['categoria__nome']: item['total']
        for item in distribuicao
    }

    contagens_categorias = [
        {
            'nome': categoria.nome,
            'total': totais_por_nome.get(categoria.nome, 0),
        }
        for categoria in categorias
    ]

    categorias_com_movimento = [
        {
            'nome': item['categoria__nome'] or 'Sem Categoria',
            'total': item['total'],
        }
        for item in distribuicao
        if item['total'] > 0
    ]
    categorias_com_movimento.sort(key=lambda item: item['nome'].casefold())

    return contagens_categorias, categorias_com_movimento


def _ordenar_dados_agentes(dados_agentes):
    """Ordena os agentes pelo nome exibido, ignorando caixa e acentuação."""

    def chave(item):
        nome = str(item.get('agente_nome') or '')
        nome_normalizado = unicodedata.normalize('NFKD', nome.casefold())
        nome_sem_acentos = ''.join(
            caractere
            for caractere in nome_normalizado
            if not unicodedata.combining(caractere)
        )
        return nome_sem_acentos, str(item.get('agente_matricula') or '').casefold()

    dados_agentes.sort(key=chave)
    return dados_agentes


def _formatar_periodo_relatorio(periodo, data_inicio, data_fim):
    """Retorna um período explícito e adequado para o cabeçalho do relatório."""
    meses = (
        '', 'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
        'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro',
    )

    def converter(valor):
        if isinstance(valor, date):
            return valor
        try:
            return date.fromisoformat(str(valor))
        except (TypeError, ValueError):
            return None

    inicio = converter(data_inicio)
    fim = converter(data_fim)
    rotulo_padrao = dict(PeriodoAnalise.CHOICES).get(periodo, str(periodo))

    if not inicio or not fim:
        return rotulo_padrao
    if periodo == PeriodoAnalise.ESTE_MES:
        return f'{meses[inicio.month]} de {inicio.year}'
    if periodo == PeriodoAnalise.HOJE:
        return f'{inicio.day} de {meses[inicio.month].lower()} de {inicio.year}'
    if periodo == PeriodoAnalise.ESTE_ANO:
        return f'Ano de {inicio.year} ({inicio:%d/%m/%Y} a {fim:%d/%m/%Y})'
    if inicio == fim:
        return inicio.strftime('%d/%m/%Y')
    return f'{rotulo_padrao} ({inicio:%d/%m/%Y} a {fim:%d/%m/%Y})'


@login_required
def relatorio_produtividade(request):
    """
    Gera um relatório institucional quantitativo de produtividade.
    """
    from analytics.services import AnalyticsService
    from analytics.constants import PeriodoAnalise
    from analytics.forms import FiltroRelatorioForm
    from organizacao.models import Nucleo
    from accounts.models import User
    from categorias.models import CategoriaTarefa

    periodo = request.GET.get('periodo', PeriodoAnalise.ESTE_MES)
    nucleo_id = request.GET.get('nucleo')
    usuario_id = request.GET.get('usuario')
    # Categoria não é filtro principal aqui, mas pode ser usado para filtrar o contexto global
    
    categoria_id = request.GET.get('categoria')
    
    data_inicio = request.GET.get('data_inicio')
    data_fim = request.GET.get('data_fim')

    service = AnalyticsService(request.user)
    
    has_full_access = request.user.is_superuser or request.user.is_staff or getattr(request.user, 'is_system_admin', False) or request.user.papel == 'GERENTE'

    nucleo_filtro = None
    if nucleo_id:
        nucleo_filtro = get_object_or_404(Nucleo, pk=nucleo_id)
    elif not has_full_access and (request.user.papel == 'CHEFE_NUCLEO' or request.user.papel == 'AGENTE'):
        nucleo_filtro = request.user.nucleo
        
    usuario_filtro = None
    if usuario_id:
        usuario_filtro = get_object_or_404(User, pk=usuario_id)
    elif not has_full_access and request.user.papel == 'AGENTE':
        # Se é agente e não tem permissão total, ele é o usuário filtro mandatório
        usuario_filtro = request.user

    categoria_filtro = None
    if categoria_id:
        categoria_filtro = get_object_or_404(CategoriaTarefa, pk=categoria_id)

    pode_ver_tudo = has_full_access or service.pode_ver_todos_nucleos()

    filter_nucleos = Nucleo.objects.filter(ativo=True) if pode_ver_tudo else []

    filter_usuarios = User.objects.none()
    if nucleo_filtro:
        filter_usuarios = User.objects.filter(nucleo=nucleo_filtro, ativo=True, is_superuser=False)
    elif pode_ver_tudo:
        filter_usuarios = User.objects.filter(ativo=True, is_superuser=False).order_by('nucleo__sigla', 'matricula')

    periodo_form = FiltroRelatorioForm({
        'periodo': periodo,
        'data_inicio': data_inicio if periodo == PeriodoAnalise.PERSONALIZADO else '',
        'data_fim': data_fim if periodo == PeriodoAnalise.PERSONALIZADO else '',
    })
    if not periodo_form.is_valid():
        return render(request, "tarefas/relatorio_produtividade.html", {
            'periodo': periodo,
            'periodo_choices': PeriodoAnalise.CHOICES,
            'data_inicio': data_inicio or '',
            'data_fim': data_fim or '',
            'erros_periodo': periodo_form.errors,
            'filter_nucleos': filter_nucleos,
            'filter_usuarios': filter_usuarios,
            'nucleo_filtro': nucleo_filtro,
            'usuario_filtro': usuario_filtro,
            'categoria_filtro': categoria_filtro,
            'todas_categorias': CategoriaTarefa.objects.filter(ativo=True).order_by('nome'),
        }, status=400)
    data_inicio = periodo_form.cleaned_data.get('data_inicio')
    data_fim = periodo_form.cleaned_data.get('data_fim')

    titulo_relatorio = "Relatório Institucional de Produtividade"
    subtitulo_relatorio = "Sistema de Gestão de Produtividade da Gerência - SGPG"
    
    if usuario_filtro:
        titulo_relatorio = f"Relatório de Produtividade - {usuario_filtro.get_full_name() or usuario_filtro.username}"
        subtitulo_relatorio = f"Matrícula: {usuario_filtro.matricula} | Núcleo: {usuario_filtro.nucleo.sigla}"
    elif nucleo_filtro:
        titulo_relatorio = f"Relatório de Produtividade - {nucleo_filtro.nome}"

    if categoria_filtro:
        subtitulo_relatorio += f" | Categoria: {categoria_filtro.nome}"

    resumo_global = service.calcular_metricas_gerais(
        periodo, nucleo=nucleo_filtro, usuario=usuario_filtro, categoria=categoria_filtro,
        data_inicio=data_inicio, data_fim=data_fim
    )

    dados_nucleos = []
    
    lista_nucleos = []
    
    # O Agente não vê dados comparativos de núcleo, salvo se tiver acesso total
    if has_full_access or request.user.papel != 'AGENTE':
        if usuario_filtro and usuario_filtro.nucleo:
            # Se filtrei por usuário (e não sou agente restrito), mostra o núcleo dele para contexto
            lista_nucleos = [usuario_filtro.nucleo]
        elif nucleo_filtro:
            lista_nucleos = [nucleo_filtro]
        elif service.pode_ver_todos_nucleos() or has_full_access:
            lista_nucleos = Nucleo.objects.filter(ativo=True).order_by('nome')
        elif request.user.papel == 'CHEFE_NUCLEO':
            lista_nucleos = [request.user.nucleo]

    for n in lista_nucleos:
        metrics = service.calcular_metricas_gerais(
            periodo, nucleo=n, usuario=None, # Métrica do núcleo inteiro (comparativo)
            categoria=categoria_filtro,
            data_inicio=data_inicio, data_fim=data_fim
        )
        metrics['nucleo_nome'] = n.nome
        metrics['nucleo_sigla'] = n.sigla
        dados_nucleos.append(metrics)
        
    if usuario_filtro:
        resumo_label = "Resumo Individual"
    elif nucleo_filtro:
        resumo_label = f"Resumo do Núcleo ({nucleo_filtro.sigla})"
    else:
        resumo_label = "Visão Global da Gerência"
    
    todas_categorias = list(
        CategoriaTarefa.objects.filter(ativo=True).order_by('nome')
    )
    
    dados_agentes = []
    
    # O filtro por usuário tem prioridade (relatório individual)
    if usuario_filtro:
        metrics = service.calcular_metricas_gerais(
             periodo, nucleo=None, usuario=usuario_filtro, categoria=categoria_filtro,
             data_inicio=data_inicio, data_fim=data_fim
        )
        
        dist_cat = service.calcular_distribuicao_por_categoria(
            periodo, nucleo=None, usuario=usuario_filtro, categoria=categoria_filtro,
            data_inicio=data_inicio, data_fim=data_fim
        )
        contagens_categorias, categorias_com_movimento = (
            _montar_detalhamento_categorias(todas_categorias, dist_cat)
        )
        
        metrics['agente_nome'] = usuario_filtro.get_full_name() or usuario_filtro.matricula
        metrics['agente_matricula'] = usuario_filtro.matricula
        metrics['agente_foto'] = usuario_filtro.get_foto_url()
        metrics['contagens_categorias'] = contagens_categorias
        metrics['categorias_com_movimento'] = categorias_com_movimento
        dados_agentes.append(metrics)
        
    # Depois, equipe do núcleo (filtro ou chefia) ou visão geral do administrador
    elif nucleo_filtro or request.user.papel == 'CHEFE_NUCLEO' or has_full_access:
        if nucleo_filtro:
             agentes = User.objects.filter(nucleo=nucleo_filtro, ativo=True, is_superuser=False).order_by('matricula')
             target_nucleo_metric = nucleo_filtro
        elif request.user.papel == 'CHEFE_NUCLEO' and not has_full_access:
             agentes = User.objects.filter(nucleo=request.user.nucleo, ativo=True, is_superuser=False).order_by('matricula')
             target_nucleo_metric = request.user.nucleo
        else:
             agentes = User.objects.filter(ativo=True, is_superuser=False).order_by('nucleo__sigla', 'matricula')
             target_nucleo_metric = None # Sem núcleo específico para contexto global
             
        for agente in agentes:
            # Com núcleo None, considera todas as tarefas do agente
            
            metrics = service.calcular_metricas_gerais(
                periodo, nucleo=target_nucleo_metric, usuario=agente, categoria=categoria_filtro,
                data_inicio=data_inicio, data_fim=data_fim
            )
            
            dist_cat = service.calcular_distribuicao_por_categoria(
                periodo, nucleo=target_nucleo_metric, usuario=agente, categoria=categoria_filtro,
                data_inicio=data_inicio, data_fim=data_fim
            )
            contagens_categorias, categorias_com_movimento = (
                _montar_detalhamento_categorias(todas_categorias, dist_cat)
            )
            
            metrics['agente_nome'] = agente.get_full_name() or agente.matricula
            metrics['agente_matricula'] = agente.matricula
            metrics['agente_foto'] = agente.get_foto_url()
            metrics['contagens_categorias'] = contagens_categorias
            metrics['categorias_com_movimento'] = categorias_com_movimento
            
            dados_agentes.append(metrics)

    _ordenar_dados_agentes(dados_agentes)

    dist_categorias = service.calcular_distribuicao_por_categoria(
        periodo, nucleo=nucleo_filtro, usuario=usuario_filtro, categoria=categoria_filtro,
        data_inicio=data_inicio, data_fim=data_fim
    )
    
    total_cat = sum(item['total'] for item in dist_categorias)
    for cat in dist_categorias:
        cat['percentual'] = (cat['total'] / total_cat * 100) if total_cat > 0 else 0

    periodo_data_inicio, periodo_data_fim = service.get_periodo_datas(
        periodo,
        data_inicio=data_inicio,
        data_fim=data_fim,
    )
    periodo_label = _formatar_periodo_relatorio(
        periodo,
        periodo_data_inicio,
        periodo_data_fim,
    )

    context = {
        'resumo_global': resumo_global,
        'dados_nucleos': dados_nucleos,
        'dados_agentes': dados_agentes,
        'dist_categorias': dist_categorias,
        
        'nucleo_filtro': nucleo_filtro,
        'usuario_filtro': usuario_filtro,
        'categoria_filtro': categoria_filtro,
        'periodo': periodo,
        'periodo_label': periodo_label,
        'data_inicio': data_inicio.isoformat() if data_inicio else '',
        'data_fim': data_fim.isoformat() if data_fim else '',
        'periodo_choices': PeriodoAnalise.CHOICES,
        'resumo_label': resumo_label,
        'titulo_relatorio': titulo_relatorio,
        'subtitulo_relatorio': subtitulo_relatorio,
        
        'todas_categorias': todas_categorias,
        
        'filter_nucleos': filter_nucleos,
        'filter_usuarios': filter_usuarios,
        
        'data_extracao': timezone.now(),
    }

    if request.GET.get('formato') == 'pdf':
        from .pdf_reports import gerar_pdf_relatorio_produtividade

        return gerar_pdf_relatorio_produtividade(context)

    return render(request, "tarefas/relatorio_produtividade.html", context)
