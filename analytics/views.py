"""
Views para Analytics
"""

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.contrib import messages
from django.http import HttpResponse
from datetime import datetime

from accounts.models import User
from organizacao.models import Nucleo
from .services import AnalyticsService
from .constants import PeriodoAnalise
from . import permissions
from django.http import JsonResponse
from auditoria.models import AcaoAuditoria
from auditoria.utils import registrar_acao


def enriquecer_ranking_usuarios(ranking_data):
    """Acrescenta aos itens do ranking o nome completo, a inicial e a foto do usuário."""
    for item in ranking_data:
        try:
            user = User.objects.get(id=item['responsavel__id'])
            item['responsavel__nome_completo'] = user.get_full_name() or user.matricula
            item['responsavel__inicial'] = (user.get_full_name() or user.matricula)[0].upper()
            item['responsavel__foto_url'] = user.get_foto_url()
            item['responsavel__username'] = user.username
        except (User.DoesNotExist, KeyError):
            item['responsavel__nome_completo'] = item.get('responsavel__matricula', 'Desconhecido')
            item['responsavel__inicial'] = '?'
            item['responsavel__foto_url'] = None
            item['responsavel__username'] = item.get('responsavel__matricula', '')
    
    return ranking_data


def enriquecer_carga_trabalho(carga_data):
    """
    Enriquece dados de carga de trabalho com nomes completos e fotos.
    """
    for item in carga_data:
        try:
            user = User.objects.get(id=item['responsavel__id'])
            item['responsavel__nome_completo'] = user.get_full_name() or user.matricula
            item['responsavel__inicial'] = (user.get_full_name() or user.matricula)[0].upper()
            item['responsavel__foto_url'] = user.get_foto_url()
        except (User.DoesNotExist, KeyError):
            item['responsavel__nome_completo'] = item.get('responsavel__matricula', 'Desconhecido')
            item['responsavel__inicial'] = '?'
            item['responsavel__foto_url'] = None
    
    return carga_data



