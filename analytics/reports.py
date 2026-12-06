import csv
from io import BytesIO, StringIO
from django.http import HttpResponse
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from tarefas.models import Tarefa, StatusTarefa

class RelatorioGenerator:
    @staticmethod
    def gerar_pdf_nucleo(nucleo, metricas, ranking_usuarios, periodo_str):
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4)
        elements = []
        styles = getSampleStyleSheet()
        
        elements.append(Paragraph(f"Relatório de Produtividade: {nucleo.nome}", styles['Title']))
        elements.append(Paragraph(f"Período: {periodo_str}", styles['Normal']))
        elements.append(Spacer(1, 20))
        
        elements.append(Paragraph("Resumo de Métricas", styles['Heading2']))
        data_resumo = [
            ["Total de Tarefas", metricas['total_tarefas']],
            ["Concluídas", metricas['tarefas_concluidas']],
            ["Taxa de Conclusão", f"{metricas['taxa_conclusao']}%"],
            ["Atrasadas", metricas['tarefas_atrasadas']]
        ]
        t = Table(data_resumo, colWidths=[200, 100])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (0,-1), colors.lightgrey),
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('ALIGN', (1,0), (1,-1), 'CENTER')
        ]))
        elements.append(t)
        elements.append(Spacer(1, 20))
        
        elements.append(Paragraph("Desempenho por Usuário", styles['Heading2']))
        data_ranking = [["Usuário", "Tarefas Concluídas"]]
        
        # Buscar nomes completos via modelo User
        from accounts.models import User
        for u in ranking_usuarios:
            try:
                user = User.objects.get(id=u['responsavel__id'])
                nome = user.get_full_name() or user.matricula
            except User.DoesNotExist:
                nome = u.get('responsavel__matricula', 'Desconhecido')
            data_ranking.append([nome, u['total_concluidas']])
            
        t_rank = Table(data_ranking, colWidths=[200, 100])
        t_rank.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.cadetblue),
            ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('ALIGN', (1,0), (1,-1), 'CENTER')
        ]))
        elements.append(t_rank)
        
        doc.build(elements)
        buffer.seek(0)
        return buffer

    @staticmethod
    def gerar_csv_relatorio(titulo, periodo, inicio, fim, metricas, tarefas):
        from django.utils import timezone

        def seguro(valor):
            texto = str(valor) if valor is not None else ''
            return "'" + texto if texto.lstrip().startswith(('=', '+', '-', '@')) else texto

        def data(valor):
            if not valor:
                return ''
            if hasattr(valor, 'hour'):
                return timezone.localtime(valor).strftime('%d/%m/%Y %H:%M')
            return valor.strftime('%d/%m/%Y')

        output = StringIO()
        writer = csv.writer(output, delimiter=';')
        writer.writerow([seguro(titulo)])
        writer.writerow(['Período', periodo, data(inicio), data(fim)])
        writer.writerow(['Critério do período', 'Data de criação da tarefa'])
        writer.writerow(['Taxas', 'Calculadas sobre tarefas válidas, excluindo canceladas'])
        writer.writerow([])
        writer.writerow(['Métrica', 'Valor'])
        rotulos = {
            'total_tarefas': 'Total de tarefas', 'total_tarefas_validas': 'Tarefas válidas',
            'tarefas_concluidas': 'Concluídas', 'tarefas_novas': 'Novas',
            'tarefas_em_andamento': 'Em andamento', 'tarefas_atrasadas': 'Atrasadas',
            'tarefas_pendentes_no_prazo': 'Pendentes no prazo', 'tarefas_canceladas': 'Canceladas',
            'taxa_conclusao': 'Taxa de conclusão (%)', 'taxa_atraso': 'Taxa de atraso (%)',
            'tempo_medio_conclusao': 'Tempo médio de conclusão (dias)',
            'produtividade_diaria': 'Produtividade diária (tarefas/dia)',
            'tarefas_urgentes': 'Urgentes', 'tarefas_alta_prioridade': 'Alta prioridade',
        }
        for chave, rotulo in rotulos.items():
            valor = metricas[chave]
            writer.writerow([rotulo, str(valor).replace('.', ',') if valor is not None else 'Não disponível'])
        writer.writerow([])
        writer.writerow(['Detalhamento das tarefas'])
        writer.writerow(['ID', 'Título', 'Descrição', 'Núcleo', 'Categoria', 'Responsável',
                         'Participantes', 'Status', 'Prioridade', 'Criação', 'Início previsto',
                         'Início real', 'Prazo', 'Conclusão', 'Em atraso', 'Observações'])
        for t in tarefas:
            writer.writerow([seguro(v) for v in [
                t.id, t.titulo, t.descricao, t.nucleo.nome, t.categoria.nome,
                t.responsavel.get_full_name(), ', '.join(u.get_full_name() for u in t.participantes.all()),
                t.get_status_display(), t.get_prioridade_display(), data(t.criado_em),
                data(t.data_inicio), data(t.data_inicio_real), data(t.prazo), data(t.data_conclusao),
                'Sim' if t.esta_atrasada() else 'Não', t.observacoes,
            ]])
        return output.getvalue()
