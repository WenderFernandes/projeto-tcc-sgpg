from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from accounts.models import User
from organizacao.models import Nucleo
from categorias.models import CategoriaTarefa


class StatusTarefa(models.TextChoices):
    """
    Status possíveis de uma tarefa no SGPG.
    """
    NOVA = "NOVA", "Nova"
    EM_ANDAMENTO = "EM_ANDAMENTO", "Em Andamento"
    CONCLUIDA = "CONCLUIDA", "Concluída"
    CANCELADA = "CANCELADA", "Cancelada"
    ATRASADA = "ATRASADA", "Atrasada"


class PrioridadeTarefa(models.TextChoices):
    """
    Níveis de prioridade de uma tarefa.
    """
    BAIXA = "BAIXA", "Baixa"
    MEDIA = "MEDIA", "Média"
    ALTA = "ALTA", "Alta"
    URGENTE = "URGENTE", "Urgente"


class StatusAceite(models.TextChoices):
    """
    Status de aceite de uma tarefa por um usuário.
    """
    PENDENTE = "PENDENTE", "Pendente"
    ACEITO = "ACEITO", "Aceito"
    RECUSADO = "RECUSADO", "Recusado"


class Tarefa(models.Model):
    """
    Representa uma tarefa no SGPG.
    
    Uma tarefa tem:
    - Um responsável principal
    - Pode ter múltiplos participantes
    - Pertence a um núcleo
    - Tem uma categoria
    - Foi criada por alguém
    """
    
    titulo = models.CharField(
        "Título",
        max_length=200,
        help_text="Título resumido da tarefa."
    )
    
    descricao = models.TextField(
        "Descrição",
        help_text="Descrição detalhada da tarefa, objetivos, contexto."
    )
    
    categoria = models.ForeignKey(
        CategoriaTarefa,
        verbose_name="Categoria",
        on_delete=models.PROTECT,
        related_name="tarefas",
        help_text="Categoria que classifica o tipo de tarefa."
    )
    
    nucleo = models.ForeignKey(
        Nucleo,
        verbose_name="Núcleo Responsável",
        on_delete=models.PROTECT,
        related_name="tarefas",
        help_text="Núcleo responsável pela execução da tarefa."
    )
    
    responsavel = models.ForeignKey(
        User,
        verbose_name="Responsável",
        on_delete=models.PROTECT,
        related_name="tarefas_responsavel",
        help_text="Usuário responsável principal pela tarefa."
    )
    
    participantes = models.ManyToManyField(
        User,
        verbose_name="Participantes",
        related_name="tarefas_participante",
        blank=True,
        help_text="Outros usuários que participam da tarefa."
    )
    
    status = models.CharField(
        "Status",
        max_length=20,
        choices=StatusTarefa.choices,
        default=StatusTarefa.NOVA,
        help_text="Status atual da tarefa."
    )
    
    prioridade = models.CharField(
        "Prioridade",
        max_length=10,
        choices=PrioridadeTarefa.choices,
        default=PrioridadeTarefa.MEDIA,
        help_text="Nível de prioridade da tarefa."
    )
    
    data_inicio = models.DateField(
        "Data de Início",
        null=True,
        blank=True,
        help_text="Data planejada para início da tarefa."
    )
    
    prazo = models.DateField(
        "Prazo",
        null=True,
        blank=True,
        help_text="Data limite para conclusão da tarefa."
    )
    
    data_conclusao = models.DateTimeField(
        "Data de Conclusão",
        null=True,
        blank=True,
        help_text="Data/hora em que a tarefa foi concluída."
    )
    
    data_inicio_real = models.DateTimeField(
        "Data de Início Real",
        null=True,
        blank=True,
        help_text="Data/hora em que a tarefa foi efetivamente iniciada."
    )
    
    usuario_que_iniciou = models.ForeignKey(
        User,
        verbose_name="Usuário que Iniciou",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tarefas_iniciadas",
        help_text="Usuário que formalmente iniciou esta tarefa."
    )
    
    necessita_reatribuicao = models.BooleanField(
        "Necessita Reatribuição",
        default=False,
        help_text="Indica se o responsável recusou e a tarefa precisa ser reatribuída."
    )
    
    decisao_criador_pendente = models.BooleanField(
        "Decisão do Criador Pendente",
        default=False,
        help_text="Indica que o criador precisa tomar uma decisão sobre recusas."
    )
    
    tipo_decisao_pendente = models.CharField(
        "Tipo de Decisão Pendente",
        max_length=20,
        choices=[
            ('RECUSA_INDIVIDUAL', 'Recusa Individual'),
            ('TODOS_RECUSARAM', 'Todos Recusaram'),
        ],
        null=True,
        blank=True,
        help_text="Tipo de decisão que o criador precisa tomar."
    )
    
    criado_por = models.ForeignKey(
        User,
        verbose_name="Criado por",
        on_delete=models.PROTECT,
        related_name="tarefas_criadas",
        help_text="Usuário que criou a tarefa."
    )
    
    criado_em = models.DateTimeField(
        "Criado em",
        auto_now_add=True
    )
    
    atualizado_em = models.DateTimeField(
        "Atualizado em",
        auto_now=True
    )
    
    observacoes = models.TextField(
        "Observações",
        blank=True,
        null=True,
        help_text="Observações adicionais, notas internas."
    )
    
    class Meta:
        verbose_name = "Tarefa"
        verbose_name_plural = "Tarefas"
        ordering = ["-criado_em"]
        permissions = [
            ("view_all_tarefas", "Pode visualizar todas as tarefas"),
            ("manage_nucleo_tarefas", "Pode gerenciar tarefas do núcleo"),
            ("reabrir_tarefa", "Pode reabrir tarefas (permissão especial)"),
        ]
    
    def __str__(self) -> str:
        return f"{self.titulo} ({self.get_status_display()})"
    
    def clean(self):
        """
        Validações de negócio.
        """
        erros = {}
        
        # O responsável deve pertencer ao núcleo
        # hasattr evita RelatedObjectDoesNotExist quando o responsável não foi definido
        responsavel_id = getattr(self, 'responsavel_id', None)
        if responsavel_id and self.nucleo:
            responsavel_nucleo = getattr(self.responsavel, 'nucleo', None)
            if responsavel_nucleo != self.nucleo:
                nome_responsavel = self.responsavel.get_full_name() or self.responsavel.username
                nome_nucleo_responsavel = responsavel_nucleo.nome if responsavel_nucleo else "nenhum"
                erros['responsavel'] = (
                    f'O responsável deve pertencer ao núcleo "{self.nucleo.nome}". '
                    f'{nome_responsavel} '
                    f'pertence ao núcleo "{nome_nucleo_responsavel}".'
                )
        
        # A data de início não pode ser posterior ao prazo
        if self.data_inicio and self.prazo:
            if self.data_inicio > self.prazo:
                erros['prazo'] = 'O prazo não pode ser anterior à data de início.'
        
        # Tarefa concluída exige data de conclusão
        if self.status == StatusTarefa.CONCLUIDA:
            if not self.data_conclusao:
                self.data_conclusao = timezone.now()
        
        # Tarefa cancelada não pode ter data de conclusão
        if self.status == StatusTarefa.CANCELADA:
            if self.data_conclusao:
                erros['status'] = 'Tarefa cancelada não pode ter data de conclusão.'
        
        if erros:
            raise ValidationError(erros)
        
        super().clean()
    
    def save(self, *args, **kwargs):
        """
        Atualiza status automaticamente se necessário.
        """
        # Auto-atualizar para CONCLUIDA se data_conclusao foi definida
        if self.data_conclusao and self.status != StatusTarefa.CONCLUIDA:
            self.status = StatusTarefa.CONCLUIDA
        
        # Auto-atualizar para ATRASADA se passou do prazo
        if self.prazo and self.status not in [StatusTarefa.CONCLUIDA, StatusTarefa.CANCELADA]:
            if timezone.now().date() > self.prazo:
                self.status = StatusTarefa.ATRASADA
        
        self.full_clean()
        super().save(*args, **kwargs)
    
    def esta_atrasada(self) -> bool:
        """
        Verifica se a tarefa está atrasada.
        """
        if self.status in [StatusTarefa.CONCLUIDA, StatusTarefa.CANCELADA]:
            return False
        
        if not self.prazo:
            return False
        
        return timezone.localdate() > self.prazo
    
    def dias_para_prazo(self) -> int:
        """
        Retorna quantos dias faltam para o prazo.
        Número negativo = dias de atraso.
        """
        if not self.prazo:
            return None
        
        delta = self.prazo - timezone.localdate()
        return delta.days
    
    def dias_de_atraso(self):
        dias = self.dias_para_prazo()
        return max(-dias, 0) if dias is not None else 0

    def motivo_bloqueio_comentario(self):
        return {
            StatusTarefa.NOVA: "Inicie a tarefa para adicionar comentários.",
            StatusTarefa.CONCLUIDA: "Tarefas concluídas não podem receber novos comentários.",
            StatusTarefa.CANCELADA: "Tarefas canceladas não podem receber novos comentários.",
        }.get(self.status, "Você não tem permissão para comentar nesta tarefa.")

    def percentual_tempo_decorrido(self) -> float:
        """
        Retorna percentual de tempo decorrido entre data_inicio e prazo.
        """
        if not self.data_inicio or not self.prazo:
            return None
        
        total_dias = (self.prazo - self.data_inicio).days
        if total_dias <= 0:
            return 100.0
        
        dias_passados = (timezone.now().date() - self.data_inicio).days
        percentual = (dias_passados / total_dias) * 100
        
        return min(max(percentual, 0), 100)
    
    def esta_concluida(self) -> bool:
        """
        Verifica se a tarefa está concluída.
        """
        return self.status == StatusTarefa.CONCLUIDA
    
    def pode_ser_editada_por(self, usuario: User) -> bool:
        """
        Verifica se o usuário pode editar esta tarefa.
        
        REGRAS:
        - Tarefas concluídas NÃO podem ser editadas (devem ser reabertas primeiro)
        - Superuser/Admin: pode tudo (exceto tarefas concluídas)
        - Gerente/Adjunto: pode tudo (exceto tarefas concluídas)
        - Chefe do núcleo: pode editar TODAS as tarefas do seu núcleo
        - Agente: pode editar apenas tarefas que ELE CRIOU
        - Agente com permissão especial (tarefas.change_tarefa): pode editar qualquer tarefa
        """
        # Tarefas concluídas não podem ser editadas
        if self.esta_concluida():
            return False
        
        if usuario.is_superuser or usuario.is_system_admin:
            return True
        
        from accounts.models import UserRole
        if usuario.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO]:
            return True
        
        if usuario.papel == UserRole.CHEFE_NUCLEO:
            if self.nucleo == usuario.nucleo:
                return True
        
        if usuario.papel == UserRole.AGENTE:
            # Permissão especial concedida pelo chefe ou administrador
            if usuario.has_perm('tarefas.change_tarefa') and self.nucleo_id == usuario.nucleo_id:
                return True
            if self.criado_por == usuario:
                return True
        
        return False
    
    def pode_ser_excluida_por(self, usuario: User) -> bool:
        """
        Verifica se o usuário pode excluir esta tarefa.

        REGRAS (mesmas aplicadas na view tarefa_delete):
        - Tarefas concluídas NÃO podem ser excluídas (devem ser reabertas primeiro)
        - Superuser/Admin: pode excluir qualquer tarefa
        - Gerente/Adjunto: pode excluir qualquer tarefa
        - Chefe do núcleo: pode excluir tarefas do seu núcleo
        - Agente: pode excluir apenas tarefas que ELE CRIOU
        - Agente com permissão especial (tarefas.delete_tarefa): pode excluir qualquer tarefa
        """
        # Tarefas concluídas não podem ser excluídas
        if self.esta_concluida():
            return False

        if usuario.is_superuser or usuario.is_system_admin:
            return True

        from accounts.models import UserRole
        if usuario.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO]:
            return True

        if usuario.papel == UserRole.CHEFE_NUCLEO:
            return self.nucleo == usuario.nucleo

        if usuario.papel == UserRole.AGENTE:
            return self.criado_por == usuario or (usuario.has_perm('tarefas.delete_tarefa') and self.nucleo_id == usuario.nucleo_id)

        return False

    def pode_comentar(self, usuario: User) -> bool:
        """
        Verifica se o usuário pode comentar nesta tarefa.
        
        REGRAS:
        - Tarefa deve estar INICIADA (EM_ANDAMENTO ou ATRASADA)
        - Tarefas com status NOVA, CONCLUIDA ou CANCELADA não aceitam comentários
        - Apenas usuários que podem visualizar a tarefa podem comentar
        """
        # Só pode comentar em tarefas iniciadas (em andamento ou atrasada)
        if self.status not in [StatusTarefa.EM_ANDAMENTO, StatusTarefa.ATRASADA]:
            return False
        return self.pode_ser_visualizada_por(usuario)
    
    def pode_reabrir(self, usuario: User) -> bool:
        """
        Verifica se o usuário pode reabrir esta tarefa.
        
        REGRAS:
        - Apenas tarefas CONCLUÍDAS podem ser reabertas
        - Superusuário / Admin do sistema: pode sempre
        - Gerente / Gerente Adjunto: pode sempre
        - Chefe do Núcleo da tarefa: pode reabrir tarefas do seu núcleo
        - Agente: pode reabrir tarefas que ELE CRIOU
        - Agente com permissão especial (tarefas.reabrir_tarefa): pode reabrir qualquer tarefa
        """
        from accounts.models import UserRole
        
        # Só pode reabrir se estiver concluída
        if not self.esta_concluida():
            return False
        
        if usuario.is_superuser or usuario.is_system_admin:
            return True
        
        if usuario.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO]:
            return True
        
        if usuario.papel == UserRole.CHEFE_NUCLEO:
            if self.nucleo == usuario.nucleo:
                return True
        
        if usuario.papel == UserRole.AGENTE:
            if self.criado_por == usuario:
                return True
            if usuario.has_perm('tarefas.reabrir_tarefa') and self.nucleo_id == usuario.nucleo_id:
                return True
        
        return False
    
    def pode_ser_visualizada_por(self, usuario: User) -> bool:
        """
        Verifica se o usuário pode visualizar esta tarefa.

        REGRAS:
        - Superuser/Admin: pode tudo
        - Gerente/Adjunto: pode ver todas
        - Chefe do núcleo: pode ver tarefas do seu núcleo
        - Responsável: pode ver
        - Participante: pode ver
        - Criador: pode ver
        - Usuário do mesmo núcleo: pode ver
        """
        if usuario.is_superuser or usuario.is_system_admin:
            return True
        
        from accounts.models import UserRole
        if usuario.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO]:
            return True
        
        if usuario.papel == UserRole.CHEFE_NUCLEO:
            if self.nucleo == usuario.nucleo:
                return True
        
        if self.responsavel == usuario:
            return True
        
        if usuario in self.participantes.all():
            return True
        
        if self.criado_por == usuario:
            return True
        
        # Usuários do mesmo núcleo também podem ver
        if self.nucleo == usuario.nucleo:
            return True
        
        return False
    
    def pode_ser_concluida_por(self, usuario: User) -> bool:
        """
        Verifica se o usuário pode concluir esta tarefa.
        
        REGRAS:
        - Tarefa deve estar INICIADA (EM_ANDAMENTO ou ATRASADA)
        - Tarefas NOVAS devem ser iniciadas primeiro
        - Superuser/Admin: pode tudo
        - Gerente/Adjunto: pode concluir QUALQUER tarefa
        - Chefe do núcleo: pode concluir tarefas do seu núcleo
        - Criador: pode concluir
        - Responsável: pode concluir
        - Participante: pode concluir (se ativamente trabalhando)
        """
        # Tarefa já finalizada ou ainda não iniciada
        if self.status not in [StatusTarefa.EM_ANDAMENTO, StatusTarefa.ATRASADA]:
            return False

        if self.status == StatusTarefa.ATRASADA and not self.data_inicio_real:
            return False
        if self.usuario_precisa_aceitar(usuario) and self.get_status_aceite_usuario(usuario) != StatusAceite.ACEITO:
            return False
        
        if usuario.is_superuser or usuario.is_system_admin:
            return True
        
        from accounts.models import UserRole
        if usuario.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO]:
            return True
        
        if usuario.papel == UserRole.CHEFE_NUCLEO:
            if self.nucleo == usuario.nucleo:
                return True
        
        if self.criado_por == usuario:
            return True
        
        if self.responsavel == usuario:
            return True
        
        if usuario in self.participantes.all():
            return True
        
        return False
    
    def pode_iniciar_tarefa(self, usuario: User) -> bool:
        """
        Verifica se o usuário pode iniciar esta tarefa.
        
        REGRAS:
        - Tarefas com status NOVA podem ser iniciadas
        - Tarefas com status ATRASADA que ainda não foram iniciadas (sem data_inicio_real)
          também podem ser iniciadas (auto-transição de NOVA para ATRASADA)
        - Responsável pode iniciar
        - Participantes podem iniciar
        """
        if self.usuario_precisa_aceitar(usuario) and self.get_status_aceite_usuario(usuario) != StatusAceite.ACEITO:
            return False

        # Inicia se estiver NOVA, ou ATRASADA que nunca foi iniciada
        if self.status == StatusTarefa.NOVA:
            pass
        elif self.status == StatusTarefa.ATRASADA and not self.data_inicio_real:
            pass  # Tarefa que era NOVA e foi auto-atualizada para ATRASADA
        else:
            return False
        
        if self.responsavel == usuario:
            return True
        
        if usuario in self.participantes.all():
            return True
        
        return False
    
    def usuario_precisa_aceitar(self, usuario: User) -> bool:
        """
        Verifica se o usuário precisa aceitar esta tarefa.
        
        REGRAS:
        - Responsável precisa aceitar se não for o criador
        - Participantes sempre precisam aceitar (mesmo se criador)
        """
        if self.responsavel == usuario and self.criado_por != usuario:
            return True
        
        if usuario in self.participantes.all():
            return True
        
        return False
    
    def get_status_aceite_usuario(self, usuario: User):
        """
        Retorna o status de aceite do usuário para esta tarefa.
        
        Returns:
            StatusAceite ou None se não houver aceite
        """
        try:
            aceite = self.aceites.get(usuario=usuario)
            return aceite.status
        except:
            return None
    
    def todos_aceitaram(self) -> bool:
        """
        Verifica se todos que precisam aceitar já aceitaram.
        
        Returns:
            True se todos aceitaram, False caso contrário
        """
        aceites_pendentes = self.aceites.filter(status=StatusAceite.PENDENTE)
        return not aceites_pendentes.exists()
    
    def criar_aceites_pendentes(self):
        """
        Cria registros de aceite pendente para responsável e participantes.
        
        Chamado automaticamente após criação da tarefa.
        """
        # Import local para evitar ciclo
        from .models import TarefaAceite
        
        if self.responsavel != self.criado_por:
            TarefaAceite.objects.get_or_create(
                tarefa=self,
                usuario=self.responsavel,
                defaults={'is_responsavel': True}
            )
        
        for participante in self.participantes.all():
            TarefaAceite.objects.get_or_create(
                tarefa=self,
                usuario=participante,
                defaults={'is_responsavel': False}
            )
    
    def todos_recusaram(self) -> bool:
        """
        Verifica se todos os aceites foram recusados.
        
        Returns:
            True se há aceites e todos foram recusados, False caso contrário
        """
        aceites = self.aceites.all()
        if not aceites.exists():
            return False
        
        return all(aceite.status == StatusAceite.RECUSADO for aceite in aceites)
    
    def tem_aceite_pendente(self) -> bool:
        """
        Verifica se ainda há algum aceite pendente.
        
        Returns:
            True se há aceites pendentes, False caso contrário
        """
        return self.aceites.filter(status=StatusAceite.PENDENTE).exists()
    
    def get_usuarios_que_recusaram(self):
        """
        Retorna queryset de aceites recusados.
        
        Returns:
            QuerySet de TarefaAceite com status RECUSADO
        """
        return self.aceites.filter(status=StatusAceite.RECUSADO).select_related('usuario')



