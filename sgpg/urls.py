"""
URL configuration for sgpg project.
"""
from django.contrib import admin
from django.urls import path, include
from accounts.views import login_view, admin_login_view, logout_view, home_view

urlpatterns = [
    path("admin/", admin.site.urls),

    path("", home_view, name="home"),

    path("login/", login_view, name="login"),
    
    # Login exclusivo de superusuários
    path("admin-login/", admin_login_view, name="admin_login"),

    path("logout/", logout_view, name="logout"),
    
    path("", include("accounts.urls")),
    
    path("", include("organizacao.urls")),

    path("categorias/", include("categorias.urls")),

    path("tarefas/", include("tarefas.urls")),

    path("notificacoes/", include("notificacoes.urls")),

    path("analytics/", include("analytics.urls")),

    # Auditoria: restrita a administradores
    path("auditoria/", include("auditoria.urls")),
]


handler403 = 'accounts.error_views.permission_denied_view'
