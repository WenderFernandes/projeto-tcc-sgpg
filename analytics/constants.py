"""
Constantes para o app Analytics
"""


class MetricaTipo:
    """Tipos de métricas calculadas"""
    
    # Métricas de volume
    TOTAL_TAREFAS = "total_tarefas"
    TAREFAS_CONCLUIDAS = "tarefas_concluidas"
    TAREFAS_EM_ANDAMENTO = "tarefas_em_andamento"
    TAREFAS_NOVAS = "tarefas_novas"
    TAREFAS_ATRASADAS = "tarefas_atrasadas"
    TAREFAS_PENDENTES_NO_PRAZO = "tarefas_pendentes_no_prazo"
    TAREFAS_CANCELADAS = "tarefas_canceladas"
    
    # Métricas de performance
    TAXA_CONCLUSAO = "taxa_conclusao"  # %
    TAXA_ATRASO = "taxa_atraso"  # %
    TEMPO_MEDIO_CONCLUSAO = "tempo_medio_conclusao"  # dias
    PRODUTIVIDADE_DIARIA = "produtividade_diaria"  # tarefas/dia
    
    # Métricas de prioridade
    TAREFAS_URGENTES = "tarefas_urgentes"
    TAREFAS_ALTA_PRIORIDADE = "tarefas_alta_prioridade"
    
    # Métricas de categoria
    DISTRIBUICAO_CATEGORIAS = "distribuicao_categorias"
    CATEGORIA_MAIS_USADA = "categoria_mais_usada"
    
    # Métricas de equipe (núcleo)
    MEMBROS_ATIVOS = "membros_ativos"
    CARGA_TRABALHO_MEDIA = "carga_trabalho_media"
    USUARIO_MAIS_PRODUTIVO = "usuario_mais_produtivo"


class PeriodoAnalise:
    """Períodos para análise"""
    HOJE = "hoje"
    ESTA_SEMANA = "esta_semana"
    ESTE_MES = "este_mes"
    ULTIMOS_7_DIAS = "ultimos_7_dias"
    ULTIMOS_30_DIAS = "ultimos_30_dias"
    ULTIMOS_90_DIAS = "ultimos_90_dias"
    ESTE_ANO = "este_ano"
    PERSONALIZADO = "personalizado"
    
    CHOICES = [
        (HOJE, "Hoje"),
        (ESTA_SEMANA, "Esta Semana"),
        (ESTE_MES, "Este Mês"),
        (ULTIMOS_7_DIAS, "Últimos 7 Dias"),
        (ULTIMOS_30_DIAS, "Últimos 30 Dias"),
        (ULTIMOS_90_DIAS, "Últimos 90 Dias"),
        (ESTE_ANO, "Este Ano"),
        (PERSONALIZADO, "Personalizado"),
    ]


class StatusTarefa:
    """Status das tarefas; deve acompanhar tarefas/models.py."""
    NOVA = "NOVA"
    EM_ANDAMENTO = "EM_ANDAMENTO"
    CONCLUIDA = "CONCLUIDA"
    CANCELADA = "CANCELADA"
    ATRASADA = "ATRASADA"


class PrioridadeTarefa:
    """Prioridades das tarefas; deve acompanhar tarefas/models.py."""
    BAIXA = "BAIXA"
    MEDIA = "MEDIA"
    ALTA = "ALTA"
    URGENTE = "URGENTE"