@login_required
def dashboard_principal(request):
    """
    Dashboard principal - personalizado por papel do usuário.
    
    - Gerente/Adjunto/Admin: visão geral de todos os núcleos
    - Chefe: visão do seu núcleo
    - Agente: visão pessoal
    """
    service = AnalyticsService(request.user)
    
    periodo = request.GET.get('periodo', PeriodoAnalise.ESTE_MES)
    data_inicio = request.GET.get('data_inicio')
    data_fim = request.GET.get('data_fim')
    
    if periodo == PeriodoAnalise.PERSONALIZADO and data_inicio and data_fim:
        try:
            data_inicio = datetime.strptime(data_inicio, '%Y-%m-%d').date()
            data_fim = datetime.strptime(data_fim, '%Y-%m-%d').date()
        except ValueError:
            data_inicio = None
            data_fim = None
    else:
        data_inicio = None
        data_fim = None
    
    if service.pode_ver_todos_nucleos():
        # Dashboard geral - todos os núcleos
        metricas = service.calcular_metricas_gerais(periodo, data_inicio=data_inicio, data_fim=data_fim)
        distribuicao_categorias = service.calcular_distribuicao_por_categoria(periodo, data_inicio=data_inicio, data_fim=data_fim)
        distribuicao_status = service.calcular_distribuicao_por_status(periodo, data_inicio=data_inicio, data_fim=data_fim)
        ranking_nucleos = service.calcular_ranking_nucleos(periodo)
        ranking_usuarios = service.calcular_ranking_usuarios(periodo, limite=10)
        ranking_usuarios = enriquecer_ranking_usuarios(ranking_usuarios)
        
        template = 'analytics/dashboard_geral.html'
        context = {
            'metricas': metricas,
            'distribuicao_categorias': distribuicao_categorias,
            'distribuicao_status': distribuicao_status,
            'ranking_nucleos': ranking_nucleos,
            'ranking_usuarios': ranking_usuarios,
            'periodo': periodo,
            'periodo_choices': PeriodoAnalise.CHOICES,
            'escopo': 'geral',
        }
    
    elif request.user.papel == 'CHEFE_NUCLEO':
        # Dashboard do núcleo
        nucleo = request.user.nucleo
        
        if not nucleo:
            messages.error(request, 'Você não está associado a nenhum núcleo.')
            return redirect('home')
        
        metricas = service.calcular_metricas_gerais(periodo, nucleo=nucleo, data_inicio=data_inicio, data_fim=data_fim)
        distribuicao_categorias = service.calcular_distribuicao_por_categoria(periodo, nucleo=nucleo, data_inicio=data_inicio, data_fim=data_fim)
        distribuicao_status = service.calcular_distribuicao_por_status(periodo, nucleo=nucleo, data_inicio=data_inicio, data_fim=data_fim)
        ranking_usuarios = service.calcular_ranking_usuarios(periodo, nucleo=nucleo)
        ranking_usuarios = enriquecer_ranking_usuarios(ranking_usuarios)
        carga_trabalho = service.calcular_carga_trabalho_nucleo(nucleo)
        carga_trabalho = enriquecer_carga_trabalho(carga_trabalho)
        
        template = 'analytics/dashboard_nucleo.html'
        context = {
            'nucleo': nucleo,
            'metricas': metricas,
            'distribuicao_categorias': distribuicao_categorias,
            'distribuicao_status': distribuicao_status,
            'ranking_usuarios': ranking_usuarios,
            'carga_trabalho': carga_trabalho,
            'periodo': periodo,
            'periodo_choices': PeriodoAnalise.CHOICES,
            'escopo': 'nucleo',
        }
    
    else:  # AGENTE
        # Dashboard pessoal
        metricas = service.calcular_metricas_gerais(periodo, usuario=request.user, data_inicio=data_inicio, data_fim=data_fim)
        distribuicao_categorias = service.calcular_distribuicao_por_categoria(periodo, usuario=request.user, data_inicio=data_inicio, data_fim=data_fim)
        distribuicao_status = service.calcular_distribuicao_por_status(periodo, usuario=request.user, data_inicio=data_inicio, data_fim=data_fim)
        
        tarefas_ativas = service.get_tarefas_base(usuario=request.user).filter(
            status__in=['NOVA', 'EM_ANDAMENTO']
        ).select_related('categoria', 'nucleo', 'responsavel').order_by('prazo')[:5]
        
        template = 'analytics/dashboard_pessoal.html'
        context = {
            'metricas': metricas,
            'distribuicao_categorias': distribuicao_categorias,
            'distribuicao_status': distribuicao_status,
            'tarefas_ativas': tarefas_ativas,
            'periodo': periodo,
            'periodo_choices': PeriodoAnalise.CHOICES,
            'escopo': 'pessoal',
        }
    
    query_params = {k: v for k, v in request.GET.items() if v.strip()}
    escopo_desc = context.get('escopo', 'geral')
    if escopo_desc == 'nucleo':
        escopo_desc = f"núcleo: {context.get('nucleo')}"
    elif escopo_desc == 'pessoal':
        escopo_desc = f"pessoal ({request.user.get_full_name() or request.user.matricula})"

    if query_params:
        registrar_acao(request, AcaoAuditoria.CONSULTA, 'analytics',
            f'Pesquisou no analytics ({escopo_desc}) — Filtros: {query_params}',
            dados_extras={'filtros': query_params, 'escopo': escopo_desc})
    else:
        registrar_acao(request, AcaoAuditoria.ACESSO, 'analytics',
            f'Acessou o analytics ({escopo_desc})',
            dados_extras={'escopo': escopo_desc})

    return render(request, template, context)


