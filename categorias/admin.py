from django.contrib import admin
from .models import CategoriaTarefa


@admin.register(CategoriaTarefa)
class CategoriaTarefaAdmin(admin.ModelAdmin):
    """Configuração das categorias no Django Admin."""
    
    list_display = ("nome", "cor", "criado_por", "ativo", "created_at")
    list_filter = ("ativo", "created_at")
    search_fields = ("nome", "descricao")
    ordering = ("nome",)
    
    fieldsets = (
        ("Informações Principais", {
            "fields": ("nome", "descricao", "criado_por")
        }),
        ("Configurações", {
            "fields": ("cor", "ativo")
        }),
        ("Metadados", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)
        }),
    )
    
    readonly_fields = ("created_at", "updated_at")
    
    def save_model(self, request, obj, form, change):
        if not change and not obj.criado_por:
            obj.criado_por = request.user
        super().save_model(request, obj, form, change)

    
    def get_readonly_fields(self, request, obj=None):
        """
        Define campos somente leitura dinamicamente.
        """
        if obj:  # Editando
            return self.readonly_fields
        return ("created_at", "updated_at")