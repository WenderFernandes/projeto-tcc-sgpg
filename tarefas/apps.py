from django.apps import AppConfig


class TarefasConfig(AppConfig):
    name = 'tarefas'
    verbose_name = 'Gestão de Tarefas'
    
    def ready(self):
        """
        Importa signals quando o app é carregado.
        """
        import tarefas.signals  # noqa: F401 - Signals de auditoria
        import tarefas.notificacao_signals  # noqa: F401 - Signals de notificação