@login_required
def dashboard_nucleo_detalhado(request, nucleo_id):
    """
    Subdashboard detalhado de um núcleo específico.
    
    Acesso:
    - Gerente/Adjunto/Admin: todos os núcleos
    - Chefe: apenas seu núcleo
    - Agente: bloqueado
    """
    nucleo = get_object_or_404(Nucleo, pk=nucleo_id)
    service = AnalyticsService(request.user)
    
    if not service.pode_ver_nucleo(nucleo):
        raise PermissionDenied(
            "Você não tem permissão para visualizar dados deste núcleo."
        )
    
    periodo = request.GET.get('periodo', PeriodoAnalise.ESTE_MES)
    
    metricas = service.calcular_metricas_gerais(periodo, nucleo=nucleo)
    
    dist_categorias = service.calcular_distribuicao_por_categoria(periodo, nucleo=nucleo)
    dist_status = service.calcular_distribuicao_por_status(periodo, nucleo=nucleo)
    
    ranking_usuarios = service.calcular_ranking_usuarios(periodo, nucleo=nucleo)
    ranking_usuarios = enriquecer_ranking_usuarios(ranking_usuarios)
    carga_trabalho = service.calcular_carga_trabalho_nucleo(nucleo)
    carga_trabalho = enriquecer_carga_trabalho(carga_trabalho)
    evolucao = service.calcular_evolucao_temporal(periodo, nucleo=nucleo)
    
    membros = User.objects.filter(nucleo=nucleo, ativo=True, is_superuser=False).select_related('nucleo')
    
    context = {
        'nucleo': nucleo,
        'metricas': metricas,
        'distribuicao_categorias': dist_categorias,
        'distribuicao_status': dist_status,
        'ranking_usuarios': ranking_usuarios,
        'carga_trabalho': carga_trabalho,
        'evolucao_temporal': evolucao,
        'membros': membros,
        'periodo': periodo,
        'periodo_choices': PeriodoAnalise.CHOICES,
    }
    
    query_params = {k: v for k, v in request.GET.items() if v.strip()}
    if query_params:
        registrar_acao(request, AcaoAuditoria.CONSULTA, 'analytics',
            f'Pesquisou no dashboard do núcleo: {nucleo.nome} — Filtros: {query_params}',
            objeto=nucleo, dados_extras={'filtros': query_params})
    else:
        registrar_acao(request, AcaoAuditoria.ACESSO, 'analytics',
            f'Acessou dashboard do núcleo: {nucleo.nome}',
            objeto=nucleo)

    return render(request, 'analytics/dashboard_nucleo_detalhado.html', context)


@login_required
def dashboard_usuario_detalhado(request, usuario_id):
    """
    Subdashboard detalhado de um usuário específico.
    
    Acesso:
    - Gerente/Adjunto/Admin: todos os usuários
    - Chefe: usuários do seu núcleo
    - Agente: apenas próprio OU com permissão especial
    """
    usuario_alvo = get_object_or_404(User, pk=usuario_id)
    service = AnalyticsService(request.user)
    
    if not service.pode_ver_usuario(usuario_alvo):
        raise PermissionDenied(
            "Você não tem permissão para visualizar dados deste usuário."
        )
    
    periodo = request.GET.get('periodo', PeriodoAnalise.ESTE_MES)
    
    metricas = service.calcular_metricas_gerais(periodo, usuario=usuario_alvo)
    
    dist_categorias = service.calcular_distribuicao_por_categoria(periodo, usuario=usuario_alvo)
    dist_status = service.calcular_distribuicao_por_status(periodo, usuario=usuario_alvo)
    
    evolucao = service.calcular_evolucao_temporal(periodo, usuario=usuario_alvo)
    
    tarefas_ativas = service.get_tarefas_base(usuario=usuario_alvo).filter(
        status__in=['NOVA', 'EM_ANDAMENTO']
    ).select_related('categoria', 'nucleo', 'responsavel').order_by('prazo')[:10]
    
    tarefas_recentes = service.get_tarefas_base(usuario=usuario_alvo).filter(
        status='CONCLUIDA'
    ).select_related('categoria', 'nucleo').order_by('-data_conclusao')[:10]
    
    context = {
        'usuario_alvo': usuario_alvo,
        'metricas': metricas,
        'distribuicao_categorias': dist_categorias,
        'distribuicao_status': dist_status,
        'evolucao_temporal': evolucao,
        'tarefas_ativas': tarefas_ativas,
        'tarefas_recentes': tarefas_recentes,
        'periodo': periodo,
        'periodo_choices': PeriodoAnalise.CHOICES,
    }
    
    query_params = {k: v for k, v in request.GET.items() if v.strip()}
    nome_alvo = usuario_alvo.get_full_name() or usuario_alvo.matricula
    if query_params:
        registrar_acao(request, AcaoAuditoria.CONSULTA, 'analytics',
            f'Pesquisou no dashboard do usuário: {nome_alvo} — Filtros: {query_params}',
            objeto=usuario_alvo, dados_extras={'filtros': query_params})
    else:
        registrar_acao(request, AcaoAuditoria.ACESSO, 'analytics',
            f'Acessou dashboard do usuário: {nome_alvo}',
            objeto=usuario_alvo)

    return render(request, 'analytics/dashboard_usuario_detalhado.html', context)


