from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('usuarios/', views.usuario_list, name='usuario_list'),
    
    # Rotas antigas, mantidas apenas como redirecionamento
    path('usuarios/bd-usuario/', views.usuario_external_list, name='usuario_external_list'),
    
    path('usuarios/novo/', views.usuario_create, name='usuario_create'),
    
    path('usuarios/<int:pk>/editar/', views.usuario_update, name='usuario_update'),
    
    path('usuarios/<int:pk>/excluir/', views.usuario_delete, name='usuario_delete'),
    
    path('usuarios/configurar/<str:matricula>/', views.usuario_configure, name='usuario_configure'),
]