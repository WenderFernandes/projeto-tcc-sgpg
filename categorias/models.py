from django.db import models
from accounts.models import User


class CategoriaTarefa(models.Model):
    """Categoria de tarefa, comum a todos os núcleos."""
    
    nome = models.CharField(
        "Nome da Categoria",
        max_length=100,
        unique=True,
        help_text="Nome único da categoria de tarefa."
    )
    
    descricao = models.TextField(
        "Descrição",
        blank=True,
        null=True,
        help_text="Descrição detalhada sobre o tipo de tarefa desta categoria."
    )
    
    cor = models.CharField(
        "Cor",
        max_length=7,
        default="#417690",
        help_text="Cor em hexadecimal para identificação visual (ex: #417690)."
    )
    
    ativo = models.BooleanField(
        "Ativo",
        default=True,
        help_text="Define se a categoria está ativa para uso no sistema."
    )
    
    criado_por = models.ForeignKey(
        User,
        verbose_name="Criado por",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="categorias_criadas",
        help_text="Usuário que criou esta categoria."
    )
    
    created_at = models.DateTimeField(
        "Criado em",
        auto_now_add=True
    )
    
    updated_at = models.DateTimeField(
        "Atualizado em",
        auto_now=True
    )
    
    class Meta:
        verbose_name = "Categoria de Tarefa"
        verbose_name_plural = "Categorias de Tarefas"
        ordering = ("nome",)
        permissions = [
            ("view_all_categorias", "Pode visualizar todas as categorias"),
        ]
    
    def __str__(self) -> str:
        return self.nome