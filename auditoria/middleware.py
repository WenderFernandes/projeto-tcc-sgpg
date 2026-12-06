"""
Middleware que registra automaticamente ações de consulta (GET)
nas principais views do sistema.
"""
import re
import logging

logger = logging.getLogger("auditoria")

# Padrões de URL que representam "consultas" relevantes (listagens e detalhes)
# Não registrar recursos estáticos, API calls internas, modais, etc.
_CONSULTA_PATTERNS = [
    # Tarefas (listagens apenas - detalhes são registrados diretamente nas views)
    (re.compile(r"^/tarefas/$"), "tarefas", "Consultou listagem de todas as tarefas"),
    (re.compile(r"^/tarefas/minhas/$"), "tarefas", "Consultou suas tarefas"),
    (re.compile(r"^/tarefas/relatorio/"), "tarefas", "Consultou relatório de produtividade"),
    (re.compile(r"^/categorias/$"), "categorias", "Consultou listagem de categorias"),
    (re.compile(r"^/usuarios/$"), "accounts", "Consultou listagem de usuários"),
    (re.compile(r"^/nucleos/$"), "organizacao", "Consultou listagem de núcleos"),
    (re.compile(r"^/auditoria/$"), "sistema", "Consultou registros de auditoria"),
]

# Prefixos a IGNORAR completamente (estáticos, admin, API interna)
_IGNORE_PREFIXES = (
    "/static/",
    "/media/",
    "/admin/",
    "/favicon",
    "/api/",
    "/analytics/api/",
    "/notificacoes/api/",
)


class AuditoriaMiddleware:
    """
    Middleware que intercepta requisições GET relevantes e
    registra consultas no log de auditoria.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # Registrar apenas GET bem-sucedidos de usuários autenticados
        if (
            request.method == "GET"
            and response.status_code == 200
            and hasattr(request, "user")
            and request.user.is_authenticated
            and not any(request.path.startswith(p) for p in _IGNORE_PREFIXES)
        ):
            self._registrar_consulta(request)

        return response

    def _registrar_consulta(self, request):
        """Verifica se o path corresponde a um padrão relevante e registra."""
        try:
            for pattern, modulo, descricao in _CONSULTA_PATTERNS:
                match = pattern.match(request.path)
                if match:
                    from .utils import registrar_acao
                    from .models import AcaoAuditoria
                    
                    # Ignora parâmetros de paginação e ordenação padrão
                    query_params = {k: v for k, v in request.GET.items() if k not in ('page', 'sort', 'direction') and v.strip()}
                    
                    kwargs = match.groupdict()
                    pk = kwargs.get("pk")
                    
                    if query_params:
                        acao = AcaoAuditoria.CONSULTA
                        desc = f"{descricao.replace('Consultou', 'Pesquisou em')} (Filtros: {', '.join(f'{k}={v}' for k, v in query_params.items())})"
                        dados_extras = {"parametros": query_params}
                        if pk: dados_extras["pk"] = pk
                    else:
                        acao = AcaoAuditoria.ACESSO
                        desc = descricao.replace('Consultou', 'Acessou')
                        if pk:
                            desc += f" (ID: {pk})"
                        dados_extras = {"pk": pk} if pk else None

                    registrar_acao(
                        request=request,
                        acao=acao,
                        modulo=modulo,
                        descricao=desc,
                        dados_extras=dados_extras
                    )
                    break
        except Exception as exc:
            logger.error(f"AuditoriaMiddleware error: {exc}", exc_info=True)
