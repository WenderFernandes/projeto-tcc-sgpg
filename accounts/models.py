from django.db import models
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.core.exceptions import ValidationError
from django.utils import timezone
from organizacao.constants import NUCLEO_GERENCIA_NOME

class UserRole(models.TextChoices):
    GERENTE = "GERENTE", "Gerente da Gerência"
    GERENTE_ADJUNTO = "GERENTE_ADJUNTO", "Gerente Adjunto"
    CHEFE_NUCLEO = "CHEFE_NUCLEO", "Chefe de Núcleo"
    AGENTE = "AGENTE", "Agente"

class UserManager(BaseUserManager):
    def create_user(self, matricula, password=None, **extra_fields):
        if not matricula:
            raise ValueError('A matrícula é obrigatória para criar um usuário.')
        
        user = self.model(matricula=matricula, **extra_fields)
        
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
            
        user.save(using=self._db)
        return user

    def create_superuser(self, matricula, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)
        extra_fields.setdefault('ativo', True)
        extra_fields.setdefault('is_system_admin', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser precisa ter is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser precisa ter is_superuser=True.')

        return self.create_user(matricula, password, **extra_fields)

class User(AbstractBaseUser, PermissionsMixin):
    """Usuário do SGPG, identificado pela matrícula. Nome e e-mail são locais."""
    
    nome_demo = models.CharField("Nome fictício", max_length=150, blank=True)
    email_demo = models.EmailField("E-mail fictício", blank=True)

    # Identificador de login, no lugar de username
    matricula = models.CharField(
        "Matrícula",
        max_length=50,
        unique=True,
        help_text="Matrícula funcional (chave de ligação com BD_Usuario). Para superuser local, pode ser 'root' ou similar.",
    )
    
    id_fonte_externa = models.CharField(
        "ID da fonte externa",
        max_length=100,
        blank=True,
        null=True,
    )
    
    nucleo = models.ForeignKey(
        "organizacao.Nucleo",
        verbose_name="Núcleo",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="usuarios",
    )
    
    papel = models.CharField(
        "Papel",
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.AGENTE,
    )
    
    is_active = models.BooleanField("Ativo (Django)", default=True)
    is_staff = models.BooleanField("Acesso ao Admin", default=False)
    
    ativo = models.BooleanField(
        "Ativo no SGPG",
        default=True, 
        help_text="Define se o usuário pode acessar o SGPG funcionalmente."
    )
    
    is_system_admin = models.BooleanField(
        "Administrador do Sistema",
        default=False,
    )
    
    date_joined = models.DateTimeField("Data de Cadastro", default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = 'matricula'
    REQUIRED_FIELDS = [] # Matricula e password já são exigidos por padrão no create_superuser

    class Meta:
        verbose_name = "Usuário"
        verbose_name_plural = "Usuários"
        indexes = [
            models.Index(fields=['papel'], name='user_papel_idx'),
            models.Index(fields=['nucleo'], name='user_nucleo_idx'),
        ]

    def __str__(self):
        nome = self.get_full_name()
        if nome:
            return f"{nome} ({self.matricula})"
        return self.matricula

    # Propriedade para compatibilidade com código que espera .username
    @property
    def username(self):
        return self.matricula

    
    def get_nome_local(self):
        return self.nome_demo or None

    def get_email_local(self):
        return self.email_demo or None

    def get_full_name(self):
        nome_bd = self.get_nome_local()
        return nome_bd if nome_bd else self.matricula

    def get_short_name(self):
        nome_bd = self.get_nome_local()
        if nome_bd:
            return nome_bd.split()[0]
        return self.matricula

    @property
    def email(self):
        return self.get_email_local() or ""
    
    @property
    def first_name(self):
        return self.get_short_name()
    
    @property
    def last_name(self):
        nome = self.get_full_name()
        if nome and " " in nome:
            return " ".join(nome.split()[1:])
        return ""

    def get_foto_url(self):
        return None

    @property
    def foto_url(self):
        return self.get_foto_url()

    
    def get_papel_display(self):
        """Retorna descrição legível do papel do usuário."""
        return dict(UserRole.choices).get(self.papel, self.papel)
    
    def tem_papel_superior_ou_igual_a(self, papel_referencia):
        """
        Indica se o papel é igual ou superior ao de referência.

        Hierarquia: GERENTE > GERENTE_ADJUNTO > CHEFE_NUCLEO > AGENTE.
        """
        hierarquia = {
            UserRole.GERENTE: 4,
            UserRole.GERENTE_ADJUNTO: 3,
            UserRole.CHEFE_NUCLEO: 2,
            UserRole.AGENTE: 1,
        }
        return hierarquia.get(self.papel, 0) >= hierarquia.get(papel_referencia, 0)
    
    @property
    def is_gerente(self):
        """Verifica se o usuário é Gerente."""
        return self.papel == UserRole.GERENTE
    
    @property
    def is_gerente_adjunto(self):
        """Verifica se o usuário é Gerente Adjunto."""
        return self.papel == UserRole.GERENTE_ADJUNTO
    
    @property
    def is_chefe_nucleo(self):
        """Verifica se o usuário é Chefe de Núcleo."""
        return self.papel == UserRole.CHEFE_NUCLEO
    
    @property
    def is_agente(self):
        """Verifica se o usuário é Agente."""
        return self.papel == UserRole.AGENTE
    
    @property
    def is_gestor(self):
        """Verifica se o usuário tem papel de gestão (Gerente, Adjunto ou Chefe)."""
        return self.papel in [UserRole.GERENTE, UserRole.GERENTE_ADJUNTO, UserRole.CHEFE_NUCLEO]


    def clean(self):
        erros = {}
        # Superusuários dispensam as validações de negócio
        if self.is_superuser:
            return

        # Estas regras ficam somente aqui: os ModelForms já chamam clean(),
        # e repeti-las nos formulários duplica as mensagens na tela.
        if self.nucleo is None:
            erros["nucleo"] = "Todo usuário deve estar vinculado a um núcleo."
        else:
            na_gerencia = self.nucleo.nome.strip().lower() == NUCLEO_GERENCIA_NOME.lower()

            # Gerente e Adjunto: na Gerência, um ativo por papel
            if self.papel in (UserRole.GERENTE, UserRole.GERENTE_ADJUNTO):
                if not na_gerencia:
                    erros["nucleo"] = f"Gerente e Gerente Adjunto devem pertencer ao núcleo '{NUCLEO_GERENCIA_NOME}'."
                elif User.objects.filter(
                    nucleo=self.nucleo, papel=self.papel, ativo=True
                ).exclude(pk=self.pk).exists():
                    titulo = "Gerente" if self.papel == UserRole.GERENTE else "Gerente Adjunto"
                    erros["papel"] = f"Já existe um {titulo} ativo na {NUCLEO_GERENCIA_NOME}."

            elif self.papel == UserRole.CHEFE_NUCLEO and na_gerencia:
                erros["nucleo"] = f"{NUCLEO_GERENCIA_NOME} não tem Chefe de Núcleo."

            # Um único Chefe de Núcleo por núcleo
            elif self.papel == UserRole.CHEFE_NUCLEO:
                # Import local para evitar ciclo
                from organizacao.models import Nucleo
                
                outro_chefe = User.objects.filter(
                    nucleo=self.nucleo,
                    papel=UserRole.CHEFE_NUCLEO,
                    ativo=True
                ).exclude(pk=self.pk).first()
                
                if outro_chefe:
                    nome_chefe = outro_chefe.get_full_name() or outro_chefe.matricula
                    erros["papel"] = (
                        f"O núcleo '{self.nucleo.nome}' já possui um Chefe de Núcleo: {nome_chefe}. "
                        f"Cada núcleo pode ter apenas um chefe ativo."
                    )
                
                # Usuário ainda não salvo não chefia núcleo algum e não pode ser usado no filtro.
                outro_nucleo_chefiado = None
                if self.pk:
                    outro_nucleo_chefiado = Nucleo.objects.filter(
                        chefe=self
                    ).exclude(pk=self.nucleo.pk).first()

                if outro_nucleo_chefiado:
                    erros["nucleo"] = (
                        f"{self.get_full_name()} já é Chefe do núcleo '{outro_nucleo_chefiado.nome}'. "
                        f"Um usuário não pode ser chefe de múltiplos núcleos."
                    )

        if erros:
            raise ValidationError(erros)
