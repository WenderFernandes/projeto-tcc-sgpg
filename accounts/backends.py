from django.contrib.auth.backends import ModelBackend

class LocalDemoBackend(ModelBackend):
    """Autenticação local, preservando a autorização do administrador."""
    def get_all_permissions(self, user_obj, obj=None):
        from .permissions import permissoes_do_papel
        perms = super().get_all_permissions(user_obj, obj)
        if obj is None and user_obj.is_authenticated and user_obj.is_active:
            return perms | permissoes_do_papel(user_obj)
        return perms

    def has_perm(self, user_obj, perm, obj=None):
        if user_obj.is_active and user_obj.is_system_admin:
            return True
        return super().has_perm(user_obj, perm, obj)

    def has_module_perms(self, user_obj, app_label):
        if user_obj.is_active and user_obj.is_system_admin:
            return True
        return super().has_module_perms(user_obj, app_label)
