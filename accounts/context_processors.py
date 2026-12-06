def user_foto_url(request):
    """
    Adiciona a foto do usuário logado ao contexto global.
    Disponível em todos os templates como {{ user_foto_url }}.
    """
    if request.user.is_authenticated:
        return {
            'user_foto_url': request.user.get_foto_url()
        }
    return {
        'user_foto_url': None
    }