@login_required
def dashboard_categoria_analise(request):
    """
    Análise cruzada: Categoria x Núcleo
    
    Permite explorar produtividade por categoria em diferentes dimensões.
    """
    service = AnalyticsService(request.user)
    
    if not permissions.pode_ver_analise_categorias(request.user):
        raise PermissionDenied(
            "Apenas Gerentes e Administradores podem acessar análise por categorias."
        )
    
    periodo = request.GET.get('periodo', PeriodoAnalise.ESTE_MES)
    categoria_id = request.GET.get('categoria')
    nucleo_id = request.GET.get('nucleo')
    
    from categorias.models import CategoriaTarefa
    from tarefas.models import Tarefa
    
    categorias = CategoriaTarefa.objects.filter(ativo=True)
    nucleos = Nucleo.objects.filter(ativo=True)
    
    # Matriz categoria x núcleo
    matriz = []
    
    for cat in categorias:
        linha = {'categoria': cat, 'nucleos': []}
        for nuc in nucleos:
            tarefas_count = Tarefa.objects.filter(
                categoria=cat,
                nucleo=nuc
            ).count()
            
            tarefas_concluidas = Tarefa.objects.filter(
                categoria=cat,
                nucleo=nuc,
                status='CONCLUIDA'
            ).count()
            
            linha['nucleos'].append({
                'nucleo': nuc,
                'total': tarefas_count,
                'concluidas': tarefas_concluidas
            })
        matriz.append(linha)
    
    context = {
        'periodo': periodo,
        'periodo_choices': PeriodoAnalise.CHOICES,
        'matriz_categoria_nucleo': matriz,
        'categorias': categorias,
        'nucleos': nucleos,
    }
    
    query_params = {k: v for k, v in request.GET.items() if v.strip()}
    if query_params:
        registrar_acao(request, AcaoAuditoria.CONSULTA, 'analytics',
            f'Pesquisou análise de categorias — Filtros: {query_params}',
            dados_extras={'filtros': query_params})
    else:
        registrar_acao(request, AcaoAuditoria.ACESSO, 'analytics',
            'Acessou análise de categorias')

    return render(request, 'analytics/dashboard_categoria_analise.html', context)


