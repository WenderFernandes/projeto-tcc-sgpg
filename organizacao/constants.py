"""Constantes e regras do núcleo especial da Gerência."""

NUCLEO_GERENCIA_NOME = "Gerência"

def is_nucleo_gerencia(nucleo):
    """Indica se o núcleo é a Gerência, sem diferenciar maiúsculas."""
    if not nucleo:
        return False
    return nucleo.nome.strip().lower() == NUCLEO_GERENCIA_NOME.lower()
