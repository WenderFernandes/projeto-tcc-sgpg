from django.urls import path
from . import views

app_name = 'tarefas'

urlpatterns = [
    path('',views.tarefa_list, name='list'),
    
    path('minhas/', views.tarefa_minhas, name='minhas'),
    
    path('<int:pk>/', views.tarefa_detail, name='detail'),
    
    path('nova/', views.tarefa_create, name='create'),
    
    path('<int:pk>/editar/', views.tarefa_update, name='update'),
    
    path('<int:pk>/excluir/', views.tarefa_delete, name='delete'),
    
    path('<int:pk>/concluir/', views.tarefa_concluir, name='concluir'),
    
    path('<int:pk>/reabrir/', views.tarefa_reabrir, name='reabrir'),
    
    path('<int:pk>/iniciar/', views.tarefa_iniciar, name='iniciar'),
    
    # Aceite e recusa
    path('<int:pk>/aceitar/', views.tarefa_aceitar, name='aceitar'),
    path('<int:pk>/recusar/', views.tarefa_recusar, name='recusar'),
    
    # Ações do criador após recusa
    path('<int:pk>/reativar/', views.tarefa_reativar, name='reativar'),
    path('<int:pk>/manter-cancelada/', views.tarefa_manter_cancelada, name='manter_cancelada'),
    path('<int:pk>/iniciar-reatribuicao/', views.tarefa_iniciar_reatribuicao, name='iniciar_reatribuicao'),
    
    path('comentario/<int:pk>/editar/', views.comentario_editar, name='comentario_editar'),
    path('comentario/<int:pk>/excluir/', views.comentario_excluir, name='comentario_excluir'),
    
    # API: usuários por núcleo (filtro dinâmico)
    path('api/usuarios-por-nucleo/<int:nucleo_id>/', views.api_usuarios_por_nucleo, name='api_usuarios_por_nucleo'),

    path('relatorio/produtividade/', views.relatorio_produtividade, name='relatorio_produtividade'),
]
