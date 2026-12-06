"""
Modelo de registro de auditoria geral do SGPG.

Registra todas as ações dos usuários: login, logout, criações,
edições, exclusões e consultas (abertura de páginas).
"""
from django.db import models
from django.conf import settings


class AcaoAuditoria(models.TextChoices):
    LOGIN         = "LOGIN",     "Login"
    LOGOUT        = "LOGOUT",    "Logout"
    CRIACAO       = "CRIACAO",   "Criação"
    EDICAO        = "EDICAO",    "Edição"
    EXCLUSAO      = "EXCLUSAO",  "Exclusão"
    ACESSO        = "ACESSO",    "Acesso"
    CONSULTA      = "CONSULTA",  "Consulta"
    ERRO_ACESSO   = "ERRO",      "Erro de Acesso"


class ModuloAuditoria(models.TextChoices):
    SISTEMA       = "sistema",       "Sistema"
    ACCOUNTS      = "accounts",      "Usuários"
    CATEGORIAS    = "categorias",    "Categorias"
    ORGANIZACAO   = "organizacao",   "Núcleos"
    TAREFAS       = "tarefas",       "Tarefas"
    NOTIFICACOES  = "notificacoes",  "Notificações"
    ANALYTICS     = "analytics",     "Analytics"
    OUTRO         = "outro",         "Outro"


class RegistroAuditoria(models.Model):
    """
    Registro de auditoria de ações de usuários no sistema.
    """
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="Usuário",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="registros_auditoria",
    )
    # Guardamos o texto mesmo se o usuário for deletado
    usuario_texto = models.CharField(
        "Usuário (texto)",
        max_length=200,
        blank=True,
        default="",
        help_text="Matrícula/nome do usuário, preservado mesmo após exclusão.",
    )
    data_hora = models.DateTimeField(
        "Data/Hora",
        auto_now_add=True,
        db_index=True,
    )
    ip = models.GenericIPAddressField(
        "Endereço IP",
        null=True,
        blank=True,
    )
    user_agent = models.TextField(
        "Navegador / Dispositivo",
        blank=True,
        default="",
    )
    sessao_id = models.CharField(
        "ID da Sessão",
        max_length=64,
        blank=True,
        default="",
    )
    modulo = models.CharField(
        "Módulo",
        max_length=30,
        choices=ModuloAuditoria.choices,
        default=ModuloAuditoria.OUTRO,
        db_index=True,
    )
    acao = models.CharField(
        "Ação",
        max_length=20,
        choices=AcaoAuditoria.choices,
        db_index=True,
    )
    descricao = models.TextField(
        "Descrição",
        blank=True,
        default="",
        help_text="Descrição legível da ação realizada.",
    )
    objeto_tipo = models.CharField(
        "Tipo do Objeto",
        max_length=100,
        blank=True,
        default="",
        help_text="Nome do modelo afetado (ex: Tarefa, CategoriaTarefa).",
    )
    objeto_id = models.PositiveIntegerField(
        "ID do Objeto",
        null=True,
        blank=True,
    )
    objeto_repr = models.CharField(
        "Representação do Objeto",
        max_length=500,
        blank=True,
        default="",
        help_text="Texto identificador do objeto (ex: título da tarefa).",
    )
    dados_extras = models.JSONField(
        "Dados Extras",
        null=True,
        blank=True,
        help_text="Dados adicionais em formato JSON (campos alterados, valores anteriores/novos, etc.).",
    )

    class Meta:
        verbose_name = "Registro de Auditoria"
        verbose_name_plural = "Registros de Auditoria"
        ordering = ("-data_hora",)
        indexes = [
            models.Index(fields=["data_hora", "usuario"]),
            models.Index(fields=["modulo", "acao"]),
        ]

    def __str__(self):
        usuario_str = self.usuario_texto or (str(self.usuario) if self.usuario else "Anônimo")
        return f"[{self.data_hora:%d/%m/%Y %H:%M}] {usuario_str} — {self.get_acao_display()} ({self.modulo})"
