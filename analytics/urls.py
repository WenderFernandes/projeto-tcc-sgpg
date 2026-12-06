"""
URLs do app Analytics
"""

from django.urls import path
from . import views

app_name = 'analytics'

urlpatterns = [
    path('', views.dashboard_principal, name='dashboard'),
    
    path('nucleo/<int:nucleo_id>/', views.dashboard_nucleo_detalhado, name='dashboard_nucleo'),
    path('usuario/<int:usuario_id>/', views.dashboard_usuario_detalhado, name='dashboard_usuario'),
    
    path('categorias/', views.dashboard_categoria_analise, name='categoria_analise'),
    path('comparativo/', views.dashboard_comparativo, name='comparativo'),
    
    path('exportar/', views.exportar_relatorio, name='exportar'),
    
    # API
    path('api/usuario/<int:usuario_id>/categoria/<int:categoria_id>/tarefas/',
         views.api_tarefas_por_categoria_usuario, name='api_tarefas_categoria_usuario'),
]
