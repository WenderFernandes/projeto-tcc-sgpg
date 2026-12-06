from django.db import models
from django.core.exceptions import ValidationError


class Nucleo(models.Model):
    """Núcleo que compõe a Gerência."""

    nome = models.CharField(
        "Nome do Núcleo",
        max_length=100,
        help_text="Nome completo do núcleo dentro da gerência.",
    )

    sigla = models.CharField(
        "Sigla",
        max_length=20,
        blank=True,
        null=True,
        help_text="Sigla utilizada para identificar o núcleo (opcional).",
    )

    descricao = models.TextField(
        "Descrição",
        blank=True,
        null=True,
        help_text="Descrição resumida das responsabilidades do núcleo.",
    )
    
    chefe = models.OneToOneField(
        "accounts.User",
        verbose_name="Chefe do Núcleo",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="nucleo_chefiado",
        help_text="Usuário que chefia este núcleo.",
    )

    ativo = models.BooleanField(
        "Ativo",
        default=True,
        help_text="Define se o núcleo está ativo para uso no SGPG.",
    )

    class Meta:
        verbose_name = "Núcleo"
        verbose_name_plural = "Núcleos"
        ordering = ("nome",)
        indexes = [
            models.Index(fields=['nome'], name='nucleo_nome_idx'),
            models.Index(fields=['ativo'], name='nucleo_ativo_idx'),
            models.Index(fields=['chefe'], name='nucleo_chefe_idx'),
        ]

    def __str__(self) -> str:
        """
        Retorna uma representação amigável do núcleo.

        Se houver sigla, exibe "SIGLA - Nome".
        Caso contrário, exibe apenas o nome.
        """
        if self.sigla:
            return f"{self.sigla} - {self.nome}"
        return self.nome
