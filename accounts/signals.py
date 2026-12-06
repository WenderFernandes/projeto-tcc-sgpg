# Sincroniza User.papel com Nucleo.chefe. Na Gerência, apenas o Gerente é chefe.

import logging
from django.db.models.signals import post_save, pre_save, pre_delete
from django.dispatch import receiver
from accounts.models import User, UserRole
from organizacao.constants import is_nucleo_gerencia

logger = logging.getLogger(__name__)


@receiver(pre_save, sender=User)
def validar_dados_usuario(sender, instance, **kwargs):
    """Aplica o papel padrão e alinha is_active ao campo ativo (exceto superusuários)."""
    if instance.is_superuser:
        return
    
    if not instance.papel:
        instance.papel = UserRole.AGENTE
    
    # 'ativo' é o campo principal do SGPG; is_active o acompanha
    if instance.ativo and not instance.is_active:
        instance.is_active = True
    elif not instance.ativo and instance.is_active:
        instance.is_active = False


@receiver(post_save, sender=User)
def sincronizar_chefe_nucleo(sender, instance, created, **kwargs):
    """
    Mantém Nucleo.chefe coerente com o papel e o núcleo do usuário.

    Na Gerência, apenas o Gerente é chefe: o Adjunto não assume a chefia
    e não pode haver Chefe de Núcleo.
    """
    # Evita recursão quando apenas 'papel' ou 'chefe' são salvos
    update_fields = kwargs.get('update_fields')
    if update_fields and update_fields == {'papel'}:
        return
    if update_fields and update_fields == {'chefe'}:
        return
    
    # Permite suprimir o signal em uma instância
    if getattr(instance, '_skip_signal', False):
        return
    
    # Import local para evitar ciclo
    from organizacao.models import Nucleo
    
    # Gerente da Gerência
    if instance.papel == UserRole.GERENTE:
        if instance.nucleo and is_nucleo_gerencia(instance.nucleo):
            nucleo = instance.nucleo
            
            gerente_existente = User.objects.filter(
                nucleo=nucleo,
                papel=UserRole.GERENTE,
                ativo=True
            ).exclude(pk=instance.pk).first()
            
            if not gerente_existente:
                if nucleo.chefe != instance:
                    # chefe é único: libera a chefia de outro núcleo antes de atribuir
                    Nucleo.objects.filter(chefe=instance).exclude(pk=nucleo.pk).update(chefe=None)
                    
                    nucleo.chefe = instance
                    nucleo.save(update_fields=['chefe'])
                    logger.info(f"Gerente {instance.username} definido como chefe do núcleo {nucleo.nome}")
            else:
                logger.warning(
                    f"Tentativa de definir {instance.username} como Gerente, "
                    f"mas {gerente_existente.username} já é Gerente do núcleo {nucleo.nome}"
                )
            
            return
    
    # Adjunto da Gerência não é chefe: perde qualquer chefia anterior
    # (da Gerência, se era Gerente, ou de outro núcleo, se era Chefe)
    if instance.papel == UserRole.GERENTE_ADJUNTO:
        if instance.nucleo and is_nucleo_gerencia(instance.nucleo):
            for nucleo_chefiado in Nucleo.objects.filter(chefe=instance):
                nucleo_chefiado.chefe = None
                nucleo_chefiado.save(update_fields=['chefe'])
                logger.info(f"Gerente Adjunto {instance.username} removido da chefia do núcleo {nucleo_chefiado.nome}")
            return
    
    # Chefe de Núcleo na Gerência deve ser barrado no formulário; aqui apenas se registra o erro
    if instance.papel == UserRole.CHEFE_NUCLEO:
        if instance.nucleo and is_nucleo_gerencia(instance.nucleo):
            logger.error(
                f"ERRO: Usuário {instance.username} está como CHEFE_NUCLEO no núcleo Gerência. "
                f"Isso não deveria ter passado pela validação do form!"
            )
            return
    
    # Chefe de Núcleo dos demais núcleos
    if instance.papel == UserRole.CHEFE_NUCLEO and instance.nucleo:
        nucleo = instance.nucleo
        
        # O chefe anterior não é rebaixado aqui; o conflito é tratado no formulário
        if nucleo.chefe and nucleo.chefe != instance:
            logger.warning(
                f"Núcleo {nucleo.nome} já tem um chefe ({nucleo.chefe.username}). "
                f"Tentativa de definir {instance.username} como novo chefe."
            )
        
        if nucleo.chefe != instance:
            # chefe é único: libera a chefia de outro núcleo antes de atribuir
            Nucleo.objects.filter(chefe=instance).exclude(pk=nucleo.pk).update(chefe=None)
            
            nucleo.chefe = instance
            nucleo.save(update_fields=['chefe'])
            logger.info(f"Chefe de Núcleo {instance.username} definido como chefe do núcleo {nucleo.nome}")
    
    # Quem deixou de ser chefe ou gerente perde a chefia
    elif instance.papel not in [UserRole.CHEFE_NUCLEO, UserRole.GERENTE]:
        try:
            nucleo_chefiado = Nucleo.objects.filter(chefe=instance).first()
            if nucleo_chefiado:
                # Na Gerência, o rebaixamento a Adjunto já foi tratado acima
                if is_nucleo_gerencia(nucleo_chefiado):
                    pass
                else:
                    nucleo_chefiado.chefe = None
                    nucleo_chefiado.save(update_fields=['chefe'])
                    logger.info(f"Usuário {instance.username} removido da chefia do núcleo {nucleo_chefiado.nome}")
        except Exception as e:
            logger.error(f"Erro ao remover chefe do núcleo: {e}", exc_info=True)


@receiver(pre_delete, sender=User)
def remover_chefe_ao_deletar_usuario(sender, instance, **kwargs):
    """Libera a chefia do núcleo antes de excluir o usuário."""
    from organizacao.models import Nucleo
    
    try:
        nucleo_chefiado = Nucleo.objects.filter(chefe=instance).first()
        if nucleo_chefiado:
            nucleo_chefiado.chefe = None
            nucleo_chefiado.save(update_fields=['chefe'])
            logger.info(f"Chefe {instance.username} removido do núcleo {nucleo_chefiado.nome} devido à exclusão do usuário")
    except Exception as e:
        logger.error(f"Erro ao remover chefe do núcleo durante exclusão de usuário: {e}", exc_info=True)
