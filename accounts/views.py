import logging
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from .models import User, UserRole
from .forms import UserCreateForm, UserUpdateForm

logger = logging.getLogger(__name__)


def _contagens_tarefas_por_status(tarefas):
    """Agrupa tarefas únicas por status, descartando ordenações do queryset."""
    from django.db.models import Count

    return (
        tarefas.order_by()
        .values('status')
        .annotate(count=Count('pk', distinct=True))
        .order_by('status')
    )


def login_view(request):
    """Login por matrícula e senha. Superusuários usam o login administrativo."""
    if request.user.is_authenticated:
        return redirect("home")

    error_message = None

    if request.method == "POST":
        cpf = request.POST.get('username', '').strip()
        senha = request.POST.get('password', '')
        
        if cpf and senha:
            user = authenticate(request, username=cpf, password=senha)
            
            if user is not None and not user.is_superuser:
                login(request, user)
                logger.info(f"Login bem-sucedido: {user.username} ({user.get_full_name()})")
                from auditoria.utils import registrar_acao
                from auditoria.models import AcaoAuditoria
                registrar_acao(request, AcaoAuditoria.LOGIN, 'sistema', f'Login efetuado: {user.get_full_name() or user.matricula}')
                next_url = request.GET.get('next') or request.POST.get('next') or 'home'
                return redirect(next_url)
            else:
                logger.warning(f"Tentativa de login falhou para Matrícula: {cpf}")
                error_message = "Matrícula ou senha inválidos. Verifique seus dados e tente novamente."
        else:
            error_message = "Por favor, informe o Matrícula e a senha."

    return render(request, "accounts/login.html", {
        "error_message": error_message
    })


def admin_login_view(request):
    """Login exclusivo de superusuários, com acesso ao Django Admin."""
    if request.user.is_authenticated:
        return redirect("admin:index" if request.user.is_superuser else "home")

    error_message = None

    if request.method == "POST":
        username = request.POST.get('username', '').strip()
        senha = request.POST.get('password', '')
        
        if username and senha:
            # Autentica apenas pelo ModelBackend padrão
            from django.contrib.auth.backends import ModelBackend
            backend = ModelBackend()
            user = backend.authenticate(request, username=username, password=senha)
            
            if user is not None and user.is_superuser:
                login(request, user, backend='django.contrib.auth.backends.ModelBackend')
                logger.info(f"Login administrativo bem-sucedido: {user.username}")
                from auditoria.utils import registrar_acao
                from auditoria.models import AcaoAuditoria
                registrar_acao(request, AcaoAuditoria.LOGIN, 'sistema', f'Login administrativo efetuado: {user.username}')
                return redirect('admin:index')
            elif user is not None:
                logger.warning(f"Tentativa de login administrativo por não-superuser: {username}")
                error_message = "Esta área é exclusiva para superusuários."
            else:
                logger.warning(f"Login administrativo falhou para: {username}")
                error_message = "Credenciais inválidas."
        else:
            error_message = "Por favor, informe o username e a senha."

    return render(request, "accounts/admin_login.html", {
        "error_message": error_message
    })





def logout_view(request):
    """
    View responsável por encerrar a sessão do usuário.
    """
    # Registra a auditoria antes do logout, enquanto há usuário na sessão
    if request.user.is_authenticated:
        from auditoria.utils import registrar_acao
        from auditoria.models import AcaoAuditoria
        registrar_acao(request, AcaoAuditoria.LOGOUT, 'sistema', f'Logout efetuado: {request.user.get_full_name() or request.user.matricula}')
    logout(request)
    return redirect("login")