class ComentarioTarefa(models.Model):
    """
    Comentários/histórico de uma tarefa.
    """
    tarefa = models.ForeignKey(
        Tarefa,
        verbose_name="Tarefa",
        on_delete=models.CASCADE,
        related_name="comentarios"
    )
    
    usuario = models.ForeignKey(
        User,
        verbose_name="Usuário",
        on_delete=models.PROTECT,
        related_name="comentarios_tarefas"
    )
    
    texto = models.TextField(
        "Comentário",
        help_text="Texto do comentário ou atualização."
    )
    
    criado_em = models.DateTimeField(
        "Criado em",
        auto_now_add=True
    )
    
    atualizado_em = models.DateTimeField(
        "Atualizado em",
        auto_now=True
    )
    
    editado_em = models.DateTimeField("Edição do texto", null=True, blank=True)

    def save(self, *args, **kwargs):
        update_fields = kwargs.get('update_fields')
        if self.pk and (update_fields is None or 'texto' in update_fields):
            anterior = type(self).objects.filter(pk=self.pk).values_list('texto', flat=True).first()
            if anterior is not None and anterior != self.texto:
                self.editado_em = timezone.now()
                if update_fields is not None:
                    kwargs['update_fields'] = set(update_fields) | {'editado_em'}
        super().save(*args, **kwargs)

    class Meta:
        verbose_name = "Comentário"
        verbose_name_plural = "Comentários"
        ordering = ["criado_em"]
    
    def __str__(self) -> str:
        return f"Comentário de {self.usuario.get_full_name() or self.usuario.username} em {self.tarefa.titulo}"
    
    def minutos_desde_criacao(self) -> int:
        """Retorna quantos minutos se passaram desde a criação."""
        from django.utils import timezone
        delta = timezone.now() - self.criado_em
        return int(delta.total_seconds() / 60)
    
    def pode_ser_editado_por(self, usuario: User) -> bool:
        """
        Verifica se o usuário pode editar este comentário.
        
        REGRAS:
        - BLOQUEIO: Comentários em tarefas concluídas NÃO podem ser editados
        - Superuser/Admin: pode sempre (exceto em tarefas concluídas)
        - Gerente/Adjunto: pode sempre (exceto em tarefas concluídas)
        - Criador do comentário: pode editar até 5 minutos após criação
        """
        from accounts.models import UserRole
        
        # Comentários de tarefas concluídas não podem ser editados
        if self.tarefa.esta_concluida():
            return False
        
        if usuario.is_superuser or usuario.is_system_admin:
            return True
        
        if usuario.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO]:
            return True
        
        if self.usuario == usuario:
            if self.minutos_desde_criacao() <= 5:
                return True
        
        return False
    
    def pode_ser_excluido_por(self, usuario: User) -> bool:
        """
        Verifica se o usuário pode excluir este comentário.
        
        REGRAS:
        - BLOQUEIO: Comentários em tarefas concluídas NÃO podem ser excluídos
        - Superuser/Admin: pode sempre (exceto em tarefas concluídas)
        - Gerente/Adjunto: pode sempre (exceto em tarefas concluídas)
        - Criador do comentário: pode excluir até 5 minutos após criação
        """
        from accounts.models import UserRole
        
        # Comentários de tarefas concluídas não podem ser excluídos
        if self.tarefa.esta_concluida():
            return False
        
        if usuario.is_superuser or usuario.is_system_admin:
            return True
        
        if usuario.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO]:
            return True
        
        if self.usuario == usuario:
            if self.minutos_desde_criacao() <= 5:
                return True
        
        return False


