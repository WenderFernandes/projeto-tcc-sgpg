from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .forms import UserAdminChangeForm, UserAdminCreateForm
from .models import User

@admin.register(User)
class CustomUserAdmin(BaseUserAdmin):
    """Admin do usuário customizado (AbstractBaseUser)."""
    # BaseUserAdmin pressupõe username; os atributos abaixo adaptam o Admin ao modelo.
    
    list_display = (
        "matricula",
        "get_full_name_display",
        "email_display",
        "papel",
        "nucleo",
        "ativo",
        "is_staff",
    )

    list_filter = (
        "papel",
        "nucleo",
        "is_system_admin",
        "ativo",
        "is_staff",
        "is_superuser",
    )

    search_fields = ("matricula",)

    ordering = ("matricula",)

    fieldsets = (
        (None, {"fields": ("matricula", "password")}),
        ("Identificação", {"fields": ("nome_demo", "email_demo", "id_fonte_externa")}),
        ("SGPG", {"fields": ("papel", "nucleo", "ativo", "is_system_admin")}),
        ("Permissões Técnicas", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
    )
    
    # Mesmas regras de papel e núcleo do cadastro no sistema; a senha é gravada com hash.
    add_form = UserAdminCreateForm
    form = UserAdminChangeForm

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": (
                "matricula",
                "nome_demo",
                "email_demo",
                "papel",
                "nucleo",
                "ativo",
                "is_system_admin",
                "password1", "password2"
            ),
        }),
    )

    readonly_fields = ("id_fonte_externa",)

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser and super().has_delete_permission(request, obj)

    @admin.display(description="Nome Completo")
    def get_full_name_display(self, obj):
        return obj.get_full_name()
    
    @admin.display(description="E-mail")
    def email_display(self, obj):
        return obj.email


from django.contrib.admin.models import LogEntry


@admin.register(LogEntry)
class LogEntryAdmin(admin.ModelAdmin):
    """
    Exibe os logs de auditoria do Django Admin (quem fez o que no sistema).
    """
    list_display = ("action_time", "user", "content_type", "object_repr", "action_flag", "change_message")
    list_filter = ("action_flag", "content_type", "action_time")
    search_fields = ("object_repr", "change_message", "user__matricula")
    date_hierarchy = "action_time"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