@login_required(login_url="login")
def home_view(request):
    """Página inicial com indicadores e gráficos."""
    context = {}
    
    try:
        from tarefas.models import Tarefa, StatusTarefa, PrioridadeTarefa
        from tarefas.views import get_tarefas_permitidas
        from django.db.models import Count, Q
        from django.utils import timezone
        import json
        from django.core.serializers.json import DjangoJSONEncoder
        
        user = request.user
        
        # Base limitada às tarefas que o usuário pode ver
        tarefas = get_tarefas_permitidas(user)
        
        # Persiste como ATRASADA as tarefas NOVA ou EM_ANDAMENTO com prazo vencido
        hoje = timezone.now().date()
        Tarefa.objects.filter(
            status__in=[StatusTarefa.NOVA, StatusTarefa.EM_ANDAMENTO],
            prazo__lt=hoje
        ).update(status=StatusTarefa.ATRASADA)
        
        tarefas = get_tarefas_permitidas(user)
        
        # Cards superiores
        total = tarefas.count()
        
        total_novas = tarefas.filter(status=StatusTarefa.NOVA).count()
        total_em_andamento = tarefas.filter(status=StatusTarefa.EM_ANDAMENTO).count()
        total_concluidas = tarefas.filter(status=StatusTarefa.CONCLUIDA).count()
        total_atrasadas = tarefas.filter(status=StatusTarefa.ATRASADA).count()
        canceladas = tarefas.filter(status=StatusTarefa.CANCELADA).count()
        
        # A taxa de conclusão desconsidera as tarefas canceladas
        total_valido = total - canceladas
        taxa_conclusao = 0
        if total_valido > 0:
            taxa_conclusao = round((total_concluidas / total_valido * 100))
        
        from django.db.models.functions import TruncMonth
        from django.utils import timezone
        import datetime

        status_counts = _contagens_tarefas_por_status(tarefas)
        status_labels = []
        status_data = []
        status_colors = []
        
        color_map = {
            'NOVA': '#6c757d',
            'EM_ANDAMENTO': '#0dcaf0',
            'CONCLUIDA': '#198754',
            'CANCELADA': '#adb5bd',
            'ATRASADA': '#dc3545',
        }
        
        for item in status_counts:
            status_code = item['status']
            status_label = dict(StatusTarefa.choices).get(status_code, status_code)
            status_labels.append(status_label)
            status_data.append(item['count'])
            status_colors.append(color_map.get(status_code, '#cccccc'))
            
        chart_status_dict = {
            'labels': status_labels,
            'datasets': [{
                'data': status_data,
                'backgroundColor': status_colors,
                'borderWidth': 0,
            }]
        }
        
        # Últimos 6 meses
        hoje = timezone.now().date()
        meses_labels = []
        dados_criadas = []
        dados_concluidas = []
        
        for i in range(5, -1, -1):
            mes_alvo_ano = hoje.year
            mes_alvo_mes = hoje.month - i
            while mes_alvo_mes <= 0:
                mes_alvo_mes += 12
                mes_alvo_ano -= 1
            
            mes_alvo = datetime.date(mes_alvo_ano, mes_alvo_mes, 1)
            
            meses_labels.append(mes_alvo.strftime('%m/%Y'))
            
            criadas_mes = tarefas.filter(
                criado_em__year=mes_alvo.year, 
                criado_em__month=mes_alvo.month
            ).count()
            
            concluidas_mes = tarefas.filter(
                status=StatusTarefa.CONCLUIDA,
                data_conclusao__year=mes_alvo.year,
                data_conclusao__month=mes_alvo.month
            ).count()
            
            dados_criadas.append(criadas_mes)
            dados_concluidas.append(concluidas_mes)

        chart_bar_title = "Desempenho Mensal (Criação vs Conclusão)"
        chart_bar_dict = {
            'labels': meses_labels,
            'datasets': [
                {
                    'label': 'Concluídas',
                    'data': dados_concluidas,
                    'type': 'line',
                    'borderColor': '#198754',
                    'backgroundColor': 'rgba(25, 135, 84, 0.1)',
                    'borderWidth': 3,
                    'fill': True,
                    'tension': 0.4,
                    'order': 1
                },
                {
                    'label': 'Novas Tarefas',
                    'data': dados_criadas,
                    'type': 'bar',
                    'backgroundColor': '#e9ecef',
                    'borderRadius': 4,
                    'order': 2
                }
            ]
        }

        aux_labels = []
        aux_full_labels = []
        aux_data = []
        chart_aux_title = "Principais Categorias"
        
        cat_counts = tarefas.values('categoria__nome').annotate(count=Count('categoria')).order_by('-count')[:5]
        for item in cat_counts:
            full_label = item['categoria__nome'] if item['categoria__nome'] else 'Outras'
            aux_full_labels.append(full_label)
            label = full_label
            if len(label) > 50:
                label = label[:50] + '...'
            aux_labels.append(label)
            aux_data.append(item['count'])

        chart_aux_dict = {
            'labels': aux_labels,
            'datasets': [{
                'label': 'Volume',
                'data': aux_data,
                'backgroundColor': '#417690',
                'borderRadius': 4
            }]
        }

        chart_status_json = json.dumps(chart_status_dict, cls=DjangoJSONEncoder)
        chart_bar_json = json.dumps(chart_bar_dict, cls=DjangoJSONEncoder)
        chart_aux_json = json.dumps(chart_aux_dict, cls=DjangoJSONEncoder)
        aux_full_labels_json = json.dumps(aux_full_labels, cls=DjangoJSONEncoder)

        # Quantidade de itens das listas conforme o nível de acesso
        limit = 5  # Padrão para Agentes
        if user.is_superuser or user.is_system_admin or user.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO]:
            limit = 15
        elif user.papel == UserRole.CHEFE_NUCLEO:
            limit = 10

        ultimas_tarefas = tarefas.select_related(
            'categoria', 'nucleo', 'responsavel'
        ).order_by('-criado_em')[:limit]
        
        atrasadas_lista = tarefas.filter(status=StatusTarefa.ATRASADA).select_related(
            'categoria', 'nucleo', 'responsavel'
        ).order_by('prazo')[:limit]
        
        concluidas_lista = tarefas.filter(status=StatusTarefa.CONCLUIDA).select_related(
            'categoria', 'nucleo', 'responsavel'
        ).order_by('-data_conclusao')[:limit]

        from organizacao.models import Nucleo
        tarefas_por_nucleo = []
        for nucleo_obj in Nucleo.objects.all().order_by('nome'):
            tarefas_nucleo = tarefas.filter(nucleo=nucleo_obj)
            total_n = tarefas_nucleo.count()
            if total_n == 0:
                continue
            atrasadas_n = tarefas_nucleo.filter(
                Q(status=StatusTarefa.ATRASADA) | 
                Q(status__in=[StatusTarefa.NOVA, StatusTarefa.EM_ANDAMENTO], prazo__lt=hoje)
            ).count()
            
            concluidas_n = tarefas_nucleo.filter(status=StatusTarefa.CONCLUIDA).count()
            
            ativas_n = tarefas_nucleo.exclude(
                status__in=[StatusTarefa.CONCLUIDA, StatusTarefa.CANCELADA]
            ).count()
            tarefas_por_nucleo.append({
                'nucleo': nucleo_obj,
                'total': total_n,
                'ativas': ativas_n,
                'atrasadas': atrasadas_n,
                'concluidas': concluidas_n,
            })

        # Variação de produtividade mensal
        hoje_d = timezone.now().date()

        def mes_counts(ano, mes):
            """Retorna (novas, em_andamento, concluidas, atrasadas) baseadas nos eventos do mês."""
            novas_ = tarefas.filter(criado_em__year=ano, criado_em__month=mes).count()
            
            and_ = tarefas.filter(
                data_inicio_real__year=ano, 
                data_inicio_real__month=mes
            ).exclude(status=StatusTarefa.CANCELADA).count()
            
            conc_ = tarefas.filter(
                status=StatusTarefa.CONCLUIDA,
                data_conclusao__year=ano,
                data_conclusao__month=mes
            ).count()
            
            # Atrasadas: prazo no mês e ainda em atraso
            atr_ = tarefas.filter(
                status=StatusTarefa.ATRASADA,
                prazo__year=ano,
                prazo__month=mes
            ).count()
            
            return novas_, and_, conc_, atr_

        curr_cr, curr_and, curr_co, curr_at = mes_counts(hoje_d.year, hoje_d.month)

        prev_mes = hoje_d.month - 1 if hoje_d.month > 1 else 12
        prev_ano = hoje_d.year if hoje_d.month > 1 else hoje_d.year - 1
        prev_cr, prev_and, prev_co, prev_at = mes_counts(prev_ano, prev_mes)

        def variacao(atual, anterior):
            if anterior <= 0:
                return 100 if atual > 0 else 0, 'up'
            diff = atual - anterior
            pct = round(abs(diff) / anterior * 100)
            direcao = 'up' if diff >= 0 else 'down'
            return pct, direcao

        var_no_pct, var_no_dir = variacao(curr_cr, prev_cr)
        var_and_pct, var_and_dir = variacao(curr_and, prev_and)
        var_co_pct, var_co_dir = variacao(curr_co, prev_co)
        var_at_pct, var_at_dir = variacao(curr_at, prev_at)
        
        var_cr_pct = var_no_pct
        var_cr_dir = var_no_dir
        
        curr_taxa = round(curr_co / curr_cr * 100) if curr_cr > 0 else 0
        prev_taxa = round(prev_co / prev_cr * 100) if prev_cr > 0 else 0
        var_taxa_pct, var_taxa_dir = variacao(curr_taxa, prev_taxa)

        # Sparkline: conclusões dos últimos 7 dias
        from django.utils import timezone as tz
        import datetime
        spark_labels = []
        spark_data = []
        for d in range(6, -1, -1):
            dia = hoje_d - datetime.timedelta(days=d)
            conta = tarefas.filter(
                status=StatusTarefa.CONCLUIDA,
                data_conclusao__date=dia
            ).count()
            spark_labels.append(dia.strftime('%d/%m'))
            spark_data.append(conta)

        spark_json = json.dumps({
            'labels': spark_labels,
            'datasets': [{
                'data': spark_data,
                'borderColor': '#198754',
                'backgroundColor': 'rgba(25, 135, 84, 0.12)',
                'borderWidth': 2,
                'fill': True,
                'tension': 0.45,
                'pointRadius': 3,
                'pointBackgroundColor': '#198754',
            }]
        }, cls=DjangoJSONEncoder)

        meses_pt = (
            '', 'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
            'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro'
        )
        nome_mes_atual = f"{meses_pt[hoje_d.month]}/{hoje_d.year}"
        nome_mes_anterior = f"{meses_pt[prev_mes]}/{prev_ano}"

        context.update({
            'total_tarefas': total,
            
            'total_novas': total_novas,
            'total_em_andamento': total_em_andamento,
            'total_concluidas': total_concluidas,
            'total_atrasadas': total_atrasadas,
            'total_canceladas': canceladas,
            
            'var_no_pct': var_no_pct, 'var_no_dir': var_no_dir,
            'var_and_pct': var_and_pct, 'var_and_dir': var_and_dir,
            
            'taxa_conclusao': taxa_conclusao,
            
            'chart_status_json': chart_status_json,
            'chart_bar_json': chart_bar_json,
            'chart_bar_title': chart_bar_title,
            'chart_aux_json': chart_aux_json,
            'aux_full_labels_json': aux_full_labels_json,
            'chart_aux_title': chart_aux_title,
            
            'ultimas_tarefas': ultimas_tarefas,
            'atrasadas_lista': atrasadas_lista,
            'concluidas_lista': concluidas_lista,
            
            'tarefas_por_nucleo': tarefas_por_nucleo,

            'curr_cr': curr_cr, 'curr_co': curr_co, 'curr_at': curr_at,
            'var_cr_pct': var_cr_pct, 'var_cr_dir': var_cr_dir,
            'var_co_pct': var_co_pct, 'var_co_dir': var_co_dir,
            'var_at_pct': var_at_pct, 'var_at_dir': var_at_dir,
            'curr_taxa': curr_taxa, 'var_taxa_pct': var_taxa_pct, 'var_taxa_dir': var_taxa_dir,

            'spark_json': spark_json,
            'nome_mes_atual': nome_mes_atual,
            'nome_mes_anterior': nome_mes_anterior,
            
            'is_manager': (user.is_superuser or user.is_system_admin or user.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO, UserRole.CHEFE_NUCLEO]),
        })
        
    except (ImportError, ModuleNotFoundError) as e:
        logger.error(f"Erro ao carregar dashboard: {e}")
        context.update({
            'total_tarefas': 0, 'total_novas': 0, 'total_em_andamento': 0,
            'total_concluidas': 0, 'total_atrasadas': 0, 'total_canceladas': 0,
            'taxa_conclusao': 0, 'tarefas_recentes': [],
            'chart_status_json': '{}', 'chart_bar_json': '{}', 'chart_bar_title': 'Erro ao carregar dados'
        })
    
    return render(request, "home.html", context)


