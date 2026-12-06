from django.db import models
from django.utils import timezone

class NotificacaoManager(models.Manager):
    """Manager customizado para queries comuns de notificações"""
    
    def nao_lidas(self, usuario):
        """Retorna notificações não lidas do usuário"""
        return self.filter(usuario=usuario, lida=False)
    
    def lidas(self, usuario):
        """Retorna notificações lidas do usuário"""
        return self.filter(usuario=usuario, lida=True)
    
    def por_categoria(self, usuario, categoria):
        """Retorna notificações de uma categoria específica"""
        return self.filter(usuario=usuario, categoria=categoria)
    
    def recentes(self, usuario, dias=7):
        """Retorna notificações dos últimos N dias"""
        data_limite = timezone.now() - timezone.timedelta(days=dias)
        return self.filter(usuario=usuario, created_at__gte=data_limite)
    
    def marcar_como_lidas(self, usuario, ids):
        """Marca as notificações informadas como lidas"""
        return self.filter(usuario=usuario, pk__in=ids, lida=False).update(
            lida=True,
            lida_em=timezone.now()
        )

    def excluir_por_ids(self, usuario, ids):
        """Exclui as notificações informadas do usuário"""
        return self.filter(usuario=usuario, pk__in=ids).delete()

    def limpar_antigas(self, dias=90):
        """Remove notificações lidas antigas (para manutenção)"""
        data_limite = timezone.now() - timezone.timedelta(days=dias)
        return self.filter(
            lida=True,
            lida_em__lt=data_limite
        ).delete()
