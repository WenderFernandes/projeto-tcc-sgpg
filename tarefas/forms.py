from django import forms
from django.core.exceptions import ValidationError
from .models import Tarefa, StatusTarefa, PrioridadeTarefa, ComentarioTarefa
from accounts.models import User, UserRole


class TarefaCreateForm(forms.ModelForm):
    """
    Formulário para criação de novas tarefas.
    """
    
    class Meta:
        model = Tarefa
        fields = [
            'titulo', 'descricao', 'categoria', 'nucleo',
            'responsavel', 'participantes', 'prioridade',
            'data_inicio', 'prazo', 'observacoes'
        ]
        widgets = {
            'titulo': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: Análise de documentação processo X'
            }),
            'descricao': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 5,
                'placeholder': 'Descreva os objetivos, contexto e detalhes da tarefa...'
            }),
            'categoria': forms.Select(attrs={'class': 'form-control'}),
            'nucleo': forms.Select(attrs={'class': 'form-control'}),
            'responsavel': forms.Select(attrs={'class': 'form-control'}),
            'participantes': forms.SelectMultiple(attrs={
                'class': 'form-control',
                'size': '5'
            }),
            'prioridade': forms.Select(attrs={'class': 'form-control'}),
            'data_inicio': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date'
            }),
            'prazo': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date'
            }),
            'observacoes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Observações adicionais, notas internas...'
            }),
        }
        labels = {
            'titulo': 'Título da Tarefa',
            'descricao': 'Descrição',
            'categoria': 'Categoria',
            'nucleo': 'Núcleo Responsável',
            'responsavel': 'Responsável Principal',
            'participantes': 'Participantes',
            'prioridade': 'Prioridade',
            'data_inicio': 'Data de Início',
            'prazo': 'Prazo',
            'observacoes': 'Observações',
        }
        help_texts = {
            'titulo': 'Título resumido e claro da tarefa.',
            'descricao': 'Descrição detalhada: objetivos, contexto, requisitos.',
            'categoria': 'Categoria que classifica o tipo de tarefa.',
            'nucleo': 'Núcleo responsável pela execução.',
            'responsavel': 'Usuário responsável principal pela tarefa.',
            'participantes': 'Outros usuários que participam (opcional). Segure Ctrl para selecionar múltiplos.',
            'prioridade': 'Nível de urgência da tarefa.',
            'data_inicio': 'Data planejada para começar (opcional).',
            'prazo': 'Data limite para conclusão (opcional).',
            'observacoes': 'Notas internas, informações adicionais (opcional).',
        }
    
    def __init__(self, *args, **kwargs):
        self.user_logado = kwargs.pop('user_logado', None)
        super().__init__(*args, **kwargs)

        # Superusuários e administradores do sistema não têm restrições
        self.logado_is_admin = bool(
            self.user_logado and (self.user_logado.is_superuser or self.user_logado.is_system_admin)
        )

        from categorias.models import CategoriaTarefa
        self.fields['categoria'].queryset = CategoriaTarefa.objects.filter(ativo=True)

        from organizacao.models import Nucleo
        nucleos_ativos = Nucleo.objects.filter(ativo=True)

        # Chefe e Agente (sem admin) só criam tarefas no próprio núcleo
        if self.user_logado and self.user_logado.papel in [UserRole.CHEFE_NUCLEO, UserRole.AGENTE] and not self.logado_is_admin:
            nucleos_ativos = nucleos_ativos.filter(id=self.user_logado.nucleo_id)
            self.fields['nucleo'].initial = self.user_logado.nucleo
            self.fields['nucleo'].disabled = True
            self.fields['nucleo'].help_text = 'Núcleo fixo: tarefas criadas pertencem ao seu núcleo.'

        self.fields['nucleo'].queryset = nucleos_ativos

        # Superusuários não são atribuíveis a tarefas
        usuarios_ativos = User.objects.filter(ativo=True, is_superuser=False).order_by('matricula')

        # Se for Chefe ou Agente (sem admin), só mostra usuários do seu núcleo
        if self.user_logado and self.user_logado.papel in [UserRole.CHEFE_NUCLEO, UserRole.AGENTE] and not self.logado_is_admin:
            usuarios_ativos = usuarios_ativos.filter(nucleo=self.user_logado.nucleo)
        
        self.fields['responsavel'].queryset = usuarios_ativos
        
        # Participantes: sempre todos os usuários ativos (exceto superusers)
        self.fields['participantes'].queryset = User.objects.filter(ativo=True, is_superuser=False).order_by('matricula')
    
    def clean(self):
        cleaned_data = super().clean()
        nucleo = cleaned_data.get('nucleo')
        responsavel = cleaned_data.get('responsavel')
        data_inicio = cleaned_data.get('data_inicio')
        prazo = cleaned_data.get('prazo')
        
        # O responsável deve ser do núcleo
        if responsavel and nucleo:
            responsavel_nucleo = getattr(responsavel, 'nucleo', None)
            if responsavel_nucleo != nucleo:
                nome_responsavel = responsavel.get_full_name() or responsavel.username
                nome_nucleo_responsavel = responsavel_nucleo.nome if responsavel_nucleo else "nenhum"
                raise ValidationError({
                    'responsavel': f'O responsável deve pertencer ao núcleo "{nucleo.nome}". '
                                  f'{nome_responsavel} pertence ao núcleo '
                                  f'"{nome_nucleo_responsavel}".'
                })
        
        # A data de início não pode ser posterior ao prazo
        if data_inicio and prazo:
            if data_inicio > prazo:
                raise ValidationError({
                    'prazo': 'O prazo não pode ser anterior à data de início.'
                })
        
        # Chefe e Agente (sem admin) só criam no próprio núcleo
        if self.user_logado and self.user_logado.papel in [UserRole.CHEFE_NUCLEO, UserRole.AGENTE] and not self.logado_is_admin:
            if nucleo != self.user_logado.nucleo:
                cleaned_data['nucleo'] = self.user_logado.nucleo
        
        return cleaned_data


