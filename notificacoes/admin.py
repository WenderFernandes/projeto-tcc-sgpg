from django.contrib import admin
from .models import Notificacao, PreferenciasNotificacao

@admin.register(Notificacao)
class NotificacaoAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'usuario', 'tipo', 'categoria', 'lida', 'created_at')
    list_filter = ('lida', 'categoria', 'tipo', 'created_at')
    search_fields = ('titulo', 'mensagem', 'usuario__username', 'usuario__email')
    readonly_fields = ('created_at', 'lida_em')
    date_hierarchy = 'created_at'

@admin.register(PreferenciasNotificacao)
class PreferenciasNotificacaoAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'notificar_tarefas', 'notificar_comentarios', 'notificar_nucleo')
    search_fields = ('usuario__username', 'usuario__email')
    list_filter = ('notificar_tarefas', 'notificar_comentarios')
