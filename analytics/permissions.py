"""
Helpers de permissão para Analytics.

Centraliza toda a lógica de verificação de permissões
para acesso aos dashboards e relatórios.
"""

from accounts.models import UserRole


def pode_ver_todos_nucleos(usuario):
    """
    Verifica se o usuário pode ver dados de todos os núcleos.
    
    Acesso permitido para:
    - Superusuários
    - System Admins
    - Gerentes
    - Gerentes Adjuntos
    """
    return (
        usuario.is_superuser or
        usuario.is_system_admin or
        usuario.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO]
    )


def pode_ver_nucleo(usuario, nucleo):
    """Verifica se o usuário pode ver os dados de um núcleo."""
    # Superuser e System Admin veem tudo
    if usuario.is_superuser or usuario.is_system_admin:
        return True
    
    # Gerente e Gerente Adjunto veem tudo
    if usuario.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO]:
        return True
    
    # Chefe de núcleo vê apenas seu núcleo
    if usuario.papel == UserRole.CHEFE_NUCLEO:
        return usuario.nucleo == nucleo if nucleo else False
    
    # Agente não pode ver dashboards de núcleo
    return False


def pode_ver_usuario(usuario_logado, usuario_alvo):
    """Verifica se o usuário logado pode ver os dados de outro usuário."""
    if usuario_alvo.is_superuser:
        return False

    # Pode sempre ver os próprios dados
    if usuario_logado == usuario_alvo:
        return True
    
    # Superuser e System Admin veem tudo
    if usuario_logado.is_superuser or usuario_logado.is_system_admin:
        return True
    
    # Gerente e Gerente Adjunto veem todos os usuários
    if usuario_logado.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO]:
        return True
    
    # Chefe de núcleo vê usuários do seu núcleo
    if usuario_logado.papel == UserRole.CHEFE_NUCLEO:
        return usuario_alvo.nucleo == usuario_logado.nucleo
    
    # Agente com permissão especial
    if usuario_logado.has_perm('analytics.view_outros_usuarios'):
        return True
    
    return False


def pode_exportar_relatorio(usuario):
    """
    Verifica se o usuário pode exportar relatórios.
    
    Todos os usuários autenticados podem exportar seus próprios dados.
    Apenas gerentes e superiores podem exportar relatórios gerenciais.
    """
    return usuario.is_authenticated


def pode_ver_analise_categorias(usuario):
    """
    Verifica se o usuário pode ver análise por categorias.
    
    Apenas gerentes e superiores têm acesso à análise cruzada.
    """
    return pode_ver_todos_nucleos(usuario)
