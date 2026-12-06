from django import forms
from .models import Nucleo
from .constants import is_nucleo_gerencia, NUCLEO_GERENCIA_NOME


class NucleoForm(forms.ModelForm):
    """
    Formulário para criação e edição de núcleos.

    O chefe é definido automaticamente quando um usuário tem
    papel=CHEFE_NUCLEO neste núcleo.
    """
    
    class Meta:
        model = Nucleo
        fields = ['nome', 'sigla', 'descricao', 'ativo']  # 'chefe' é definido automaticamente a partir do papel do usuário
        widgets = {
            'nome': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: Núcleo de Análise'
            }),
            'sigla': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: NAN'
            }),
            'descricao': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Descrição das responsabilidades do núcleo',
                'rows': 4
            }),
            'ativo': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
        }
        labels = {
            'nome': 'Nome do Núcleo',
            'sigla': 'Sigla',
            'descricao': 'Descrição',
            'ativo': 'Núcleo Ativo',
        }
        help_texts = {
            'nome': 'Nome completo do núcleo (obrigatório).',
            'sigla': 'Sigla ou abreviação (opcional).',
            'descricao': 'Breve descrição das responsabilidades e funções do núcleo (opcional).',
            'ativo': 'Se desmarcado, o núcleo não aparecerá nas opções de seleção.',
        }
    
    def clean_nome(self):
        """
        Valida o nome do núcleo.
        """
        nome = self.cleaned_data.get('nome')
        
        if not nome:
            raise forms.ValidationError('O nome do núcleo é obrigatório.')
        
        # Nome único, ignorando o próprio núcleo na edição
        nucleo_existente = Nucleo.objects.filter(nome__iexact=nome)
        
        if self.instance.pk:
            nucleo_existente = nucleo_existente.exclude(pk=self.instance.pk)
        
        if nucleo_existente.exists():
            raise forms.ValidationError(
                f'Já existe um núcleo com o nome "{nome}". '
                f'Por favor, escolha um nome diferente.'
            )
        
        return nome
    
    def clean(self):
        """Validações gerais do formulário."""
        cleaned_data = super().clean()
        nome = cleaned_data.get('nome', '')
        ativo = cleaned_data.get('ativo', True)
        
        # O núcleo Gerência não pode ser desativado
        if self.instance.pk:
            # Objeto temporário para reutilizar is_nucleo_gerencia
            nucleo_temp = Nucleo(nome=nome)
            if is_nucleo_gerencia(nucleo_temp) and not ativo:
                raise forms.ValidationError({
                    'ativo': 
                        f'Não é possível desativar o núcleo "{NUCLEO_GERENCIA_NOME}". '
                        f'Este é um núcleo especial do sistema.'
                })
        
        return cleaned_data