def usuario_pode_gerenciar_usuarios(user):
    """
    Verifica se o usuário pode criar/editar/excluir outros usuários.
    
    Hierarquia:
    - Superuser/Admin: SEMPRE
    - Gerente/Adjunto/Chefe: SIM
    - Agente: Apenas com permissão específica
    """
    if user.is_superuser or user.is_system_admin:
        return True
    
    # Usuário sem papel definido não gerencia
    if not hasattr(user, 'papel') or not user.papel:
        return False
    
    if user.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO, UserRole.CHEFE_NUCLEO]:
        return True
    
    if user.papel == UserRole.AGENTE:
        return (
            user.has_perm("accounts.add_user") or
            user.has_perm("accounts.change_user")
        )
    
    return False



def garantir_permissoes_chefe_nucleo():
    """
    Garante que todos os Chefes de Núcleo pertencem ao grupo
    'Gestão de Núcleo (Automático)' com as permissões corretas,
    e remove do grupo quem não é mais Chefe.

    Chamado nas views de gestão de usuários (list/update).
    """
    try:
        from django.contrib.auth.models import Group, Permission

        group_name = 'Gestão de Núcleo (Automático)'
        group, _ = Group.objects.get_or_create(name=group_name)

        perms_codenames = {
            'tarefas': ['view_tarefa', 'add_tarefa', 'change_tarefa', 'delete_tarefa'],
            'organizacao': ['view_nucleo'],
            'categorias': ['view_categoriatarefa'],
            'projetos': ['view_projeto', 'add_projeto', 'change_projeto', 'delete_projeto'],
            'accounts': ['view_user', 'change_user'],
        }

        perms_to_add = []
        for app, codes in perms_codenames.items():
            perms_to_add.extend(Permission.objects.filter(content_type__app_label=app, codename__in=codes))

        group.permissions.set(perms_to_add)

        chefes = User.objects.filter(papel=UserRole.CHEFE_NUCLEO)
        for chefe in chefes:
            if not chefe.groups.filter(name=group_name).exists():
                chefe.groups.add(group)

        # Remove do grupo quem deixou de ser Chefe
        for u_group in group.user_set.all():
            if u_group.papel != UserRole.CHEFE_NUCLEO:
                u_group.groups.remove(group)
                logger.info(f"Removido do grupo {group_name}: {u_group.get_full_name()} (Papel: {u_group.papel})")
    except Exception as e:
        logger.error(f"Erro ao garantir permissões de Chefe de Núcleo: {e}")


