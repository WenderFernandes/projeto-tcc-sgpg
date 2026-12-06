from .models import Notificacao

def notificacoes_nao_lidas(request):
    """
    Adiciona contador de notificações não lidas ao contexto.
    Disponível em todos os templates.
    """
    if request.user.is_authenticated:
        count = Notificacao.objects.nao_lidas(request.user).count()
        return {
            'notificacoes_nao_lidas_count': count
        }
    return {
        'notificacoes_nao_lidas_count': 0
    }
