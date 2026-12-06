from django.db import models

class TipoNotificacao(models.TextChoices):
    """Tipos de eventos que geram notificações"""
    
    # Tarefas - Atribuições
    TAREFA_ATRIBUIDA_RESPONSAVEL = "TAREFA_ATRIBUIDA_RESPONSAVEL", "Você foi designado como responsável"
    TAREFA_ATRIBUIDA_PARTICIPANTE = "TAREFA_ATRIBUIDA_PARTICIPANTE", "Você foi adicionado como participante"
    
    # Tarefas - Status
    TAREFA_INICIADA = "TAREFA_INICIADA", "Tarefa iniciada"
    TAREFA_CONCLUIDA = "TAREFA_CONCLUIDA", "Tarefa concluída"
    TAREFA_CANCELADA = "TAREFA_CANCELADA", "Tarefa cancelada"
    
    # Tarefas - Prazos
    TAREFA_ATRASADA = "TAREFA_ATRASADA", "Tarefa atrasada"
    TAREFA_VENCE_HOJE = "TAREFA_VENCE_HOJE", "Tarefa vence hoje"
    TAREFA_VENCE_AMANHA = "TAREFA_VENCE_AMANHA", "Tarefa vence amanhã"
    TAREFA_VENCE_EM_3_DIAS = "TAREFA_VENCE_EM_3_DIAS", "Tarefa vence em 3 dias"
    
    # Tarefas - Alterações
    TAREFA_CRIADA = "TAREFA_CRIADA", "Tarefa criada"
    TAREFA_EDITADA = "TAREFA_EDITADA", "Tarefa editada"
    TAREFA_PRAZO_ALTERADO = "TAREFA_PRAZO_ALTERADO", "Prazo da tarefa alterado"
    TAREFA_PRIORIDADE_ALTERADA = "TAREFA_PRIORIDADE_ALTERADA", "Prioridade alterada"
    TAREFA_RESPONSAVEL_ALTERADO = "TAREFA_RESPONSAVEL_ALTERADO", "Responsável alterado"
    TAREFA_PARTICIPANTE_ADICIONADO = "TAREFA_PARTICIPANTE_ADICIONADO", "Participante adicionado"
    TAREFA_PARTICIPANTE_REMOVIDO = "TAREFA_PARTICIPANTE_REMOVIDO", "Participante removido"
    TAREFA_EXCLUIDA = "TAREFA_EXCLUIDA", "Tarefa excluída"
    TAREFA_REABERTA = "TAREFA_REABERTA", "Tarefa reaberta"
    
    # Comentários
    COMENTARIO_ADICIONADO = "COMENTARIO_ADICIONADO", "Novo comentário em tarefa"
    COMENTARIO_MENCIONADO = "COMENTARIO_MENCIONADO", "Você foi mencionado"
    
    # Núcleo
    USUARIO_ADICIONADO_NUCLEO = "USUARIO_ADICIONADO_NUCLEO", "Adicionado ao núcleo"
    USUARIO_PROMOVIDO_CHEFE = "USUARIO_PROMOVIDO_CHEFE", "Promovido a chefe do núcleo"
    
    # Sistema
    SISTEMA_AVISO = "SISTEMA_AVISO", "Aviso do sistema"

class CategoriaNotificacao(models.TextChoices):
    """Categoria para filtros e preferências"""
    TAREFA = "TAREFA", "Tarefas"
    COMENTARIO = "COMENTARIO", "Comentários"
    NUCLEO = "NUCLEO", "Núcleo"
    SISTEMA = "SISTEMA", "Sistema"
