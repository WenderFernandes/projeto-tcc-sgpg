from django.urls import path
from . import views

app_name = 'notificacoes'

urlpatterns = [
    path('', views.notificacao_list, name='list'),
    path('api/count/', views.notificacao_count_api, name='count_api'),
    path('marcar-lida/<int:pk>/', views.marcar_como_lida, name='marcar_como_lida'),
    path('acoes-em-massa/', views.acoes_em_massa, name='acoes_em_massa'),
    path('preferencias/', views.preferencias, name='preferencias'),
]