class AcaoHistorico(models.TextChoices):
    """
    Tipos de ação registradas no histórico de tarefas.
    """
    CRIACAO = "CRIACAO", "Criação"
    EDICAO = "EDICAO", "Edição"
    INICIO = "INICIO", "Início"
    CONCLUSAO = "CONCLUSAO", "Conclusão"
    CANCELAMENTO = "CANCELAMENTO", "Cancelamento"
    REABERTURA = "REABERTURA", "Reabertura"
    ATRIBUICAO = "ATRIBUICAO", "Atribuição"


class HistoricoTarefa(models.Model):
    """
    Registro de alterações em tarefas para auditoria.
    
    Cada modificação em uma tarefa gera um registro aqui,
    permitindo rastrear quem fez o quê e quando.
    """
    tarefa = models.ForeignKey(
        Tarefa,
        verbose_name="Tarefa",
        on_delete=models.CASCADE,
        related_name="historico"
    )
    
    usuario = models.ForeignKey(
        User,
        verbose_name="Usuário",
        on_delete=models.PROTECT,
        related_name="historico_tarefas",
        help_text="Usuário que realizou a ação."
    )
    
    acao = models.CharField(
        "Ação",
        max_length=20,
        choices=AcaoHistorico.choices,
        help_text="Tipo de ação realizada."
    )
    
    campo_alterado = models.CharField(
        "Campo Alterado",
        max_length=50,
        null=True,
        blank=True,
        help_text="Nome do campo que foi alterado (se aplicável)."
    )
    
    valor_anterior = models.TextField(
        "Valor Anterior",
        null=True,
        blank=True,
        help_text="Valor do campo antes da alteração."
    )
    
    valor_novo = models.TextField(
        "Valor Novo",
        null=True,
        blank=True,
        help_text="Valor do campo após a alteração."
    )
    
    descricao = models.TextField(
        "Descrição",
        null=True,
        blank=True,
        help_text="Descrição adicional da ação (opcional)."
    )
    
    data_hora = models.DateTimeField(
        "Data/Hora",
        auto_now_add=True
    )
    
    class Meta:
        verbose_name = "Histórico de Tarefa"
        verbose_name_plural = "Históricos de Tarefas"
        ordering = ["-data_hora"]
    
    def __str__(self) -> str:
        return f"{self.get_acao_display()} por {self.usuario.get_full_name() or self.usuario.username} em {self.data_hora.strftime('%d/%m/%Y %H:%M')}"
    
    @classmethod
    def registrar(cls, tarefa, usuario, acao, campo=None, anterior=None, novo=None, descricao=None):
        """
        Método auxiliar para registrar uma ação no histórico.
        
        Exemplo:
            HistoricoTarefa.registrar(
                tarefa=tarefa,
                usuario=request.user,
                acao=AcaoHistorico.EDICAO,
                campo='status',
                anterior='NOVA',
                novo='EM_ANDAMENTO'
            )
        """
        return cls.objects.create(
            tarefa=tarefa,
            usuario=usuario,
            acao=acao,
            campo_alterado=campo,
            valor_anterior=str(anterior) if anterior is not None else None,
            valor_novo=str(novo) if novo is not None else None,
            descricao=descricao
        )


