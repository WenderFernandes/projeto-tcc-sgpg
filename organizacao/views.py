import logging
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from .models import Nucleo
from .forms import NucleoForm
from .constants import is_nucleo_gerencia, NUCLEO_GERENCIA_NOME
from accounts.models import UserRole
from auditoria.models import AcaoAuditoria
from auditoria.utils import registrar_acao

logger = logging.getLogger(__name__)


def usuario_pode_gerenciar_nucleos(user, acao=None):
    acoes = (acao,) if acao else ('add', 'change', 'delete')
    return any(user.has_perm(f'organizacao.{item}_nucleo') for item in acoes)


@login_required
def nucleo_list(request):
    """
    Lista os núcleos do sistema.

    Superusuário, admin, Gerente e Adjunto têm acesso total; o Chefe de
    Núcleo apenas visualiza; o Agente é bloqueado.
    """
    if not (
        request.user.is_superuser or
        request.user.is_system_admin or
        request.user.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO, UserRole.CHEFE_NUCLEO] or
        # Agente com permissão especial pode visualizar
        (request.user.papel == UserRole.AGENTE and request.user.has_perm('organizacao.view_nucleo'))
    ):
        raise PermissionDenied(
            "Você não tem permissão para visualizar núcleos. "
            "Apenas Gerentes, Adjuntos, Chefes e Administradores podem acessar."
        )
    
    busca = request.GET.get("q", "").strip()
    
    status = request.GET.get("status", "")
    
    nucleos = Nucleo.objects.select_related('chefe', 'chefe__nucleo').all()
    
    if busca:
        nucleos = nucleos.filter(
            Q(nome__icontains=busca) |
            Q(sigla__icontains=busca) |
            Q(descricao__icontains=busca)
        )
    
    if status == "ativo":
        nucleos = nucleos.filter(ativo=True)
    elif status == "inativo":
        nucleos = nucleos.filter(ativo=False)
    
    nucleos = nucleos.order_by('nome')
    
    pode_gerenciar = usuario_pode_gerenciar_nucleos(request.user)
    
    context = {
        "nucleos": nucleos,
        "busca": busca,
        "status_selecionado": status,
        "pode_gerenciar": pode_gerenciar,
    }
    
    return render(request, "organizacao/nucleo_list.html", context)


@login_required
def nucleo_create(request):
    """
    Cria um núcleo.

    Restrito a superusuário, admin, Gerente e Adjunto.
    """
    if not usuario_pode_gerenciar_nucleos(request.user, 'add'):
        raise PermissionDenied(
            "Você não tem permissão para criar núcleos. "
            "Apenas Gerentes, Adjuntos e Administradores podem criar núcleos."
        )
    
    if request.method == "POST":
        form = NucleoForm(request.POST)
        if form.is_valid():
            nucleo = form.save()
            logger.info(f"Núcleo {nucleo.nome} criado por {request.user.username}")
            messages.success(request, f'Núcleo "{nucleo.nome}" criado com sucesso!')
            registrar_acao(request, AcaoAuditoria.CRIACAO, 'organizacao',
                f'Criou o núcleo "{nucleo.nome}"', objeto=nucleo)
            return redirect("organizacao:nucleo_list")
    else:
        form = NucleoForm()
        registrar_acao(request, AcaoAuditoria.ACESSO, 'organizacao',
            'Abriu formulário de novo núcleo')
    
    context = {
        "form": form,
        "title": "Novo Núcleo",
        "action": "create"
    }
    
    return render(request, "organizacao/nucleo_form.html", context)


