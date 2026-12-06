"""Cálculo das métricas de Analytics, respeitando as permissões."""

from django.db.models import Count, Q, Avg, F, ExpressionWrapper, DurationField
from django.utils import timezone
from datetime import timedelta, datetime
from .constants import PeriodoAnalise, StatusTarefa, PrioridadeTarefa
from . import permissions


def _calcular_pendentes_no_prazo(total, concluidas, atrasadas):
    """Retorna as tarefas abertas que ainda não estão em atraso."""
    return total - concluidas - atrasadas


class AnalyticsService:
    """Concentra o cálculo das métricas e consultas de Analytics."""
    
    def __init__(self, usuario_logado):
        self.usuario = usuario_logado
    
    def get_periodo_datas(self, periodo, data_inicio=None, data_fim=None):
        """
        Converte período em datas início/fim.
        
        Args:
            periodo: String do período (constantes de PeriodoAnalise)
            data_inicio: Data inicial para período personalizado
            data_fim: Data final para período personalizado
        
        Returns:
            tuple: (data_inicio, data_fim)
        """
        hoje = timezone.now().date()
        
        if periodo == PeriodoAnalise.HOJE:
            return hoje, hoje
        
        elif periodo == PeriodoAnalise.ESTA_SEMANA:
            inicio_semana = hoje - timedelta(days=hoje.weekday())
            return inicio_semana, hoje
        
        elif periodo == PeriodoAnalise.ESTE_MES:
            inicio_mes = hoje.replace(day=1)
            return inicio_mes, hoje
        
        elif periodo == PeriodoAnalise.ULTIMOS_7_DIAS:
            return hoje - timedelta(days=7), hoje
        
        elif periodo == PeriodoAnalise.ULTIMOS_30_DIAS:
            return hoje - timedelta(days=30), hoje
        
        elif periodo == PeriodoAnalise.ULTIMOS_90_DIAS:
            return hoje - timedelta(days=90), hoje
        
        elif periodo == PeriodoAnalise.ESTE_ANO:
            inicio_ano = hoje.replace(month=1, day=1)
            return inicio_ano, hoje
        
        elif periodo == PeriodoAnalise.PERSONALIZADO:
            return data_inicio, data_fim
        
        return None, None
    
    def get_tarefas_base(self, nucleo=None, usuario=None, categoria=None, excluir_canceladas=True):
        """
        Retorna queryset base de tarefas respeitando permissões.
        
        IMPORTANTE: Para cálculo de produtividade, considera apenas tarefas onde
        o usuário é RESPONSÁVEL ou PARTICIPANTE, não onde é apenas o criador.
        
        Args:
            nucleo: Nucleo instance (opcional)
            usuario: User instance (opcional) - filtra por responsável/participante
            categoria: CategoriaTarefa instance (opcional)
            excluir_canceladas: Se True, exclui tarefas canceladas (padrão: True)
        
        Returns:
            QuerySet: Tarefas filtradas por permissão
        """
        from tarefas.models import Tarefa
        
        tarefas = Tarefa.objects.all()
        
        # Excluir tarefas canceladas da produtividade (por padrão)
        if excluir_canceladas:
            tarefas = tarefas.exclude(status=StatusTarefa.CANCELADA)
        
        # Filtrar por permissões (o que o usuário logado pode VER)
        if self.usuario.is_superuser or self.usuario.is_system_admin:
            pass
        
        elif self.usuario.papel in ['GERENTE', 'GERENTE_ADJUNTO']:
            pass
        
        elif self.usuario.papel == 'CHEFE_NUCLEO':
            # Apenas tarefas do seu núcleo
            tarefas = tarefas.filter(nucleo=self.usuario.nucleo)
        
        elif self.usuario.papel == 'AGENTE':
            # Apenas tarefas onde está envolvido (como responsável ou participante)
            tarefas = tarefas.filter(
                Q(responsavel=self.usuario) |
                Q(participantes=self.usuario)
            ).distinct()
        
        if nucleo:
            tarefas = tarefas.filter(nucleo=nucleo)
        
        # Filtrar por usuário específico (PRODUTIVIDADE = responsável ou participante)
        if usuario:
            tarefas = tarefas.filter(
                Q(responsavel=usuario) |
                Q(participantes=usuario)
            ).distinct()
            
        if categoria:
            tarefas = tarefas.filter(categoria=categoria)
        
        return tarefas
    
    def calcular_metricas_gerais(self, periodo, nucleo=None, usuario=None, categoria=None,
                                  data_inicio=None, data_fim=None):
        """
        Calcula todas as métricas gerais para o período.
        
        Args:
            periodo: String do período
            nucleo: Nucleo instance (opcional)
            usuario: User instance (opcional)
            categoria: CategoriaTarefa instance (opcional)
            data_inicio: Data inicial personalizada
            data_fim: Data final personalizada
        
        Returns:
            dict: Dicionário com todas as métricas principais
        """
        data_inicio, data_fim = self.get_periodo_datas(
            periodo, data_inicio, data_fim
        )
        
        tarefas = self.get_tarefas_base(nucleo=nucleo, usuario=usuario, categoria=categoria)
        
        # O período considera a data de criação da tarefa
        if data_inicio and data_fim:
            tarefas = tarefas.filter(
                criado_em__date__gte=data_inicio,
                criado_em__date__lte=data_fim
            )
        
        total_valido = tarefas.count()
        concluidas = tarefas.filter(status=StatusTarefa.CONCLUIDA).count()
        em_andamento = tarefas.filter(status=StatusTarefa.EM_ANDAMENTO).count()
        novas = tarefas.filter(status=StatusTarefa.NOVA).count()
        
        # Contar canceladas separadamente (sem excluir do queryset)
        tarefas_com_canceladas = self.get_tarefas_base(nucleo=nucleo, usuario=usuario, categoria=categoria, excluir_canceladas=False)
        if data_inicio and data_fim:
            tarefas_com_canceladas = tarefas_com_canceladas.filter(
                criado_em__date__gte=data_inicio,
                criado_em__date__lte=data_fim
            )
        canceladas = tarefas_com_canceladas.filter(status=StatusTarefa.CANCELADA).count()
        total = total_valido + canceladas
        
        # Tarefas atrasadas (não concluídas e prazo passou)
        hoje = timezone.now().date()
        atrasadas = tarefas.filter(
            Q(status=StatusTarefa.ATRASADA) |
            Q(prazo__lt=hoje, status__in=[StatusTarefa.NOVA, StatusTarefa.EM_ANDAMENTO])
        ).count()
        pendentes_no_prazo = _calcular_pendentes_no_prazo(
            total_valido,
            concluidas,
            atrasadas,
        )
        
        taxa_conclusao = (concluidas / total_valido * 100) if total_valido > 0 else 0
        taxa_atraso = (atrasadas / total_valido * 100) if total_valido > 0 else 0
        
        tarefas_concluidas = tarefas.filter(
            status=StatusTarefa.CONCLUIDA,
            data_conclusao__isnull=False
        )
        
        tempo_medio = None
        if tarefas_concluidas.exists():
            tempos = []
            for t in tarefas_concluidas:
                if t.data_inicio:
                    dias = (t.data_conclusao.date() - t.data_inicio).days
                    tempos.append(dias)
            
            if tempos:
                tempo_medio = sum(tempos) / len(tempos)
        
        # Média diária de conclusões nos dias corridos do período selecionado
        if data_inicio and data_fim:
            dias_periodo = (data_fim - data_inicio).days + 1
            produtividade_diaria = concluidas / dias_periodo if dias_periodo > 0 else 0
        else:
            produtividade_diaria = None
        
        urgentes = tarefas.filter(prioridade=PrioridadeTarefa.URGENTE).count()
        alta = tarefas.filter(prioridade=PrioridadeTarefa.ALTA).count()
        
        # Participação (apenas se usuário for especificado)
        total_responsavel = 0
        total_participante = 0
        if usuario:
            total_responsavel = tarefas.filter(responsavel=usuario).count()
            total_participante = tarefas.filter(participantes=usuario).count()
        
        return {
            'total_tarefas': total,
            'total_tarefas_validas': total_valido,
            'tarefas_concluidas': concluidas,
            'tarefas_em_andamento': em_andamento,
            'tarefas_criadas': novas,  # mantido por compatibilidade
            'tarefas_novas': novas,
            'tarefas_atrasadas': atrasadas,
            'tarefas_pendentes_no_prazo': pendentes_no_prazo,
            'tarefas_canceladas': canceladas,
            'taxa_conclusao': round(taxa_conclusao, 1),
            'taxa_atraso': round(taxa_atraso, 1),
            'tempo_medio_conclusao': round(tempo_medio, 1) if tempo_medio else None,
            'produtividade_diaria': round(produtividade_diaria, 2) if produtividade_diaria else None,
            'tarefas_urgentes': urgentes,
            'tarefas_alta_prioridade': alta,
            'total_responsavel': total_responsavel,
            'total_participante': total_participante,
        }
    
    def calcular_distribuicao_por_categoria(self, periodo, nucleo=None, 
                                            usuario=None, categoria=None, data_inicio=None, 
                                            data_fim=None):
        """
        Retorna distribuição de tarefas por categoria.
        
        Returns:
            list: Lista de dicionários com dados por categoria
        """
        data_inicio, data_fim = self.get_periodo_datas(
            periodo, data_inicio, data_fim
        )
        
        tarefas = self.get_tarefas_base(nucleo=nucleo, usuario=usuario, categoria=categoria)
        
        if data_inicio and data_fim:
            tarefas = tarefas.filter(
                criado_em__date__gte=data_inicio,
                criado_em__date__lte=data_fim
            )
        
        distribuicao = tarefas.values('categoria__id', 'categoria__nome', 'categoria__cor').annotate(
            total=Count('id', distinct=True),
            concluidas=Count('id', filter=Q(status=StatusTarefa.CONCLUIDA), distinct=True),
            em_andamento=Count('id', filter=Q(status=StatusTarefa.EM_ANDAMENTO), distinct=True),
            atrasadas=Count('id', filter=Q(status=StatusTarefa.ATRASADA) | Q(
                prazo__lt=timezone.now().date(),
                status__in=[StatusTarefa.NOVA, StatusTarefa.EM_ANDAMENTO]
            ), distinct=True)
        ).order_by('-total')
        
        return list(distribuicao)
    
    def calcular_distribuicao_por_status(self, periodo, nucleo=None, 
                                         usuario=None, data_inicio=None, 
                                         data_fim=None):
        """Distribuição por status para gráficos"""
        data_inicio, data_fim = self.get_periodo_datas(
            periodo, data_inicio, data_fim
        )
        
        tarefas = self.get_tarefas_base(nucleo=nucleo, usuario=usuario)
        
        if data_inicio and data_fim:
            tarefas = tarefas.filter(
                criado_em__date__gte=data_inicio,
                criado_em__date__lte=data_fim
            )
        
        distribuicao = tarefas.values('status').annotate(
            total=Count('id', distinct=True)
        )
        
        return {
            item['status']: item['total'] 
            for item in distribuicao
        }
    
    def calcular_evolucao_temporal(self, periodo, nucleo=None, usuario=None):
        """
        Calcula evolução de tarefas concluídas ao longo do tempo.
        
        Returns:
            list: Dados para gráfico de linha
        """
        data_inicio, data_fim = self.get_periodo_datas(periodo)
        
        if not data_inicio or not data_fim:
            return []
        
        tarefas = self.get_tarefas_base(nucleo=nucleo, usuario=usuario)
        tarefas = tarefas.filter(
            status=StatusTarefa.CONCLUIDA,
            data_conclusao__date__gte=data_inicio,
            data_conclusao__date__lte=data_fim
        )
        
        from django.db.models.functions import TruncDate
        
        evolucao = tarefas.annotate(
            dia=TruncDate('data_conclusao')
        ).values('dia').annotate(
            total=Count('id', distinct=True)
        ).order_by('dia')
        
        return list(evolucao)
    
    def calcular_ranking_usuarios(self, periodo, nucleo=None, limite=10):
        """
        Ranking de usuários mais produtivos.
        
        Returns:
            list: Lista ordenada por tarefas concluídas
        """
        from accounts.models import User
        
        data_inicio, data_fim = self.get_periodo_datas(periodo)
        
        tarefas = self.get_tarefas_base(nucleo=nucleo)
        
        if data_inicio and data_fim:
            tarefas = tarefas.filter(
                data_conclusao__date__gte=data_inicio,
                data_conclusao__date__lte=data_fim,
                status=StatusTarefa.CONCLUIDA
            )
        else:
            tarefas = tarefas.filter(status=StatusTarefa.CONCLUIDA)
        
        tarefas = tarefas.exclude(responsavel__isnull=True).exclude(responsavel__is_superuser=True)
        
        ranking = tarefas.values(
            'responsavel__id',
            'responsavel__matricula',
            'responsavel__nucleo__nome'
        ).annotate(
            total_concluidas=Count('id', distinct=True)
        ).order_by('-total_concluidas')[:limite]
        
        return list(ranking)
    
    def calcular_ranking_nucleos(self, periodo):
        """Ranking de núcleos; tarefas canceladas não entram no cálculo."""
        from tarefas.models import Tarefa
        
        if not permissions.pode_ver_todos_nucleos(self.usuario):
            return []
        
        data_inicio, data_fim = self.get_periodo_datas(periodo)
        
        # Base query - excluir canceladas
        tarefas = Tarefa.objects.exclude(status=StatusTarefa.CANCELADA)
        
        if data_inicio and data_fim:
            tarefas = tarefas.filter(
                data_conclusao__date__gte=data_inicio,
                data_conclusao__date__lte=data_fim,
                status=StatusTarefa.CONCLUIDA
            )
        else:
            tarefas = tarefas.filter(status=StatusTarefa.CONCLUIDA)
        
        total_por_nucleo = Tarefa.objects.exclude(
            status=StatusTarefa.CANCELADA
        ).values('nucleo__id').annotate(
            total=Count('id', distinct=True)
        )
        
        totais = {item['nucleo__id']: item['total'] for item in total_por_nucleo}
        
        ranking = tarefas.values(
            'nucleo__id',
            'nucleo__nome',
            'nucleo__sigla'
        ).annotate(
            total_concluidas=Count('id', distinct=True)
        ).order_by('-total_concluidas')
        
        resultado = []
        for item in ranking:
            nucleo_id = item['nucleo__id']
            total = totais.get(nucleo_id, 0)
            taxa = (item['total_concluidas'] / total * 100) if total > 0 else 0
            
            resultado.append({
                'nucleo__id': nucleo_id,
                'nucleo__nome': item['nucleo__nome'],
                'nucleo__sigla': item['nucleo__sigla'],
                'total_concluidas': item['total_concluidas'],
                'taxa_conclusao': round(taxa, 1)
            })
        
        return resultado
    
    def calcular_carga_trabalho_nucleo(self, nucleo):
        """
        Calcula carga de trabalho do núcleo.
        
        Returns:
            list: Distribuição de tarefas ativas por usuário
        """
        from tarefas.models import Tarefa
        
        tarefas_ativas = Tarefa.objects.filter(
            nucleo=nucleo,
            status__in=[StatusTarefa.NOVA, StatusTarefa.EM_ANDAMENTO, StatusTarefa.ATRASADA]
        ).exclude(responsavel__isnull=True)
        
        distribuicao = tarefas_ativas.values(
            'responsavel__id',
            'responsavel__matricula'
        ).annotate(
            tarefas_ativas=Count('id', distinct=True),
            urgentes=Count('id', filter=Q(prioridade=PrioridadeTarefa.URGENTE), distinct=True),
            atrasadas=Count('id', filter=Q(prazo__lt=timezone.now().date()), distinct=True)
        ).order_by('-tarefas_ativas')
        
        return list(distribuicao)
    
    def pode_ver_nucleo(self, nucleo):
        """Verifica se usuário pode ver dados do núcleo"""
        return permissions.pode_ver_nucleo(self.usuario, nucleo)
    
    def pode_ver_usuario(self, usuario_alvo):
        """Verifica se pode ver dados de outro usuário"""
        return permissions.pode_ver_usuario(self.usuario, usuario_alvo)
    
    def pode_ver_todos_nucleos(self):
        """Verifica se pode ver comparação entre núcleos"""
        return permissions.pode_ver_todos_nucleos(self.usuario)
