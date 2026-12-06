from django.contrib import admin
from .models import Tarefa, ComentarioTarefa, HistoricoTarefa, TarefaAceite


class ComentarioTarefaInline(admin.TabularInline):
    """
    Comentários exibidos inline na tela de edição da tarefa.
    """
    model = ComentarioTarefa
    extra = 0
    readonly_fields = ('usuario', 'criado_em')
    fields = ('usuario', 'texto', 'criado_em')
    can_delete = False


class HistoricoTarefaInline(admin.TabularInline):
    """
    Histórico de alterações exibido inline na tela de edição da tarefa.
    """
    model = HistoricoTarefa
    extra = 0
    readonly_fields = ('usuario', 'acao', 'campo_alterado', 'valor_anterior', 'valor_novo', 'data_hora')
    fields = ('data_hora', 'usuario', 'acao', 'campo_alterado', 'valor_anterior', 'valor_novo')
    can_delete = False
    ordering = ('-data_hora',)
    
    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Tarefa)
class TarefaAdmin(admin.ModelAdmin):
    """
    Configuração de como as Tarefas serão exibidas no Django Admin.
    """
    list_display = (
        'titulo', 'categoria', 'nucleo', 'responsavel',
        'status', 'prioridade', 'prazo', 'criado_em'
    )
    
    list_filter = (
        'status', 'prioridade', 'categoria',
        'nucleo', 'criado_em'
    )
    
    search_fields = (
        'titulo', 'descricao', 'observacoes',
        'responsavel__matricula',
        'responsavel__username'
    )
    
    date_hierarchy = 'criado_em'
    
    ordering = ('-criado_em',)
    
    fieldsets = (
        ('Informações Básicas', {
            'fields': ('titulo', 'descricao', 'categoria')
        }),
        ('Organização', {
            'fields': ('nucleo', 'responsavel', 'participantes')
        }),
        ('Status e Prioridade', {
            'fields': ('status', 'prioridade')
        }),
        ('Datas', {
            'fields': ('data_inicio', 'prazo', 'data_conclusao')
        }),
        ('Auditoria', {
            'fields': ('criado_por', 'criado_em', 'atualizado_em'),
            'classes': ('collapse',)
        }),
        ('Observações', {
            'fields': ('observacoes',)
        }),
    )
    
    readonly_fields = ('criado_em', 'atualizado_em')
    
    filter_horizontal = ('participantes',)
    
    inlines = [ComentarioTarefaInline, HistoricoTarefaInline]
    
    def save_model(self, request, obj, form, change):
        """
        Define criado_por automaticamente ao criar via admin.
        """
        if not change:
            if not obj.criado_por:
                obj.criado_por = request.user
        super().save_model(request, obj, form, change)


@admin.register(ComentarioTarefa)
class ComentarioTarefaAdmin(admin.ModelAdmin):
    """
    Configuração dos Comentários no Admin.
    """
    list_display = ('tarefa', 'usuario', 'texto_resumido', 'criado_em')
    list_filter = ('criado_em',)
    search_fields = ('texto', 'tarefa__titulo', 'usuario__username')
    date_hierarchy = 'criado_em'
    ordering = ('-criado_em',)
    
    def texto_resumido(self, obj):
        """
        Exibe resumo do texto do comentário.
        """
        return obj.texto[:50] + "..." if len(obj.texto) > 50 else obj.texto
    
    texto_resumido.short_description = "Comentário"


@admin.register(HistoricoTarefa)
class HistoricoTarefaAdmin(admin.ModelAdmin):
    """
    Configuração do Histórico no Admin.
    """
    list_display = ('tarefa', 'usuario', 'acao', 'campo_alterado', 'data_hora')
    list_filter = ('acao', 'data_hora')
    search_fields = ('tarefa__titulo', 'usuario__username', 'campo_alterado')
    date_hierarchy = 'data_hora'
    ordering = ('-data_hora',)
    readonly_fields = ('tarefa', 'usuario', 'acao', 'campo_alterado', 'valor_anterior', 'valor_novo', 'descricao', 'data_hora')
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


@admin.register(TarefaAceite)
class TarefaAceiteAdmin(admin.ModelAdmin):
    """
    Configuração dos Aceites de Tarefas no Admin.
    """
    list_display = ('tarefa', 'usuario', 'status', 'is_responsavel', 'data_decisao', 'criado_em')
    list_filter = ('status', 'is_responsavel', 'criado_em', 'data_decisao')
    search_fields = ('tarefa__titulo', 'usuario__matricula')
    date_hierarchy = 'criado_em'
    ordering = ('-criado_em',)
    readonly_fields = ('tarefa', 'usuario', 'is_responsavel', 'criado_em')
    
    fieldsets = (
        ('Informações do Aceite', {
            'fields': ('tarefa', 'usuario', 'is_responsavel', 'status')
        }),
        ('Decisão', {
            'fields': ('data_decisao', 'motivo_recusa')
        }),
        ('Auditoria', {
            'fields': ('criado_em',),
            'classes': ('collapse',)
        }),
    )
    
    def has_add_permission(self, request):
        # Aceites são criados automaticamente pelo sistema
        return False