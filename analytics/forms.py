"""
Forms do app Analytics.

Contém formulários para filtros de relatórios e configurações.
"""

from django import forms
from .constants import PeriodoAnalise


class FiltroRelatorioForm(forms.Form):
    """Formulário para filtrar relatórios por período"""
    
    periodo = forms.ChoiceField(
        choices=PeriodoAnalise.CHOICES,
        initial=PeriodoAnalise.ESTE_MES,
        label="Período",
        widget=forms.Select(attrs={
            'class': 'form-select',
            'onchange': 'toggleDateInputs(this.value)'
        })
    )
    
    data_inicio = forms.DateField(
        required=False,
        label="Data Início",
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control'
        })
    )
    
    data_fim = forms.DateField(
        required=False,
        label="Data Fim",
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control'
        })
    )
    
    def clean(self):
        cleaned_data = super().clean()
        periodo = cleaned_data.get('periodo')
        data_inicio = cleaned_data.get('data_inicio')
        data_fim = cleaned_data.get('data_fim')
        
        # Se período é personalizado, ambas as datas são obrigatórias
        if periodo == PeriodoAnalise.PERSONALIZADO:
            if not data_inicio or not data_fim:
                raise forms.ValidationError(
                    'Para período personalizado, ambas as datas são obrigatórias.'
                )
            
            if data_inicio > data_fim:
                raise forms.ValidationError(
                    'Data início não pode ser maior que data fim.'
                )
        
        return cleaned_data
