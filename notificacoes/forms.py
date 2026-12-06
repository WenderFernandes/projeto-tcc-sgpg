from django import forms
from .models import PreferenciasNotificacao

class PreferenciasNotificacaoForm(forms.ModelForm):
    """Formulário para editar preferências de notificação"""
    
    class Meta:
        model = PreferenciasNotificacao
        exclude = ['usuario', 'created_at', 'updated_at']
        widgets = {
            'notificar_tarefas': forms.CheckboxInput(attrs={'class': 'form-check-input', 'role': 'switch'}),
            'notificar_comentarios': forms.CheckboxInput(attrs={'class': 'form-check-input', 'role': 'switch'}),
            'notificar_nucleo': forms.CheckboxInput(attrs={'class': 'form-check-input', 'role': 'switch'}),
            'notificar_sistema': forms.CheckboxInput(attrs={'class': 'form-check-input', 'role': 'switch'}),
            
            'notificar_tarefa_atribuida': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'notificar_prazo_proximo': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'notificar_tarefa_atrasada': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            
            'email_notificacoes': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'email_resumo_diario': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            
            'notificacoes_por_pagina': forms.Select(attrs={'class': 'form-control'}),
        }
