from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse


class SuperuserAdminMiddleware:
    """Mantém a sessão técnica no painel Django, fora das operações funcionais."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and request.user.is_superuser:
            permitidos = (reverse('admin:index'), settings.STATIC_URL, settings.MEDIA_URL)
            if (request.path not in (reverse('admin_login'), reverse('logout'))
                    and not request.path.startswith(permitidos)):
                return redirect('admin:index')
        return self.get_response(request)
