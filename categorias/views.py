from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from accounts.models import UserRole
from .models import CategoriaTarefa
from .forms import CategoriaTarefaForm
from auditoria.models import AcaoAuditoria
from auditoria.utils import registrar_acao


def usuario_pode_gerenciar_categorias(user, acao=None):
    acoes = (acao,) if acao else ('add', 'change', 'delete')
    return any(user.has_perm(f'categorias.{item}_categoriatarefa') for item in acoes)


@login_required
def categoria_list(request):
    """
    Lista todas as categorias de tarefas com paginação e ordenação.
    """
    busca = request.GET.get("q", "").strip()
    
    categorias = CategoriaTarefa.objects.all()
    
    if busca:
        categorias = categorias.filter(
            Q(nome__icontains=busca) | Q(descricao__icontains=busca)
        )
    
    _SORT_MAP = {
        "nome":       "nome",
        "criado_por": "criado_por__first_name",
        "ativo":      "ativo",
        "created_at": "created_at",
    }

    sort_param = request.GET.get("sort", "nome")
    direction = request.GET.get("direction", "asc")

    if sort_param not in _SORT_MAP:
        sort_param = "nome"
        direction = "asc"
    if direction not in ("asc", "desc"):
        direction = "asc"

    sort_field = _SORT_MAP[sort_param]
    sort_expr = f"-{sort_field}" if direction == "desc" else sort_field

    categorias = categorias.select_related("criado_por").order_by(sort_expr, "pk")

    paginator = Paginator(categorias, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    pode_gerenciar = usuario_pode_gerenciar_categorias(request.user)
    
    context = {
        "categorias": page_obj,
        "page_obj": page_obj,
        "paginator": paginator,
        "busca": busca,
        "pode_gerenciar": pode_gerenciar,
        "sort_param": sort_param,
        "direction": direction,
    }
    
    return render(request, "categorias/categoria_list.html", context)


@login_required
def categoria_create(request):
    """
    Cria uma nova categoria de tarefa.
    """
    if not usuario_pode_gerenciar_categorias(request.user, 'add'):
        raise PermissionDenied("Você não tem permissão para criar categorias.")
    
    if request.method == "POST":
        form = CategoriaTarefaForm(request.POST)
        if form.is_valid():
            categoria = form.save(commit=False)
            categoria.criado_por = request.user
            categoria.save()
            messages.success(request, f'Categoria "{categoria.nome}" criada com sucesso!')
            registrar_acao(request, AcaoAuditoria.CRIACAO, 'categorias',
                f'Criou a categoria "{categoria.nome}"',
                objeto=categoria)
            return redirect("categorias:list")
    else:
        form = CategoriaTarefaForm()
        registrar_acao(request, AcaoAuditoria.ACESSO, 'categorias',
            'Abriu formulário de nova categoria')
    
    context = {
        "form": form,
        "title": "Nova Categoria",
        "action": "create"
    }
    
    return render(request, "categorias/categoria_form.html", context)


@login_required
def categoria_update(request, pk):
    """
    Edita uma categoria de tarefa existente.
    """
    if not usuario_pode_gerenciar_categorias(request.user, 'change'):
        raise PermissionDenied("Você não tem permissão para editar categorias.")
    
    categoria = get_object_or_404(CategoriaTarefa, pk=pk)
    
    if request.method == "POST":
        form = CategoriaTarefaForm(request.POST, instance=categoria)
        if form.is_valid():
            # Campos alterados para a auditoria
            mudancas = {}
            if hasattr(form, 'changed_data'):
                for field in form.changed_data:
                    antes = form.initial.get(field, '')
                    depois = form.cleaned_data.get(field, '')
                    
                    if hasattr(depois, 'pk') and antes:
                        try:
                            antes = type(depois).objects.get(pk=antes)
                        except Exception:
                            pass
                            
                    antes_str = str(antes) if antes is not None else ""
                    depois_str = str(depois) if depois is not None else ""
                    
                    if antes_str == depois_str:
                        continue
                        
                    mudancas[field] = {'antes': antes_str, 'depois': depois_str}
                    
            categoria = form.save()
            messages.success(request, f'Categoria "{categoria.nome}" atualizada com sucesso!')
            registrar_acao(request, AcaoAuditoria.EDICAO, 'categorias',
                f'Editou a categoria "{categoria.nome}"',
                objeto=categoria, dados_extras={'mudancas': mudancas} if mudancas else None)
            return redirect("categorias:list")
    else:
        form = CategoriaTarefaForm(instance=categoria)
        registrar_acao(request, AcaoAuditoria.ACESSO, 'categorias',
            f'Abriu edição da categoria: {categoria.nome}',
            objeto=categoria, dados_extras={"categoria_id": categoria.pk})
    
    context = {
        "form": form,
        "title": f"Editar Categoria: {categoria.nome}",
        "action": "update",
        "categoria": categoria
    }
    
    return render(request, "categorias/categoria_form.html", context)


@login_required
def categoria_delete(request, pk):
    """Exclui uma categoria, desde que não haja tarefas vinculadas."""
    if not usuario_pode_gerenciar_categorias(request.user, 'delete'):
        raise PermissionDenied("Você não tem permissão para excluir categorias.")
    
    categoria = get_object_or_404(CategoriaTarefa, pk=pk)
    
    tem_tarefas = False
    total_tarefas = 0
    
    try:
        from tarefas.models import Tarefa
        total_tarefas = Tarefa.objects.filter(categoria=categoria).count()
        tem_tarefas = total_tarefas > 0
    except (ImportError, ModuleNotFoundError):
        pass
    
    if request.method == "POST":
        if tem_tarefas:
            messages.error(
                request,
                f'Não é possível excluir a categoria "{categoria.nome}" pois existem '
                f'{total_tarefas} tarefa(s) relacionada(s). Desative a categoria ao invés de excluí-la.'
            )
            return redirect("categorias:update", pk=pk)
        
        nome = categoria.nome
        pk_reg = categoria.pk
        categoria.delete()
        messages.success(request, f'Categoria "{nome}" excluída com sucesso!')
        registrar_acao(request, AcaoAuditoria.EXCLUSAO, 'categorias',
            f'Excluiu a categoria "{nome}"',
            objeto_tipo='CategoriaTarefa', objeto_id=pk_reg, objeto_repr=nome)
        return redirect("categorias:list")
    
    context = {
        "categoria": categoria,
        "tem_tarefas": tem_tarefas,
        "total_tarefas": total_tarefas,
    }
    
    return render(request, "categorias/categoria_confirm_delete.html", context)