@login_required
def nucleo_update(request, pk):
    """
    Edita um núcleo.

    Restrito a superusuário, admin, Gerente e Adjunto; o Chefe não edita
    nem o próprio núcleo.
    """
    if not usuario_pode_gerenciar_nucleos(request.user, 'change'):
        raise PermissionDenied(
            "Você não tem permissão para editar núcleos. "
            "Apenas Gerentes, Adjuntos e Administradores podem editar núcleos."
        )
    
    nucleo = get_object_or_404(Nucleo.objects.select_related('chefe', 'chefe__nucleo'), pk=pk)
    
    if request.method == "POST":
        form = NucleoForm(request.POST, instance=nucleo)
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
                    
            nucleo = form.save()
            logger.info(f"Núcleo {nucleo.nome} atualizado por {request.user.username}")
            messages.success(request, f'Núcleo "{nucleo.nome}" atualizado com sucesso!')
            registrar_acao(request, AcaoAuditoria.EDICAO, 'organizacao',
                f'Editou o núcleo "{nucleo.nome}"',
                objeto=nucleo, dados_extras={'mudancas': mudancas} if mudancas else None)
            return redirect("organizacao:nucleo_list")
    else:
        form = NucleoForm(instance=nucleo)
        registrar_acao(request, AcaoAuditoria.ACESSO, 'organizacao',
            f'Abriu edição do núcleo: {nucleo.nome}',
            objeto=nucleo, dados_extras={"nucleo_id": nucleo.pk})
    
    context = {
        "form": form,
        "title": f"Editar Núcleo: {nucleo.nome}",
        "action": "update",
        "nucleo": nucleo
    }
    
    return render(request, "organizacao/nucleo_form.html", context)


@login_required
def nucleo_delete(request, pk):
    """
    Exclui um núcleo.

    Restrito a superusuário, admin, Gerente e Adjunto. Não exclui o núcleo
    "Gerência" nem núcleos com usuários vinculados.
    """
    if not usuario_pode_gerenciar_nucleos(request.user, 'delete'):
        raise PermissionDenied(
            "Você não tem permissão para excluir núcleos. "
            "Apenas Gerentes, Adjuntos e Administradores podem excluir núcleos."
        )
    
    nucleo = get_object_or_404(Nucleo.objects.select_related('chefe'), pk=pk)
    
    # O núcleo Gerência não pode ser excluído
    if is_nucleo_gerencia(nucleo):
        messages.error(
            request,
            f'Não é possível excluir o núcleo "{NUCLEO_GERENCIA_NOME}". '
            f'Este é um núcleo especial do sistema.'
        )
        logger.warning(
            f"Usuário {request.user.username} tentou excluir o núcleo {NUCLEO_GERENCIA_NOME}"
        )
        return redirect("organizacao:nucleo_list")
    
    # Núcleos com usuários vinculados não podem ser excluídos
    total_usuarios = nucleo.usuarios.count()
    tem_usuarios = total_usuarios > 0
    
    if request.method == "POST":
        if tem_usuarios:
            messages.error(
                request,
                f'Não é possível excluir o núcleo "{nucleo.nome}" '
                f'pois existem {total_usuarios} usuário(s) vinculado(s) a ele. '
                f'Desative o núcleo ou transfira os usuários primeiro.'
            )
            return redirect("organizacao:nucleo_update", pk=pk)
        
        nome = nucleo.nome
        pk_reg = nucleo.pk
        nucleo.delete()
        logger.info(f"Núcleo {nome} excluído por {request.user.username}")
        messages.success(request, f'Núcleo "{nome}" excluído com sucesso!')
        from auditoria.utils import registrar_acao
        from auditoria.models import AcaoAuditoria
        registrar_acao(request, AcaoAuditoria.EXCLUSAO, 'organizacao',
            f'Excluiu o núcleo "{nome}"',
            objeto_tipo='Nucleo', objeto_id=pk_reg, objeto_repr=nome)
        return redirect("organizacao:nucleo_list")
    
    context = {
        "nucleo": nucleo,
        "tem_usuarios": tem_usuarios,
        "total_usuarios": total_usuarios,
    }
    
    return render(request, "organizacao/nucleo_confirm_delete.html", context)
