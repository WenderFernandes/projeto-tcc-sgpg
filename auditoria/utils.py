"""
Funções utilitárias para registro de auditoria.
"""
import logging

logger = logging.getLogger("auditoria")


def _get_ip(request):
    """Extrai IP real considerando proxies/load balancers."""
    x_forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded:
        return x_forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def _get_usuario_texto(user):
    """Retorna texto identificador do usuário."""
    if not user or not user.is_authenticated:
        return "Anônimo"
    nome = user.get_full_name() if hasattr(user, "get_full_name") else ""
    matricula = getattr(user, "matricula", "") or str(user.pk)
    if nome:
        return f"{nome} ({matricula})"
    return matricula


def registrar_acao(
    request,
    acao,
    modulo,
    descricao,
    objeto=None,
    objeto_tipo="",
    objeto_id=None,
    objeto_repr="",
    dados_extras=None,
):
    """
    Registra uma ação de auditoria no banco de dados.

    Args:
        request: HttpRequest
        acao: str — um dos valores de AcaoAuditoria (ex: 'LOGIN', 'CRIACAO')
        modulo: str — um dos valores de ModuloAuditoria (ex: 'tarefas')
        descricao: str — descrição legível da ação
        objeto: instância do modelo afetado (opcional)
        objeto_tipo: str — nome do modelo (opcional, extraído do objeto se fornecido)
        objeto_id: int — ID do objeto (opcional, extraído do objeto se fornecido)
        objeto_repr: str — representação textual (opcional, extraído do objeto se fornecido)
        dados_extras: dict — dados adicionais (opcional)
    """
    try:
        from .models import RegistroAuditoria

        user = getattr(request, "user", None)
        autenticado = user and user.is_authenticated

        if objeto is not None:
            if not objeto_tipo:
                objeto_tipo = type(objeto).__name__
            if not objeto_id and hasattr(objeto, "pk"):
                objeto_id = objeto.pk
            if not objeto_repr:
                objeto_repr = str(objeto)[:500]

        RegistroAuditoria.objects.create(
            usuario=user if autenticado else None,
            usuario_texto=_get_usuario_texto(user) if autenticado else "Anônimo",
            ip=_get_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:500],
            sessao_id=request.session.session_key or "" if hasattr(request, "session") else "",
            modulo=modulo,
            acao=acao,
            descricao=descricao,
            objeto_tipo=objeto_tipo,
            objeto_id=objeto_id,
            objeto_repr=objeto_repr or "",
            dados_extras=dados_extras,
        )
    except Exception as exc:
        # Auditoria nunca deve quebrar o sistema principal
        logger.error(f"Falha ao registrar auditoria: {exc}", exc_info=True)


def registrar_mudancas(request, modulo, obj_antes, obj_depois, campos_ignorados=None):
    """
    Compara dois snapshots de um modelo e registra as diferenças como EDICAO.

    Args:
        request: HttpRequest
        modulo: str — módulo do sistema (ex: 'tarefas')
        obj_antes: instância do modelo ANTES da edição (deve ter sido carregada antes do save)
        obj_depois: instância do modelo APÓS o save
        campos_ignorados: lista de campos a ignorar (ex: ['_state', 'password'])
    """
    from .models import AcaoAuditoria

    _ignorar = set(campos_ignorados or []) | {
        '_state', 'password', 'last_login', 'data_hora', 'updated_at',
        'data_atualizacao', 'modificado_em',
    }

    mudancas = {}
    try:
        campos = [f.name for f in obj_depois._meta.get_fields()
                  if hasattr(f, 'column')]  # apenas campos concretos
        for campo in campos:
            if campo in _ignorar:
                continue
            try:
                antes = getattr(obj_antes, campo, None)
                depois = getattr(obj_depois, campo, None)

                # Resolver ForeignKey para representação legível
                try:
                    field_obj = obj_depois._meta.get_field(campo)
                    if hasattr(field_obj, 'related_model') and field_obj.related_model:
                        antes_id = antes
                        depois_id = depois
                        if antes_id:
                            try:
                                antes = field_obj.related_model.objects.get(pk=antes_id)
                            except Exception:
                                pass
                        if depois_id:
                            try:
                                depois = field_obj.related_model.objects.get(pk=depois_id)
                            except Exception:
                                pass
                except Exception:
                    pass

                antes_str = str(antes) if antes is not None else ""
                depois_str = str(depois) if depois is not None else ""

                if antes_str != depois_str:
                    mudancas[campo] = {"antes": antes_str, "depois": depois_str}
            except Exception:
                continue
    except Exception as exc:
        logger.warning(f"registrar_mudancas: erro ao comparar campos — {exc}")

    if mudancas:
        registrar_acao(
            request=request,
            acao=AcaoAuditoria.EDICAO,
            modulo=modulo,
            descricao=f"Editou {type(obj_depois).__name__}: {obj_depois}",
            objeto=obj_depois,
            dados_extras={"mudancas": mudancas},
        )
