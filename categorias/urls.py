from django.urls import path
from . import views

app_name = "categorias"

urlpatterns = [
    path("", views.categoria_list, name="list"),
    path("nova/", views.categoria_create, name="create"),
    path("<int:pk>/editar/", views.categoria_update, name="update"),
    path("<int:pk>/excluir/", views.categoria_delete, name="delete"),
]