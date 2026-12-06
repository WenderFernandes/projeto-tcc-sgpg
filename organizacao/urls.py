from django.urls import path
from . import views

app_name = 'organizacao'

urlpatterns = [
    path('nucleos/', views.nucleo_list, name='nucleo_list'),
    
    path('nucleos/novo/', views.nucleo_create, name='nucleo_create'),
    
    path('nucleos/<int:pk>/editar/', views.nucleo_update, name='nucleo_update'),
    
    path('nucleos/<int:pk>/excluir/', views.nucleo_delete, name='nucleo_delete'),
]