class TarefaUpdateForm(forms.ModelForm):
    """
    Formulário para edição de tarefas existentes.
    """
    
    class Meta:
        model = Tarefa
        fields = [
            'titulo', 'descricao', 'categoria', 'nucleo',
            'responsavel', 'participantes', 'status', 'prioridade',
            'data_inicio', 'prazo', 'data_conclusao', 'observacoes'
        ]
        widgets = {
            'titulo': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: Análise de documentação processo X'
            }),
            'descricao': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 5,
                'placeholder': 'Descreva os objetivos, contexto e detalhes da tarefa...'
            }),
            'categoria': forms.Select(attrs={'class': 'form-control'}),
            'nucleo': forms.Select(attrs={'class': 'form-control'}),
            'responsavel': forms.Select(attrs={'class': 'form-control'}),
            'participantes': forms.SelectMultiple(attrs={
                'class': 'form-control',
                'size': '5'
            }),
            'status': forms.Select(attrs={'class': 'form-control'}),
            'prioridade': forms.Select(attrs={'class': 'form-control'}),
            'data_inicio': forms.DateInput(
                attrs={'class': 'form-control', 'type': 'date'},
                format='%Y-%m-%d'
            ),
            'prazo': forms.DateInput(
                attrs={'class': 'form-control', 'type': 'date'},
                format='%Y-%m-%d'
            ),
            'data_conclusao': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
            'observacoes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Observações adicionais, notas internas...'
            }),
        }
        labels = {
            'titulo': 'Título da Tarefa',
            'descricao': 'Descrição',
            'categoria': 'Categoria',
            'nucleo': 'Núcleo Responsável',
            'responsavel': 'Responsável Principal',
            'participantes': 'Participantes',
            'status': 'Status',
            'prioridade': 'Prioridade',
            'data_inicio': 'Data de Início',
            'prazo': 'Prazo',
            'data_conclusao': 'Data de Conclusão',
            'observacoes': 'Observações',
        }
    
    def __init__(self, *args, **kwargs):
        self.user_logado = kwargs.pop('user_logado', None)
        super().__init__(*args, **kwargs)

        # Superusuários e administradores do sistema não têm restrições
        self.logado_is_admin = bool(
            self.user_logado and (self.user_logado.is_superuser or self.user_logado.is_system_admin)
        )

        from categorias.models import CategoriaTarefa
        self.fields['categoria'].queryset = CategoriaTarefa.objects.filter(ativo=True)

        from organizacao.models import Nucleo
        nucleos_ativos = Nucleo.objects.filter(ativo=True)

        # Chefe (sem admin) só vê o próprio núcleo
        if self.user_logado and self.user_logado.papel == UserRole.CHEFE_NUCLEO and not self.logado_is_admin:
            nucleos_ativos = nucleos_ativos.filter(id=self.user_logado.nucleo_id)
            self.fields['nucleo'].disabled = True

        self.fields['nucleo'].queryset = nucleos_ativos

        usuarios_ativos = User.objects.filter(ativo=True, is_superuser=False).order_by('matricula')

        if self.user_logado and self.user_logado.papel == UserRole.CHEFE_NUCLEO and not self.logado_is_admin:
            usuarios_ativos = usuarios_ativos.filter(nucleo=self.user_logado.nucleo)
        
        self.fields['responsavel'].queryset = usuarios_ativos
        
        # Participantes: sempre todos os usuários ativos (exceto superusers)
        self.fields['participantes'].queryset = User.objects.filter(ativo=True, is_superuser=False).order_by('matricula')
        
        # Campo data_conclusao só editável por Gerente/Admin
        if self.user_logado:
            if not (self.user_logado.is_superuser or 
                    self.user_logado.is_system_admin or
                    self.user_logado.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO]):
                self.fields['data_conclusao'].disabled = True
                self.fields['data_conclusao'].help_text = 'Apenas Gerentes podem editar manualmente a data de conclusão.'
        
        # Garantir formato correto para inputs type=date
        if self.instance and self.instance.pk:
            if self.instance.data_inicio:
                self.initial['data_inicio'] = self.instance.data_inicio.strftime('%Y-%m-%d')
            if self.instance.prazo:
                self.initial['prazo'] = self.instance.prazo.strftime('%Y-%m-%d')


class ComentarioTarefaForm(forms.ModelForm):
    """
    Formulário para adicionar comentários em tarefas.
    """
    
    class Meta:
        model = ComentarioTarefa
        fields = ['texto']
        widgets = {
            'texto': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Digite seu comentário ou atualização...'
            })
        }
        labels = {
            'texto': 'Comentário'
        }