def get_usuarios_permitidos(user):
    """
    Retorna QuerySet de usuários que o usuário logado pode visualizar.
    """
    usuarios = User.objects.filter(is_superuser=False)
    if user.is_superuser or user.is_system_admin:
        return usuarios
    
    if user.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO]:
        return usuarios
    
    if user.papel == UserRole.CHEFE_NUCLEO:
        return usuarios.filter(nucleo=user.nucleo)
    
    if user.papel == UserRole.AGENTE:
        if user.has_perm("accounts.view_user"):
            return usuarios.filter(nucleo=user.nucleo)
        return User.objects.none()
    
    return User.objects.none()


@login_required
def usuario_list(request):
    """Lista os usuários visíveis ao usuário logado, 10 por página."""
    if not (request.user.has_perm("accounts.view_user") or usuario_pode_gerenciar_usuarios(request.user)):
        raise PermissionDenied("Você não tem permissão para visualizar usuários.")
    
    garantir_permissoes_chefe_nucleo()

    from organizacao.models import Nucleo
    from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
    
    busca = request.GET.get("q", "").strip()
    nucleo_id = request.GET.get("nucleo", "")
    papel = request.GET.get("papel", "")
    status = request.GET.get("status", "")
    page = request.GET.get("page", 1)
    
    qs = get_usuarios_permitidos(request.user).select_related('nucleo')
    if busca:
        qs = qs.filter(Q(nome_demo__icontains=busca) | Q(matricula__icontains=busca) | Q(email_demo__icontains=busca))
    if nucleo_id:
        qs = qs.filter(nucleo_id=nucleo_id)
    if papel:
        qs = qs.filter(papel=papel)
    if status in ['ativo', 'inativo']:
        qs = qs.filter(ativo=status == 'ativo')
    pode_gerenciar_geral = usuario_pode_gerenciar_usuarios(request.user)
    usuarios_combinados = [{
        'sgpg': u, 'matricula': u.matricula, 'nome': u.get_full_name(),
        'email': u.email, 'foto_url': None, 'ativo_bd': u.ativo,
        'pode_editar': not usuario_esta_acima_na_hierarquia(u, request.user),
        'pode_configurar': False,
    } for u in qs.order_by('nome_demo', 'matricula')]

    paginator = Paginator(usuarios_combinados, 10)
    try:
        usuarios_page = paginator.page(page)
    except PageNotAnInteger:
        usuarios_page = paginator.page(1)
    except EmptyPage:
        usuarios_page = paginator.page(paginator.num_pages)
    
    nucleos = Nucleo.objects.filter(ativo=True).order_by('nome')
    
    context = {
        "usuarios": usuarios_page,
        "busca": busca,
        "nucleos": nucleos,
        "nucleo_selecionado": nucleo_id,
        "papel_selecionado": papel,
        "status_selecionado": status,
        "papeis": UserRole.choices,
        "pode_gerenciar": pode_gerenciar_geral,
    }
    
    return render(request, "accounts/usuario_list.html", context)




