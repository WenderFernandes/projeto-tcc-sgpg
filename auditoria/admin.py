from django.contrib import admin
from .models import RegistroAuditoria


@admin.register(RegistroAuditoria)
class RegistroAuditoriaAdmin(admin.ModelAdmin):
    list_display = ("data_hora", "usuario_texto", "modulo", "acao", "descricao", "ip")
    list_filter = ("acao", "modulo", "data_hora")
    search_fields = ("usuario_texto", "descricao", "objeto_repr", "ip")
    date_hierarchy = "data_hora"
    readonly_fields = [f.name for f in RegistroAuditoria._meta.get_fields() if hasattr(f, "name")]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
