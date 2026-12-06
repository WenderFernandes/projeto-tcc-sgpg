"""
View customizada para erros de permissão (403 Forbidden)
"""
from django.shortcuts import render


def permission_denied_view(request, exception=None):
    """Exibe uma página explicativa no lugar do erro 403 padrão do Django."""
    error_message = None
    if exception:
        error_message = str(exception)
    
    if not error_message or error_message == "403 Forbidden":
        error_message = "Você não tem permissão para acessar este recurso."
    
    context = {
        'error_message': error_message,
        'user': request.user,
        'path': request.path,
    }
    
    return render(request, 'errors/403.html', context, status=403)