class TarefaAceite(models.Model):
    """
    Registro de aceite/recusa de tarefa por usuário.
    
    Quando um usuário é designado como responsável ou participante
    de uma tarefa criada por outra pessoa, é necessário que ele
    aceite ou recuse a tarefa.
    """
    tarefa = models.ForeignKey(
        Tarefa,
        verbose_name="Tarefa",
        on_delete=models.CASCADE,
        related_name="aceites"
    )
    
    usuario = models.ForeignKey(
        User,
        verbose_name="Usuário",
        on_delete=models.CASCADE,
        related_name="aceites_tarefas"
    )
    
    status = models.CharField(
        "Status",
        max_length=10,
        choices=StatusAceite.choices,
        default=StatusAceite.PENDENTE
    )
    
    is_responsavel = models.BooleanField(
        "É Responsável",
        default=False,
        help_text="Indica se este aceite é para o responsável (True) ou participante (False)."
    )
    
    data_decisao = models.DateTimeField(
        "Data da Decisão",
        null=True,
        blank=True,
        help_text="Data/hora em que o usuário aceitou ou recusou."
    )
    
    motivo_recusa = models.TextField(
        "Motivo da Recusa",
        blank=True,
        null=True,
        help_text="Motivo informado pelo usuário ao recusar a tarefa."
    )
    
    criado_em = models.DateTimeField(
        "Criado em",
        auto_now_add=True
    )
    
    class Meta:
        verbose_name = "Aceite de Tarefa"
        verbose_name_plural = "Aceites de Tarefas"
        ordering = ["-criado_em"]
        unique_together = ["tarefa", "usuario"]
    
    def __str__(self) -> str:
        return f"{self.usuario.get_full_name() or self.usuario.username} - {self.get_status_display()} - {self.tarefa.titulo}"