@login_required
def usuario_create(request):
    """
    Cria um novo usuário.
    """
    if not usuario_pode_gerenciar_usuarios(request.user):
        raise PermissionDenied("Você não tem permissão para criar usuários.")
    
    if request.method == "POST":
        form = UserCreateForm(request.POST, user_logado=request.user)
        if form.is_valid():
            user = form.save(commit=False)
            
            # Chefe sem perfil de administrador cria apenas no próprio núcleo e sem privilégio de admin
            is_admin = request.user.is_superuser or request.user.is_system_admin
            if request.user.papel == UserRole.CHEFE_NUCLEO and not is_admin:
                user.nucleo = request.user.nucleo
                
                if user.is_system_admin:
                    messages.error(
                        request,
                        "Chefe de Núcleo não pode criar usuários com permissão de administrador. "
                        "Esta permissão está acima do seu nível hierárquico."
                    )
                    user.is_system_admin = False
            
            user.save()
            
            messages.success(
                request,
                f'Usuário "{user.get_full_name() or user.username}" criado com sucesso!'
            )
            logger.info(f"Usuário {user.username} criado por {request.user.username}")
            from auditoria.utils import registrar_acao
            from auditoria.models import AcaoAuditoria
            registrar_acao(request, AcaoAuditoria.CRIACAO, 'accounts',
                f'Criou o usuário "{user.get_full_name() or user.username}" (matrícula: {user.matricula})',
                objeto=user)
            return redirect("accounts:usuario_list")
    else:
        form = UserCreateForm(user_logado=request.user)
    
    context = {
        "form": form,
        "title": "Novo Usuário",
        "action": "create"
    }
    
    return render(request, "accounts/usuario_form.html", context)