@login_required
def dashboard_comparativo(request):
    """Compara o desempenho entre núcleos ou entre usuários."""
    service = AnalyticsService(request.user)
    
    tipo = request.GET.get('tipo', 'nucleos')  # nucleos ou usuarios
    periodo = request.GET.get('periodo', PeriodoAnalise.ESTE_MES)
    
    # Dados compartilhados para ambos os tipos
    data_inicio = request.GET.get('data_inicio')
    data_fim = request.GET.get('data_fim')
    
    if periodo == PeriodoAnalise.PERSONALIZADO and data_inicio and data_fim:
        try:
            data_inicio = datetime.strptime(data_inicio, '%Y-%m-%d').date()
            data_fim = datetime.strptime(data_fim, '%Y-%m-%d').date()
        except ValueError:
            data_inicio = None
            data_fim = None
    else:
        data_inicio = None
        data_fim = None
    
    if tipo == 'nucleos':
        if not service.pode_ver_todos_nucleos():
            raise PermissionDenied("Sem permissão para comparar núcleos.")
        
        ranking = service.calcular_ranking_nucleos(periodo)
        
        metricas = service.calcular_metricas_gerais(
            periodo, data_inicio=data_inicio, data_fim=data_fim
        )
        distribuicao_status = service.calcular_distribuicao_por_status(
            periodo, data_inicio=data_inicio, data_fim=data_fim
        )
        distribuicao_categorias = service.calcular_distribuicao_por_categoria(
            periodo, data_inicio=data_inicio, data_fim=data_fim
        )
        evolucao = service.calcular_evolucao_temporal(periodo)
        
        context = {
            'tipo': 'nucleos',
            'ranking': ranking,
            'metricas': metricas,
            'distribuicao_status': distribuicao_status,
            'distribuicao_categorias': distribuicao_categorias,
            'evolucao': evolucao,
            'periodo': periodo,
            'periodo_choices': PeriodoAnalise.CHOICES,
        }
    
    else:  # usuarios
        nucleo_id = request.GET.get('nucleo')
        nucleo = None
        
        if nucleo_id:
            nucleo = get_object_or_404(Nucleo, pk=nucleo_id)
            if not service.pode_ver_nucleo(nucleo):
                raise PermissionDenied("Sem permissão para este núcleo.")
        
        elif request.user.papel == 'CHEFE_NUCLEO' and not service.pode_ver_todos_nucleos():
            nucleo = request.user.nucleo

        ranking = service.calcular_ranking_usuarios(periodo, nucleo=nucleo, limite=20)
        ranking = enriquecer_ranking_usuarios(ranking)
        
        # Métricas consolidadas (escopo do núcleo ou geral)
        metricas = service.calcular_metricas_gerais(
            periodo, nucleo=nucleo, data_inicio=data_inicio, data_fim=data_fim
        )
        distribuicao_status = service.calcular_distribuicao_por_status(
            periodo, nucleo=nucleo, data_inicio=data_inicio, data_fim=data_fim
        )
        distribuicao_categorias = service.calcular_distribuicao_por_categoria(
            periodo, nucleo=nucleo, data_inicio=data_inicio, data_fim=data_fim
        )
        evolucao = service.calcular_evolucao_temporal(periodo, nucleo=nucleo)
        
        if service.pode_ver_todos_nucleos():
            nucleos_disponiveis = Nucleo.objects.filter(ativo=True)
        else:
            nucleos_disponiveis = Nucleo.objects.filter(id=request.user.nucleo.id) if request.user.nucleo else []
        
        context = {
            'tipo': 'usuarios',
            'ranking': ranking,
            'nucleo': nucleo,
            'nucleos_disponiveis': nucleos_disponiveis,
            'metricas': metricas,
            'distribuicao_status': distribuicao_status,
            'distribuicao_categorias': distribuicao_categorias,
            'evolucao': evolucao,
            'periodo': periodo,
            'periodo_choices': PeriodoAnalise.CHOICES,
        }
    
    query_params = {k: v for k, v in request.GET.items() if v.strip()}
    tipo_desc = 'núcleos' if tipo == 'nucleos' else 'usuários'
    nucleo_desc = f" — Núcleo: {context.get('nucleo')}" if context.get('nucleo') else ''
    if query_params:
        registrar_acao(request, AcaoAuditoria.CONSULTA, 'analytics',
            f'Pesquisou no comparativo de {tipo_desc}{nucleo_desc} — Filtros: {query_params}',
            dados_extras={'filtros': query_params, 'tipo': tipo_desc})
    else:
        registrar_acao(request, AcaoAuditoria.ACESSO, 'analytics',
            f'Acessou comparativo de {tipo_desc}{nucleo_desc}',
            dados_extras={'tipo': tipo_desc})

    return render(request, 'analytics/dashboard_comparativo.html', context)


