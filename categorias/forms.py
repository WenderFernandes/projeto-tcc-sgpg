from django import forms
from .models import CategoriaTarefa


class CategoriaTarefaForm(forms.ModelForm):
    """
    Formulário para criação e edição de categorias de tarefas.
    """
    
    class Meta:
        model = CategoriaTarefa
        fields = ["nome", "descricao", "cor", "ativo"]
        widgets = {
            "nome": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Ex: Análise Documental"
            }),
            "descricao": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "Descrição detalhada da categoria..."
            }),
            "cor": forms.TextInput(attrs={
                "class": "form-control",
                "type": "color",
                "style": "height: 45px;"
            }),
            "ativo": forms.CheckboxInput(attrs={
                "class": "form-check-input"
            }),
        }
        labels = {
            "nome": "Nome da Categoria",
            "descricao": "Descrição",
            "cor": "Cor de Identificação",
            "ativo": "Categoria Ativa"
        }
        help_texts = {
            "nome": "Nome único para identificar a categoria.",
            "descricao": "Opcional. Descreva o propósito desta categoria.",
            "cor": "Escolha uma cor para identificação visual.",
            "ativo": "Desmarque para desativar esta categoria."
        }
    
    def clean_nome(self):
        """
        Valida o nome da categoria.
        """
        nome = self.cleaned_data.get("nome", "").strip()
        
        if not nome:
            raise forms.ValidationError("O nome da categoria é obrigatório.")
        
        # Unicidade sem diferenciar maiúsculas, ignorando a própria instância
        qs = CategoriaTarefa.objects.filter(nome__iexact=nome)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        
        if qs.exists():
            raise forms.ValidationError("Já existe uma categoria com este nome.")
        
        return nome

