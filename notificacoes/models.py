from django.db import models
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from .constants import TipoNotificacao, CategoriaNotificacao
from .managers import NotificacaoManager

class Notificacao(models.Model):
    """
    Registro de notificações para usuários.
    
    Cada notificação representa um evento específico que requer
    a atenção do usuário (nova tarefa, comentário, prazo, etc.)
    """
    
    usuario = models.ForeignKey(
        'accounts.User',
        on_delete=models.CASCADE,
        related_name='notificacoes',
        verbose_name='Usuário'
    )
    
    tipo = models.CharField(
        'Tipo',
        max_length=50,
        choices=TipoNotificacao.choices
    )
    
    categoria = models.CharField(
        'Categoria',
        max_length=20,
        choices=CategoriaNotificacao.choices
    )
    
    titulo = models.CharField('Título', max_length=200)
    mensagem = models.TextField('Mensagem')
    
    link_url = models.CharField(
        'URL',
        max_length=500,
        blank=True,
        help_text='URL para onde a notificação direciona'
    )
    
    # Referências (Generic Foreign Key para flexibilidade)
    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )
    object_id = models.PositiveIntegerField(null=True, blank=True)
    content_object = GenericForeignKey('content_type', 'object_id')
    
    lida = models.BooleanField('Lida', default=False)
    lida_em = models.DateTimeField('Lida em', null=True, blank=True)
    
    created_at = models.DateTimeField('Criada em', auto_now_add=True)
    
    objects = NotificacaoManager()
    
    class Meta:
        verbose_name = 'Notificação'
        verbose_name_plural = 'Notificações'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['usuario', '-created_at']),
            models.Index(fields=['usuario', 'lida', '-created_at']),
            models.Index(fields=['tipo', 'categoria']),
        ]
    
    def __str__(self):
        return f"{self.titulo} - {self.usuario.username}"
    
    def marcar_como_lida(self):
        """Marca notificação como lida"""
        if not self.lida:
            self.lida = True
            self.lida_em = timezone.now()
            self.save(update_fields=['lida', 'lida_em'])
    
    def marcar_como_nao_lida(self):
        """Marca notificação como não lida"""
        if self.lida:
            self.lida = False
            self.lida_em = None
            self.save(update_fields=['lida', 'lida_em'])
    
    @property
    def icone(self):
        """Retorna ícone SVG baseado na categoria"""
        icones = {
            CategoriaNotificacao.TAREFA: '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" viewBox="0 0 16 16"><path d="M12 0H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V2a2 2 0 0 0-2-2zM5 4h6a.5.5 0 0 1 0 1H5a.5.5 0 0 1 0-1zm-.5 2.5A.5.5 0 0 1 5 6h6a.5.5 0 0 1 0 1H5a.5.5 0 0 1-.5-.5zM5 8h6a.5.5 0 0 1 0 1H5a.5.5 0 0 1 0-1zm0 2h3a.5.5 0 0 1 0 1H5a.5.5 0 0 1 0-1z"/></svg>',
            CategoriaNotificacao.COMENTARIO: '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" viewBox="0 0 16 16"><path d="M2 0a2 2 0 0 0-2 2v12.793a.5.5 0 0 0 .854.353l2.853-2.853A1 1 0 0 1 4.414 12H14a2 2 0 0 0 2-2V2a2 2 0 0 0-2-2H2z"/></svg>',
            CategoriaNotificacao.NUCLEO: '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" viewBox="0 0 16 16"><path d="M15 14s1 0 1-1-1-4-5-4-5 3-5 4 1 1 1 1h8zm-7.978-1A.261.261 0 0 1 7 12.996c.001-.264.167-1.03.76-1.72C8.312 10.629 9.282 10 11 10c1.717 0 2.687.63 3.24 1.276.593.69.758 1.457.76 1.72l-.008.002a.274.274 0 0 1-.014.002H7.022zM11 7a2 2 0 1 0 0-4 2 2 0 0 0 0 4zm3-2a3 3 0 1 1-6 0 3 3 0 0 1 6 0zM6.936 9.28a5.88 5.88 0 0 0-1.23-.247A7.35 7.35 0 0 0 5 9c-4 0-5 3-5 4 0 .667.333 1 1 1h4.216A2.238 2.238 0 0 1 5 13c0-1.01.377-2.042 1.09-2.904.243-.294.526-.569.846-.816zM4.92 10A5.493 5.493 0 0 0 4 13H1c0-.26.164-1.03.76-1.724.545-.636 1.492-1.256 3.16-1.275zM1.5 5.5a3 3 0 1 1 6 0 3 3 0 0 1-6 0zm3-2a2 2 0 1 0 0 4 2 2 0 0 0 0-4z"/></svg>',
            CategoriaNotificacao.SISTEMA: '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" fill="currentColor" viewBox="0 0 16 16"><path d="M8 16a2 2 0 0 0 2-2H6a2 2 0 0 0 2 2zM8 1.918l-.797.161A4.002 4.002 0 0 0 4 6c0 .628-.134 2.197-.459 3.742-.16.767-.376 1.566-.663 2.258h10.244c-.287-.692-.502-1.49-.663-2.258C12.134 8.197 12 6.628 12 6a4.002 4.002 0 0 0-3.203-3.92L8 1.917z"/></svg>',
        }
        return icones.get(self.categoria, '')
    
    @property
    def cor_badge(self):
        """Retorna cor do badge baseado na categoria"""
        cores = {
            CategoriaNotificacao.TAREFA: 'primary',
            CategoriaNotificacao.COMENTARIO: 'success',
            CategoriaNotificacao.NUCLEO: 'warning',
            CategoriaNotificacao.SISTEMA: 'secondary',
        }
        return cores.get(self.categoria, 'secondary')


