import logging
from django import forms
from django.apps import apps
from django.contrib.auth.forms import UserChangeForm
from django.utils.translation import override
from django.core.exceptions import ValidationError
from .models import User, UserRole

logger = logging.getLogger(__name__)

def permission_label_pt_br(permission):
    """Traduz apenas a apresentação, preservando os códigos de autorização."""
    content_type = permission.content_type
    model = content_type.model_class()
    with override('pt-br'):
        model_name = str(model._meta.verbose_name) if model else content_type.name
        app_name = {'accounts': 'Usuários', 'organizacao': 'Organização'}.get(
            content_type.app_label, str(apps.get_app_config(content_type.app_label).verbose_name)
        )
        actions = {'add': 'Pode adicionar', 'change': 'Pode alterar',
                   'delete': 'Pode excluir', 'view': 'Pode visualizar'}
        description = permission.name
        if content_type.app_label == 'tarefas' and permission.codename == 'reabrir_tarefa':
            description = 'Pode reabrir tarefas'
        for action, translated in actions.items():
            if permission.codename == f'{action}_{content_type.model}':
                description = f'{translated} {model_name}'
                break
        return f'{app_name} | {model_name} | {description}'


class UserCreateForm(forms.ModelForm):
    password1 = forms.CharField(label='Senha local', widget=forms.PasswordInput(attrs={'class': 'form-control'}))
    password2 = forms.CharField(label='Confirme a senha', widget=forms.PasswordInput(attrs={'class': 'form-control'}))

    def clean_password2(self):
        if self.cleaned_data.get('password1') != self.cleaned_data.get('password2'):
            raise ValidationError('As senhas não coincidem.')
        return self.cleaned_data['password2']

    """
    Formulário para criação de usuários.
    """
    
    class Meta:
        model = User
        fields = [
            'matricula', 'nome_demo', 'email_demo', 'papel', 'nucleo',
            'ativo', 'is_system_admin'
        ]
        widgets = {
            'nome_demo': forms.TextInput(attrs={'class': 'form-control'}),
            'email_demo': forms.EmailInput(attrs={'class': 'form-control'}),
            'matricula': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: 100094942'}),
            'papel': forms.Select(attrs={'class': 'form-control'}),
            'nucleo': forms.Select(attrs={'class': 'form-control'}),
            'ativo': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_system_admin': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
    
    def __init__(self, *args, **kwargs):
        self.user_logado = kwargs.pop('user_logado', None)
        super().__init__(*args, **kwargs)

        # Superusuários e administradores do sistema não têm restrições, mesmo com papel de chefe
        self.logado_is_admin = bool(
            self.user_logado and (self.user_logado.is_superuser or self.user_logado.is_system_admin)
        )

        if self.user_logado and not self.logado_is_admin:
            from .permissions import nivel
            self.fields.pop('is_system_admin', None)
            self.fields['papel'].choices = [(v, label) for v, label in UserRole.choices
                if {UserRole.GERENTE: 4, UserRole.GERENTE_ADJUNTO: 3,
                    UserRole.CHEFE_NUCLEO: 2, UserRole.AGENTE: 1}[v] < nivel(self.user_logado)]

        # Restrições do Chefe de Núcleo (não se aplicam a administradores)
        if self.user_logado and self.user_logado.papel == UserRole.CHEFE_NUCLEO and not self.logado_is_admin:
            self.fields.pop('is_system_admin', None)
            
            self.fields['papel'].choices = [(UserRole.AGENTE, 'Agente')]
            self.fields['papel'].initial = UserRole.AGENTE
            self.fields['papel'].help_text = 'Chefe de Núcleo só pode criar usuários com papel de Agente.'
            
            self.fields['nucleo'].queryset = self.fields['nucleo'].queryset.filter(id=self.user_logado.nucleo_id)
            self.fields['nucleo'].initial = self.user_logado.nucleo
            self.fields['nucleo'].disabled = True
    
    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password1']) 
        if commit:
            user.save()
            self.save_m2m()
        return user
    
    def clean(self):
        # Regras de papel e núcleo são validadas em User.clean().
        cleaned_data = super().clean()
        papel = cleaned_data.get('papel')
        is_system_admin = cleaned_data.get('is_system_admin', False)
        
        # O Chefe de Núcleo não concede privilégios e só cria Agentes
        if self.user_logado and self.user_logado.papel == UserRole.CHEFE_NUCLEO and not self.logado_is_admin:
            if is_system_admin:
                raise ValidationError("Chefe de Núcleo não pode conceder permissão de administrador.")
            if papel != UserRole.AGENTE:
                raise ValidationError("Chefe de Núcleo só pode criar Agentes.")

        return cleaned_data


class UserUpdateForm(forms.ModelForm):
    """
    Formulário para edição.
    """
    class Meta:
        model = User
        fields = [
            'matricula', 'nome_demo', 'email_demo', 'papel', 'nucleo',
            'ativo', 'is_system_admin',
            'user_permissions'
        ]
        widgets = {
            'nome_demo': forms.TextInput(attrs={'class': 'form-control'}),
            'email_demo': forms.EmailInput(attrs={'class': 'form-control'}),
            'matricula': forms.TextInput(attrs={'class': 'form-control'}),
            'papel': forms.Select(attrs={'class': 'form-control'}),
            'nucleo': forms.Select(attrs={'class': 'form-control'}),
            'ativo': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'is_system_admin': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'user_permissions': forms.SelectMultiple(attrs={'class': 'form-control', 'size': '10'}),
        }
        
    def __init__(self, *args, **kwargs):
        self.user_logado = kwargs.pop('user_logado', None)
        super().__init__(*args, **kwargs)
        
        self.fields['user_permissions'].label_from_instance = permission_label_pt_br
        self.fields['user_permissions'].queryset = self.fields['user_permissions'].queryset.exclude(
            content_type__app_label='accounts', codename='delete_user')

        # Identificação apenas para consulta; campos desabilitados preservam os valores ao salvar.
        for name in ('matricula', 'nome_demo', 'email_demo'):
            self.fields[name].disabled = True

        self.original_papel = self.instance.papel if self.instance.pk else None
        
        # Superusuários e administradores do sistema não têm restrições
        is_admin = self.user_logado and (self.user_logado.is_superuser or self.user_logado.is_system_admin)
        
        if is_admin:
             if 'matricula' in self.fields:
                 self.fields['matricula'].required = False # desabilitado no HTML, pode chegar vazio
             return 

        # Na auto-edição, papel, núcleo e privilégios ficam bloqueados
        if self.instance == self.user_logado:
            self.fields['papel'].disabled = True
            self.fields['nucleo'].disabled = True
            if 'is_system_admin' in self.fields:
                self.fields['is_system_admin'].disabled = True
            if 'user_permissions' in self.fields:
                self.fields.pop('user_permissions')
            return

        
        is_chefe = self.user_logado and self.user_logado.papel == UserRole.CHEFE_NUCLEO
        
        if is_chefe:
            # Chefe não pode criar administradores
            if 'is_system_admin' in self.fields:
                self.fields.pop('is_system_admin')
            
            # Núcleo restrito ao do próprio chefe
            if 'nucleo' in self.fields:
                self.fields['nucleo'].queryset = self.fields['nucleo'].queryset.filter(id=self.user_logado.nucleo_id)
                if self.instance != self.user_logado:
                    self.fields['nucleo'].initial = self.user_logado.nucleo
                    self.fields['nucleo'].disabled = True
            
            # Chefe não pode promover agentes
            if 'papel' in self.fields:
                if self.instance.papel == UserRole.AGENTE:
                    self.fields['papel'].choices = [(UserRole.AGENTE, 'Agente')]
            
        elif self.user_logado and self.user_logado.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO]:
            self.fields.pop('is_system_admin', None)

        else:
            # Demais usuários não alteram privilégios, papel ou núcleo
            if 'user_permissions' in self.fields:
                 self.fields.pop('user_permissions')
            if 'is_system_admin' in self.fields:
                 self.fields.pop('is_system_admin')
            if 'papel' in self.fields:
                self.fields['papel'].disabled = True
            if 'nucleo' in self.fields:
                self.fields['nucleo'].disabled = True

        from .permissions import pode_delegar, nivel
        if 'user_permissions' in self.fields:
            if not pode_delegar(self.user_logado, self.instance):
                self.fields.pop('user_permissions')
            else:
                from django.contrib.auth.models import Permission
                permitidas = self.user_logado.get_all_permissions()
                ids = [p.pk for p in Permission.objects.select_related('content_type')
                       if f'{p.content_type.app_label}.{p.codename}' in permitidas]
                self.fields['user_permissions'].queryset = self.fields['user_permissions'].queryset.filter(pk__in=ids)
                self.fields['user_permissions'].help_text = 'Conceda apenas privilégios que você possui. Permissões fora da sua autoridade são preservadas.'
        if self.user_logado and self.instance != self.user_logado:
            self.fields['papel'].choices = [(v, label) for v, label in UserRole.choices
                if {UserRole.GERENTE: 4, UserRole.GERENTE_ADJUNTO: 3,
                    UserRole.CHEFE_NUCLEO: 2, UserRole.AGENTE: 1}[v] < nivel(self.user_logado)]

    def clean_user_permissions(self):
        from .permissions import pode_delegar
        if not pode_delegar(self.user_logado, self.instance):
            raise ValidationError('Não é permitido delegar privilégios a este usuário.')
        selecionadas = self.cleaned_data['user_permissions']
        permitidas = self.fields['user_permissions'].queryset
        preservadas = self.instance.user_permissions.exclude(pk__in=permitidas)
        return selecionadas | preservadas

    def clean(self):
        cleaned_data = super().clean()
        matricula = cleaned_data.get('matricula')
        
        # Campo desabilitado pode não ser enviado; mantém a matrícula atual
        if not matricula and self.instance.pk:
            cleaned_data['matricula'] = self.instance.matricula
            matricula = self.instance.matricula
            
        if not matricula:
             raise ValidationError("Matrícula é obrigatória.")


        # Regras de papel e núcleo são validadas em User.clean().
        return cleaned_data


ROTULOS_ADMIN = {'nome_demo': 'Nome', 'email_demo': 'E-mail'}
AJUDA_ADMIN = {'matricula': 'Identificador usado para entrar no sistema.'}


class UserAdminCreateForm(UserCreateForm):
    """Cadastro pelo Django Admin, com as regras do cadastro no sistema."""

    class Meta(UserCreateForm.Meta):
        labels = ROTULOS_ADMIN
        help_texts = AJUDA_ADMIN


class UserAdminChangeForm(UserChangeForm):
    """Edição pelo Django Admin; as regras de negócio vêm de User.clean()."""

    class Meta(UserChangeForm.Meta):
        model = User
        field_classes = {}
        labels = ROTULOS_ADMIN
        help_texts = AJUDA_ADMIN
