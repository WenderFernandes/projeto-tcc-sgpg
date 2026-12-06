"""Geração do Relatório Institucional de Produtividade em PDF."""

from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


PAGE_WIDTH, PAGE_HEIGHT = A4
PAGE_MARGIN = 1 * cm
CONTENT_WIDTH = PAGE_WIDTH - (2 * PAGE_MARGIN)


def _texto(valor, padrao='-'):
    if valor is None or valor == '':
        return padrao
    return escape(str(valor))


class _CanvasNumerado(canvas.Canvas):
    """Canvas que inclui rodapé institucional com Página X de Y."""

    def __init__(self, *args, periodo_label='', data_extracao=None, **kwargs):
        super().__init__(*args, **kwargs)
        self._estados_paginas = []
        self.periodo_label = periodo_label
        self.data_extracao = data_extracao or timezone.now()

    def showPage(self):
        self._estados_paginas.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_paginas = len(self._estados_paginas)
        for estado in self._estados_paginas:
            self.__dict__.update(estado)
            codigo_conteudo = self._code
            self._code = []
            self._desenhar_rodape(total_paginas)
            codigo_rodape = self._code
            self._code = codigo_rodape + codigo_conteudo
            super().showPage()
        super().save()

    def _desenhar_rodape(self, total_paginas):
        y_linha = 1.15 * cm
        y_texto = 0.78 * cm
        self.saveState()
        self.setStrokeColor(colors.HexColor('#999999'))
        self.setLineWidth(0.5)
        self.line(PAGE_MARGIN, y_linha, PAGE_WIDTH - PAGE_MARGIN, y_linha)
        self.setFillColor(colors.HexColor('#333333'))
        self.setFont('Helvetica', 7)
        emissao = self.data_extracao.strftime('%d/%m/%Y %H:%M')
        centro = (
            f'GEI - SESDEC/RO | SGPG | Período: {self.periodo_label} '
            f'| Emissão: {emissao} | Página {self._pageNumber} de {total_paginas}'
        )
        self.setFont('Helvetica-Bold', 7)
        self.drawCentredString(PAGE_WIDTH / 2, y_texto, centro)
        self.restoreState()


def _estilos():
    estilos = getSampleStyleSheet()
    estilos.add(ParagraphStyle(
        name='ReportTitle',
        parent=estilos['Title'],
        fontName='Helvetica-Bold',
        fontSize=18,
        leading=21,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#1a202c'),
        spaceAfter=5,
    ))
    estilos.add(ParagraphStyle(
        name='ReportSubtitle',
        parent=estilos['Normal'],
        fontSize=10,
        leading=12,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#4a5568'),
        spaceAfter=4,
    ))
    estilos.add(ParagraphStyle(
        name='ReportMeta',
        parent=estilos['Normal'],
        fontSize=8,
        leading=10,
        alignment=TA_CENTER,
        textColor=colors.HexColor('#4a5568'),
    ))
    estilos.add(ParagraphStyle(
        name='Section',
        parent=estilos['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=12,
        leading=14,
        textColor=colors.black,
        leftIndent=7,
    ))
    estilos.add(ParagraphStyle(
        name='Cell',
        parent=estilos['Normal'],
        fontSize=7,
        leading=8.5,
        alignment=TA_LEFT,
    ))
    estilos.add(ParagraphStyle(
        name='CellCenter',
        parent=estilos['Cell'],
        alignment=TA_CENTER,
    ))
    estilos.add(ParagraphStyle(
        name='CellRight',
        parent=estilos['Cell'],
        alignment=TA_RIGHT,
    ))
    estilos.add(ParagraphStyle(
        name='CellBold',
        parent=estilos['Cell'],
        fontName='Helvetica-Bold',
    ))
    estilos.add(ParagraphStyle(
        name='Note',
        parent=estilos['Normal'],
        fontSize=7,
        leading=9,
        textColor=colors.HexColor('#4a5568'),
    ))
    return estilos


def _p(valor, estilo):
    return Paragraph(_texto(valor, ''), estilo)


def _titulo_secao(texto, estilos):
    tabela = Table(
        [[Paragraph(escape(texto), estilos['Section'])]],
        colWidths=[CONTENT_WIDTH],
    )
    tabela.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#eeeeee')),
        ('LINEBEFORE', (0, 0), (0, -1), 3, colors.black),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
    ]))
    return KeepTogether([Spacer(1, 10), tabela, Spacer(1, 8)])