class PreferenciasNotificacao(models.Model):
    """
    Preferências do usuário para recebimento de notificações.
    
    Permite que cada usuário escolha quais tipos de notificações
    deseja receber.
    """
    
    usuario = models.OneToOneField(
        'accounts.User',
        on_delete=models.CASCADE,
        related_name='preferencias_notificacao',
        verbose_name='Usuário'
    )
    
    notificar_tarefas = models.BooleanField(
        'Notificações de tarefas',
        default=True,
        help_text='Novas atribuições, alterações de status, prazos'
    )
    
    notificar_comentarios = models.BooleanField(
        'Notificações de comentários',
        default=True,
        help_text='Novos comentários em suas tarefas'
    )
    
    notificar_nucleo = models.BooleanField(
        'Notificações do núcleo',
        default=True,
        help_text='Alterações no núcleo e equipe'
    )
    
    notificar_sistema = models.BooleanField(
        'Notificações do sistema',
        default=True,
        help_text='Avisos importantes do sistema'
    )
    
    # Tipos específicos de tarefas
    notificar_tarefa_atribuida = models.BooleanField(
        'Tarefa atribuída',
        default=True
    )
    
    notificar_prazo_proximo = models.BooleanField(
        'Prazos próximos',
        default=True,
        help_text='Avisos quando tarefas estão próximas do prazo'
    )
    
    notificar_tarefa_atrasada = models.BooleanField(
        'Tarefas atrasadas',
        default=True
    )
    
    # Email (futuro)
    email_notificacoes = models.BooleanField(
        'Enviar por email',
        default=False,
        help_text='Receber notificações importantes por email'
    )
    
    email_resumo_diario = models.BooleanField(
        'Resumo diário',
        default=False,
        help_text='Receber resumo diário de notificações por email'
    )
    
    notificacoes_por_pagina = models.IntegerField(
        'Notificações por página',
        default=20,
        choices=[
            (10, '10 notificações'),
            (20, '20 notificações'),
            (30, '30 notificações'),
            (50, '50 notificações'),
            (100, '100 notificações'),
        ],
        help_text='Quantidade de notificações exibidas por página'
    )
    
    created_at = models.DateTimeField('Criada em', auto_now_add=True)
    updated_at = models.DateTimeField('Atualizada em', auto_now=True)
    
    class Meta:
        verbose_name = 'Preferências de Notificação'
        verbose_name_plural = 'Preferências de Notificação'
    
    def __str__(self):
        return f"Preferências de {self.usuario.username}"
    
    def aceita_categoria(self, categoria):
        """Verifica se usuário aceita notificações da categoria"""
        mapa = {
            CategoriaNotificacao.TAREFA: self.notificar_tarefas,
            CategoriaNotificacao.COMENTARIO: self.notificar_comentarios,
            CategoriaNotificacao.NUCLEO: self.notificar_nucleo,
            CategoriaNotificacao.SISTEMA: self.notificar_sistema,
        }
        return mapa.get(categoria, True)