def usuario_esta_acima_na_hierarquia(usuario_alvo, usuario_logado):
    """
    Verifica se o usuário alvo está acima do usuário logado na hierarquia.

    Do maior para o menor: superusuário, Administrador do Sistema,
    Gerente/Adjunto, Chefe de Núcleo e Agente. O superusuário logado
    pode editar qualquer um.
    """
    if usuario_logado.is_superuser:
        return False
    
    if usuario_alvo.is_superuser:
        return True
    
    if usuario_logado.is_system_admin:
        return False
    
    if usuario_alvo.is_system_admin:
        return True
    
    from .permissions import nivel
    return nivel(usuario_alvo) >= nivel(usuario_logado)



@login_required
def usuario_update(request, pk):
    """
    Edita um usuário.

    Exceto administradores, ninguém altera o próprio papel nem os próprios
    privilégios, e a hierarquia é respeitada.
    """
    garantir_permissoes_chefe_nucleo()

    can_manage = usuario_pode_gerenciar_usuarios(request.user)
    is_admin = request.user.is_superuser or request.user.is_system_admin
    
    usuario = get_object_or_404(User.objects.filter(is_superuser=False).select_related('nucleo'), pk=pk)
    
    editando_proprio_usuario = (usuario == request.user)
    
    # Acesso: administradores, perfis com gestão ou o próprio usuário
    
    if not (is_admin or can_manage or editando_proprio_usuario):
        raise PermissionDenied("Você não tem permissão para editar usuários.")
        
    if not editando_proprio_usuario and not can_manage:
         raise PermissionDenied("Você não tem permissão para editar outros usuários.")
    
    # Chefe não edita administradores do sistema
    if request.user.papel == UserRole.CHEFE_NUCLEO and not is_admin:
        if usuario.is_system_admin:
            messages.error(
                request,
                f'Você não pode editar "{usuario.get_full_name() or usuario.username}" '
                f'pois este usuário é um Administrador do Sistema e está acima de você na hierarquia.',
                extra_tags='danger'
            )
            return redirect("accounts:usuario_list")
    
    # Não é permitido editar quem está acima na hierarquia
    if not editando_proprio_usuario:
        if usuario_esta_acima_na_hierarquia(usuario, request.user):
            messages.error(
                request,
                f'Você não pode editar "{usuario.get_full_name() or usuario.username}" '
                f'pois este usuário está acima de você na hierarquia.',
                extra_tags='danger'
            )
            logger.warning(f"Usuário {request.user.username} tentou editar usuário acima na hierarquia: {usuario.username}")
            return redirect("accounts:usuario_list")
    
    # Chefe e Agente só editam usuários do próprio núcleo
    if request.user.papel == UserRole.CHEFE_NUCLEO and not is_admin:
        if usuario.nucleo != request.user.nucleo:
            raise PermissionDenied("Você só pode editar usuários do seu núcleo.")

    if request.user.papel == UserRole.AGENTE and not is_admin:
        if usuario.nucleo != request.user.nucleo:
             raise PermissionDenied("Você só pode editar usuários do seu núcleo.")
    
    if request.method == "POST":
        form = UserUpdateForm(request.POST, instance=usuario, user_logado=request.user)
        if form.is_valid():
            user = form.save(commit=False)
            
            # Na auto-edição, mantém os valores originais mesmo que o envio seja adulterado
            if editando_proprio_usuario and not is_admin:
                papel_original = usuario.papel
                is_admin_original = usuario.is_system_admin
                
                if user.papel != papel_original:
                    user.papel = papel_original
                    logger.warning(f"VIEW: Usuário {request.user.username} tentou alterar próprio papel. Valor original mantido.")
                
                if user.is_system_admin != is_admin_original:
                    user.is_system_admin = is_admin_original
                    logger.warning(f"VIEW: Usuário {request.user.username} tentou alterar próprio is_system_admin. Valor original mantido.")
            
            # Chefe não altera o privilégio de administrador
            if request.user.papel == UserRole.CHEFE_NUCLEO and not is_admin:
                if usuario.is_system_admin != user.is_system_admin:
                    messages.error(
                        request,
                        "Chefe de Núcleo não pode alterar permissões de administrador. "
                        "Esta ação está acima do seu nível hierárquico.",
                        extra_tags='danger'
                    )
                    user.is_system_admin = usuario.is_system_admin
            
            user.save()
            form.save_m2m()
            
            # Campos alterados para a auditoria
            mudancas = {}
            if hasattr(form, 'changed_data'):
                for field in form.changed_data:
                    antes = form.initial.get(field, '')
                    depois = form.cleaned_data.get(field, '')
                    
                    # Em chave estrangeira, resolve o objeto anterior
                    if hasattr(depois, 'pk') and antes:
                        try:
                            antes = type(depois).objects.get(pk=antes)
                        except Exception:
                            pass
                            
                    # Senhas não vão para a auditoria
                    if 'senha' in field.lower() or 'password' in field.lower():
                        antes, depois = '***', '***'
                        
                    antes_str = str(antes) if antes is not None else ""
                    depois_str = str(depois) if depois is not None else ""
                    
                    # Ignora diferenças apenas de tipo (por exemplo, ID e texto)
                    if antes_str == depois_str:
                        continue
                        
                    mudancas[field] = {'antes': antes_str, 'depois': depois_str}

            messages.success(
                request,
                f'Usuário "{user.get_full_name() or user.username}" atualizado com sucesso!',
                extra_tags='success'
            )
            logger.info(f"Usuário {user.username} atualizado por {request.user.username}")
            from auditoria.utils import registrar_acao
            from auditoria.models import AcaoAuditoria
            registrar_acao(request, AcaoAuditoria.EDICAO, 'accounts',
                f'Editou o usuário "{user.get_full_name() or user.username}" (matrícula: {user.matricula})',
                objeto=user, dados_extras={'mudancas': mudancas} if mudancas else None)
            return redirect("accounts:usuario_list")
        else:
            logger.warning(f"Formulário inválido ao editar usuário {usuario.username}. Erros: {form.errors}")
    else:
        form = UserUpdateForm(instance=usuario, user_logado=request.user)
        from auditoria.utils import registrar_acao
        from auditoria.models import AcaoAuditoria
        registrar_acao(request, AcaoAuditoria.ACESSO, 'accounts',
            f'Abriu edição do usuário: {usuario.get_full_name() or usuario.matricula}',
            objeto=usuario, dados_extras={"usuario_id": usuario.pk})
    
    usuario_bd = None
    nome_bd = usuario.first_name
    sobrenome_bd = usuario.last_name

    context = {
        "form": form,
        "title": f"Editar Usuário: {usuario.get_full_name() or usuario.username}",
        "action": "update",
        "usuario": usuario,
        "usuario_bd": usuario_bd,
        "nome_bd": nome_bd,
        "sobrenome_bd": sobrenome_bd,
    }
    
    return render(request, "accounts/usuario_form.html", context)




@login_required
def usuario_external_list(request):
    return redirect("accounts:usuario_list")


@login_required
def usuario_delete(request, pk):
    """Mantém a rota antiga bloqueada para preservar os usuários e seu histórico."""
    raise PermissionDenied("O SGPG não exclui usuários. Utilize a ativação ou desativação no cadastro.")


@login_required
def usuario_configure(request, matricula):
    return redirect("accounts:usuario_create")