def _estilo_tabela(cabecalho=True, total_coluna=None):
    comandos = [
        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
    ]
    if cabecalho:
        comandos.extend([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#eeeeee')),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ])
    if total_coluna is not None:
        comandos.extend([
            ('BACKGROUND', (total_coluna, 1), (total_coluna, -1), colors.HexColor('#edf2f7')),
            ('FONTNAME', (total_coluna, 1), (total_coluna, -1), 'Helvetica-Bold'),
        ])
    return TableStyle(comandos)


def _cabecalho_relatorio(contexto, estilos):
    itens = [Paragraph('SGPG — Relatório de produtividade', estilos['ReportSubtitle'])]
    logo = Path(settings.BASE_DIR) / 'static' / 'images' / 'logo_gei_final.png'
    if logo.exists():
        imagem = Image(str(logo), width=1.55 * cm, height=1.55 * cm)
        imagem.hAlign = 'CENTER'
        itens.extend([imagem, Spacer(1, 5)])
    itens.extend([
        Paragraph(
            _texto(contexto.get('titulo_relatorio'), 'Relatório Institucional de Produtividade').upper(),
            estilos['ReportTitle'],
        ),
        Paragraph(
            _texto(contexto.get('subtitulo_relatorio'), 'Sistema de Gestão de Produtividade da Gerência - SGPG'),
            estilos['ReportSubtitle'],
        ),
    ])
    nucleo = contexto.get('nucleo_filtro')
    nucleo_nome = getattr(nucleo, 'nome', None) or 'Todos / Geral'
    emissao = contexto['data_extracao'].strftime('%d/%m/%Y %H:%M')
    meta = (
        f"<b>Período:</b> {_texto(contexto.get('periodo_label'))} | "
        f"<b>Núcleo:</b> {_texto(nucleo_nome)} | "
        f"<b>Emissão:</b> {emissao}"
    )
    itens.extend([
        Paragraph(meta, estilos['ReportMeta']),
        Spacer(1, 8),
        Table([['']], colWidths=[CONTENT_WIDTH], rowHeights=[1], style=[
            ('BACKGROUND', (0, 0), (-1, -1), colors.black),
        ]),
    ])
    return itens


def _resumo(contexto, estilos):
    resumo = contexto['resumo_global']
    titulo = f"1. Resumo Executivo ({contexto.get('resumo_label') or 'Global'})"
    cabecalho = ['Concluídas', 'Em andamento', 'Atrasadas', 'Canceladas', 'Taxa de resolutividade', 'Tempo médio (dias)', 'Total válido']
    valores = [
        resumo.get('tarefas_concluidas', 0),
        resumo.get('tarefas_em_andamento', 0),
        resumo.get('tarefas_atrasadas', 0),
        resumo.get('tarefas_canceladas', 0),
        f"{resumo.get('taxa_conclusao', 0)}%",
        resumo.get('tempo_medio_conclusao') or '-',
        resumo.get('total_tarefas_validas', resumo.get('total_tarefas', 0)),
    ]
    dados = [
        [_p(item, estilos['CellCenter']) for item in cabecalho],
        [_p(item, estilos['CellCenter']) for item in valores],
    ]
    tabela = Table(dados, colWidths=[62, 68, 55, 60, 105, 92, 96])
    tabela.setStyle(_estilo_tabela(total_coluna=6))
    return [_titulo_secao(titulo, estilos), tabela]


def _detalhamento_nucleos(contexto, estilos):
    itens = []
    dados_nucleos = contexto.get('dados_nucleos') or []
    if not dados_nucleos:
        return itens
    itens.append(_titulo_secao('2. Detalhamento por Núcleo', estilos))
    cabecalho = [
        'Núcleo', 'Concluídas', 'Pendentes no prazo', 'Em atraso',
        '% conclusão', 'Tempo médio (dias)', 'Média conclusões/dia', 'Total',
    ]
    dados = [[_p(item, estilos['CellCenter']) for item in cabecalho]]
    for item in dados_nucleos:
        nucleo = (
            f"<b>{_texto(item.get('nucleo_nome'), '')}</b><br/>"
            f"<font color='#718096'>{_texto(item.get('nucleo_sigla'), '')}</font>"
        )
        dados.append([
            Paragraph(nucleo, estilos['Cell']),
            _p(item.get('tarefas_concluidas', 0), estilos['CellCenter']),
            _p(item.get('tarefas_pendentes_no_prazo', 0), estilos['CellCenter']),
            _p(item.get('tarefas_atrasadas', 0), estilos['CellCenter']),
            _p(f"{item.get('taxa_conclusao', 0)}%", estilos['CellCenter']),
            _p(item.get('tempo_medio_conclusao') or '-', estilos['CellCenter']),
            _p(item.get('produtividade_diaria') or '-', estilos['CellCenter']),
            _p(item.get('total_tarefas', 0), estilos['CellCenter']),
        ])
    tabela = Table(
        dados,
        colWidths=[130, 52, 62, 48, 57, 70, 75, 44],
        repeatRows=1,
    )
    tabela.setStyle(_estilo_tabela(total_coluna=7))
    itens.extend([
        tabela,
        Spacer(1, 5),
        Paragraph(
            'Total = Concluídas + Pendentes no prazo + Em atraso. Demandas canceladas não são consideradas.',
            estilos['Note'],
        ),
    ])
    return itens


def _produtividade_individual(contexto, estilos):
    itens = []
    agentes = contexto.get('dados_agentes') or []
    if not agentes:
        return itens
    itens.append(_titulo_secao('3. Produtividade Individual', estilos))
    cabecalho = [
        'Servidor', 'Resp.', 'Part.', 'Concluídas', 'Pendentes no prazo',
        'Em atraso', '% conclusão', 'Total',
    ]
    dados = [[_p(item, estilos['CellCenter']) for item in cabecalho]]
    for item in agentes:
        servidor = (
            f"<b>{_texto(item.get('agente_nome'), '')}</b><br/>"
            f"<font color='#718096'>{_texto(item.get('agente_matricula'), '')}</font>"
        )
        dados.append([
            Paragraph(servidor, estilos['Cell']),
            _p(item.get('total_responsavel', 0), estilos['CellCenter']),
            _p(item.get('total_participante', 0), estilos['CellCenter']),
            _p(item.get('tarefas_concluidas', 0), estilos['CellCenter']),
            _p(item.get('tarefas_pendentes_no_prazo', 0), estilos['CellCenter']),
            _p(item.get('tarefas_atrasadas', 0), estilos['CellCenter']),
            _p(f"{item.get('taxa_conclusao', 0)}%", estilos['CellCenter']),
            _p(item.get('total_tarefas', 0), estilos['CellCenter']),
        ])
    tabela = Table(
        dados,
        colWidths=[135, 43, 43, 62, 70, 55, 75, 55],
        repeatRows=1,
    )
    tabela.setStyle(_estilo_tabela(total_coluna=7))
    itens.extend([tabela])
    return itens


def _detalhamento_categorias(contexto, estilos):
    agentes = contexto.get('dados_agentes') or []
    if not agentes:
        return []
    itens = [
        _titulo_secao('4. Detalhamento por Categoria (Individual)', estilos),
        Paragraph(
            'São exibidas somente as categorias com demandas no período selecionado.',
            estilos['Note'],
        ),
        Spacer(1, 6),
    ]
    for agente in agentes:
        categorias = agente.get('categorias_com_movimento') or []
        nome = _texto(agente.get('agente_nome'), '')
        matricula = _texto(agente.get('agente_matricula'), '')
        dados = [[
            Paragraph(
                f'<b>{nome}</b>  <font color="#718096">Matrícula: {matricula}</font>',
                estilos['Cell'],
            ),
            '',
        ], [
            _p('Categoria', estilos['CellBold']),
            _p('Quantidade', estilos['CellCenter']),
        ]]
        if categorias:
            for categoria in categorias:
                dados.append([
                    _p(categoria.get('nome'), estilos['Cell']),
                    _p(categoria.get('total', 0), estilos['CellCenter']),
                ])
        else:
            dados.append([_p('Sem demandas no período.', estilos['Cell']), _p('-', estilos['CellCenter'])])
        dados.append([
            _p('Total do servidor', estilos['CellBold']),
            _p(agente.get('total_tarefas', 0), estilos['CellCenter']),
        ])
        tabela = Table(dados, colWidths=[CONTENT_WIDTH - 95, 95], repeatRows=2)
        tabela.setStyle(TableStyle([
            ('SPAN', (0, 0), (-1, 0)),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('BACKGROUND', (0, 0), (-1, 1), colors.HexColor('#eeeeee')),
            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#eeeeee')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('LEFTPADDING', (0, 0), (-1, -1), 4),
            ('RIGHTPADDING', (0, 0), (-1, -1), 4),
        ]))
        itens.extend([tabela, Spacer(1, 7)])
    return itens


def _distribuicao_tematica(contexto, estilos):
    categorias = contexto.get('dist_categorias') or []
    if not categorias:
        return []
    itens = [_titulo_secao('5. Distribuição Temática (Categorias)', estilos)]
    cabecalho = ['Categoria', 'Qtd. demandas', '% do total', 'Concluídas']
    dados = [[_p(item, estilos['CellCenter']) for item in cabecalho]]
    for categoria in categorias:
        percentual = categoria.get('percentual', 0)
        dados.append([
            _p(categoria.get('categoria__nome') or 'Sem Categoria', estilos['Cell']),
            _p(categoria.get('total', 0), estilos['CellCenter']),
            _p(f'{percentual:.1f}%'.replace('.', ','), estilos['CellCenter']),
            _p(categoria.get('concluidas', 0), estilos['CellCenter']),
        ])
    tabela = Table(dados, colWidths=[320, 78, 72, 68], repeatRows=1)
    tabela.setStyle(_estilo_tabela())
    itens.append(tabela)
    return itens


def gerar_pdf_relatorio_produtividade(contexto):
    """Retorna resposta HTTP com o relatório completo em PDF para download."""
    buffer = BytesIO()
    data_extracao = contexto.get('data_extracao') or timezone.now()
    periodo_label = str(contexto.get('periodo_label') or '')

    def canvas_numerado(*args, **kwargs):
        return _CanvasNumerado(
            *args,
            periodo_label=periodo_label,
            data_extracao=data_extracao,
            **kwargs,
        )

    documento = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=PAGE_MARGIN,
        leftMargin=PAGE_MARGIN,
        topMargin=0.8 * cm,
        bottomMargin=1.55 * cm,
        title='Relatório Institucional de Produtividade',
        author='SGPG - Gerência de Estratégia e Inteligência',
    )
    estilos = _estilos()
    elementos = []
    elementos.extend(_cabecalho_relatorio(contexto, estilos))
    elementos.extend(_resumo(contexto, estilos))
    elementos.extend(_detalhamento_nucleos(contexto, estilos))
    elementos.extend(_produtividade_individual(contexto, estilos))
    elementos.extend(_detalhamento_categorias(contexto, estilos))
    elementos.extend(_distribuicao_tematica(contexto, estilos))
    documento.build(elementos, canvasmaker=canvas_numerado)

    nome = f"relatorio_produtividade_{data_extracao:%Y%m%d_%H%M}.pdf"
    resposta = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    resposta['Content-Disposition'] = f'attachment; filename="{nome}"'
    resposta['Content-Length'] = len(resposta.content)
    return resposta
