"""
View do painel de auditoria — acesso restrito a administradores do sistema.
"""
import json
import logging
from datetime import datetime, timedelta

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import render
from django.utils import timezone

from .models import RegistroAuditoria, AcaoAuditoria, ModuloAuditoria
from analytics.constants import PeriodoAnalise
from analytics.services import AnalyticsService
from accounts.models import User
from organizacao.models import Nucleo

logger = logging.getLogger("auditoria")

PAGE_SIZE = 15

@login_required
def auditoria_list(request):
    """
    Listagem dos registros de auditoria.
    Restrito a usuários com is_system_admin ou is_superuser.
    """
    user = request.user
    if not (getattr(user, "is_system_admin", False) or user.is_superuser):
        return HttpResponseForbidden("Acesso restrito a administradores do sistema.")

    qs = RegistroAuditoria.objects.all().select_related("usuario")

    # Filtros
    busca = request.GET.get("q", "").strip()
    modulo_filtro = request.GET.get("modulo", "")
    acao_filtro = request.GET.get("acao", "")
    usuario_filtro = request.GET.get("usuario", "")
    nucleo_filtro = request.GET.get("nucleo", "")
    periodo = request.GET.get("periodo", PeriodoAnalise.ULTIMOS_30_DIAS)
    data_inicio_raw = request.GET.get("data_inicio", "")
    data_fim_raw = request.GET.get("data_fim", "")

    periodos_validos = [valor for valor, _ in PeriodoAnalise.CHOICES]
    if periodo not in periodos_validos:
        periodo = PeriodoAnalise.ULTIMOS_30_DIAS

    service = AnalyticsService(request.user)
    try:
        data_inicio_parsed = timezone.datetime.strptime(data_inicio_raw, "%Y-%m-%d").date() if data_inicio_raw else None
        data_fim_parsed = timezone.datetime.strptime(data_fim_raw, "%Y-%m-%d").date() if data_fim_raw else None
    except ValueError:
        data_inicio_parsed = None
        data_fim_parsed = None

    data_inicio, data_fim = service.get_periodo_datas(
        periodo,
        data_inicio=data_inicio_parsed,
        data_fim=data_fim_parsed,
    )

    if busca:
        qs = qs.filter(
            Q(descricao__icontains=busca) |
            Q(usuario_texto__icontains=busca) |
            Q(ip__icontains=busca) |
            Q(objeto_repr__icontains=busca)
        )
    if modulo_filtro:
        qs = qs.filter(modulo=modulo_filtro)
    if acao_filtro:
        qs = qs.filter(acao=acao_filtro)
    if usuario_filtro:
        qs = qs.filter(usuario_id=usuario_filtro)
    if nucleo_filtro:
        qs = qs.filter(usuario__nucleo_id=nucleo_filtro)
        
    if data_inicio and data_fim:
        inicio_dt = timezone.make_aware(
            timezone.datetime.combine(data_inicio, timezone.datetime.min.time())
        )
        fim_dt = timezone.make_aware(
            timezone.datetime.combine(data_fim + timedelta(days=1), timezone.datetime.min.time())
        )
        qs = qs.filter(data_hora__gte=inicio_dt, data_hora__lt=fim_dt)

    # Ordenação
    sort_param = request.GET.get("sort", "data_hora")
    direction = request.GET.get("direction", "desc")
    
    valid_sorts = {
        "data_hora": "data_hora",
        "usuario": "usuario_texto",
        "acao": "acao",
        "modulo": "modulo",
    }
    
    if sort_param not in valid_sorts:
        sort_param = "data_hora"
        direction = "desc"
        
    sort_field = valid_sorts[sort_param]
    sort_expr = f"-{sort_field}" if direction == "desc" else sort_field
    
    qs = qs.order_by(sort_expr, "-pk")

    # Paginação
    paginator  = Paginator(qs, PAGE_SIZE)
    page_num   = request.GET.get("page", 1)
    page_obj   = paginator.get_page(page_num)

    registros = list(page_obj.object_list)
    for reg in registros:
        reg.dados_extras_json = json.dumps(reg.dados_extras) if reg.dados_extras else "{}"

    context = {
        "page_obj":       page_obj,
        "registros":      registros,
        "sort_param":     sort_param,
        "direction":      direction,
        "busca":          busca,
        "modulo_filtro":  modulo_filtro,
        "acao_filtro":    acao_filtro,
        "usuario_filtro": usuario_filtro,
        "nucleo_filtro":  nucleo_filtro,
        "periodo":        periodo,
        "data_inicio":    data_inicio_raw,
        "data_fim":       data_fim_raw,
        "modulo_choices": ModuloAuditoria.choices,
        "acao_choices":   AcaoAuditoria.choices,
        "periodo_choices": PeriodoAnalise.CHOICES,
        "usuarios":       sorted(User.objects.filter(is_superuser=False), key=lambda u: (u.get_full_name() or u.matricula).upper()),
        "nucleos":        Nucleo.objects.filter(ativo=True).order_by('sigla'),
    }
    return render(request, "auditoria/auditoria_list.html", context)