@login_required
def exportar_relatorio(request):
    """Exporta resumo e tarefas no mesmo escopo de permissão dos dashboards."""
    from django.http import HttpResponseBadRequest
    from .reports import RelatorioGenerator

    tipo = request.GET.get('tipo')
    periodo = request.GET.get('periodo', PeriodoAnalise.ESTE_MES)
    if request.GET.get('formato', 'csv') != 'csv' or tipo not in ('geral', 'nucleo', 'usuario'):
        return HttpResponseBadRequest('Tipo ou formato de relatório inválido.')
    if periodo not in dict(PeriodoAnalise.CHOICES):
        return HttpResponseBadRequest('Período inválido.')
    service = AnalyticsService(request.user)
    nucleo = usuario = None
    titulo = 'Relatório Geral de Produtividade'
    if tipo == 'geral':
        if not service.pode_ver_todos_nucleos():
            raise PermissionDenied('Sem permissão para relatório geral.')
    else:
        chave = 'nucleo_id' if tipo == 'nucleo' else 'usuario_id'
        identificador = request.GET.get(chave, '')
        if not identificador.isdecimal():
            return HttpResponseBadRequest('Identificador inválido.')
        if tipo == 'nucleo':
            nucleo = get_object_or_404(Nucleo, pk=identificador)
            if not service.pode_ver_nucleo(nucleo):
                raise PermissionDenied('Sem permissão para este núcleo.')
            titulo = f'Relatório de Produtividade - {nucleo.nome}'
        else:
            usuario = get_object_or_404(User, pk=identificador)
            if not service.pode_ver_usuario(usuario):
                raise PermissionDenied('Sem permissão para este usuário.')
            titulo = f'Relatório de Produtividade - {usuario.get_full_name()}'
    inicio = fim = None
    if periodo == PeriodoAnalise.PERSONALIZADO:
        try:
            inicio = datetime.strptime(request.GET.get('data_inicio', ''), '%Y-%m-%d').date()
            fim = datetime.strptime(request.GET.get('data_fim', ''), '%Y-%m-%d').date()
        except ValueError:
            return HttpResponseBadRequest('Informe datas inicial e final válidas.')
        if inicio > fim:
            return HttpResponseBadRequest('A data inicial deve ser anterior à final.')
    inicio, fim = service.get_periodo_datas(periodo, inicio, fim)
    metricas = service.calcular_metricas_gerais(
        periodo, nucleo=nucleo, usuario=usuario, data_inicio=inicio, data_fim=fim)
    tarefas = service.get_tarefas_base(nucleo=nucleo, usuario=usuario, excluir_canceladas=False)
    if inicio and fim:
        tarefas = tarefas.filter(criado_em__date__range=(inicio, fim))
    tarefas = tarefas.select_related('nucleo', 'categoria', 'responsavel').prefetch_related('participantes').order_by('id')
    conteudo = RelatorioGenerator.gerar_csv_relatorio(
        titulo, dict(PeriodoAnalise.CHOICES)[periodo], inicio, fim, metricas, tarefas)
    response = HttpResponse(conteudo.encode('utf-8-sig'), content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="relatorio_{tipo}_{periodo}.csv"'
    return response


@login_required
def api_tarefas_por_categoria_usuario(request, usuario_id, categoria_id):
    """
    API que retorna as tarefas de um usuário em uma categoria específica.
    Respeita permissões e filtros de período.
    """
    from categorias.models import CategoriaTarefa
    
    usuario_alvo = get_object_or_404(User, pk=usuario_id)
    categoria = get_object_or_404(CategoriaTarefa, pk=categoria_id)
    service = AnalyticsService(request.user)
    
    if not service.pode_ver_usuario(usuario_alvo):
        return JsonResponse({'error': 'Sem permissão'}, status=403)
    
    periodo = request.GET.get('periodo', PeriodoAnalise.ESTE_MES)
    
    data_inicio, data_fim = service.get_periodo_datas(periodo)
    
    tarefas = service.get_tarefas_base(usuario=usuario_alvo, categoria=categoria)
    
    if data_inicio and data_fim:
        tarefas = tarefas.filter(
            criado_em__date__gte=data_inicio,
            criado_em__date__lte=data_fim
        )
    
    tarefas = tarefas.select_related(
        'categoria', 'responsavel'
    ).order_by('-criado_em')
    
    tarefas_list = []
    for t in tarefas:
        tarefas_list.append({
            'id': t.id,
            'titulo': t.titulo,
            'status': t.get_status_display(),
            'status_raw': t.status,
            'prioridade': t.get_prioridade_display(),
            'prioridade_raw': t.prioridade,
            'prazo': t.prazo.strftime('%d/%m/%Y') if t.prazo else None,
            'data_conclusao': t.data_conclusao.strftime('%d/%m/%Y %H:%M') if t.data_conclusao else None,
            'criado_em': t.criado_em.strftime('%d/%m/%Y'),
            'esta_atrasada': t.esta_atrasada(),
        })
    
    return JsonResponse({
        'categoria_nome': categoria.nome,
        'categoria_cor': categoria.cor if hasattr(categoria, 'cor') else '#3b82f6',
        'total': len(tarefas_list),
        'tarefas': tarefas_list,
    })
