from django.contrib import admin
from .models import Nucleo


@admin.register(Nucleo)
class NucleoAdmin(admin.ModelAdmin):
    """Configuração dos núcleos no Django Admin."""

    list_display = ("nome", "sigla", "chefe", "ativo")

    list_filter = ("ativo",)

    search_fields = ("nome", "sigla")
    
    fieldsets = (
        ("Informações Básicas", {
            "fields": ("nome", "sigla", "descricao")
        }),
        ("Gestão", {
            "fields": ("chefe", "ativo")
        }),
    )
    
    # Exibe o nome completo no campo chefe
    def get_chefe_display(self, obj):
        if obj.chefe:
            return obj.chefe.get_full_name() or obj.chefe.username
        return "—"
    
    get_chefe_display.short_description = "Chefe do Núcleo"