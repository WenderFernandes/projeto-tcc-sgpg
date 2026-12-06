"""Privilégios por papel e limites de delegação."""
from .models import UserRole


def permissoes_do_papel(user):
    if not user.is_active:
        return set()
    perms = set()
    if user.papel in (UserRole.CHEFE_NUCLEO, UserRole.GERENTE_ADJUNTO, UserRole.GERENTE):
        for app, model in [('categorias', 'categoriatarefa'), ('tarefas', 'tarefa')]:
            perms.update(f'{app}.{action}_{model}' for action in ('add', 'change', 'delete', 'view'))
        perms.update(f'accounts.{action}_user' for action in ('add', 'change', 'view'))
        perms.add('organizacao.view_nucleo')
        perms.add('tarefas.reabrir_tarefa')
    if user.papel in (UserRole.GERENTE_ADJUNTO, UserRole.GERENTE):
        perms.update(f'organizacao.{action}_nucleo' for action in ('add', 'change', 'delete'))
    return perms


def nivel(user):
    if user.is_superuser:
        return 6
    if user.is_system_admin:
        return 5
    return {UserRole.GERENTE: 4, UserRole.GERENTE_ADJUNTO: 3,
            UserRole.CHEFE_NUCLEO: 2, UserRole.AGENTE: 1}.get(user.papel, 0)


def pode_delegar(editor, alvo):
    return bool(editor and editor.is_active and editor != alvo and
                nivel(editor) > nivel(alvo) and
                (editor.is_superuser or editor.is_system_admin or
                 editor.papel != UserRole.CHEFE_NUCLEO or
                 (editor.nucleo_id and editor.nucleo_id == alvo.nucleo_id)))
