from parsing.patterns import (
    RE_CODIGO_OPCAO,
    RE_LINHA_BOVESPA,
    RE_RODAPE,
    RE_STRIKE,
    RE_TIPO_OPERACAO,
)


def _eh_linha_bovespa(linha: str) -> bool:
    return (
        RE_LINHA_BOVESPA.search(linha) is not None
        and RE_TIPO_OPERACAO.search(linha) is not None
    )


def _eh_rodape(linha: str) -> bool:
    return bool(RE_RODAPE.match(linha.strip()))


def _eh_especificacao(linha: str) -> bool:
    texto = linha.strip()
    if not texto or texto.startswith("(*)") or _eh_rodape(texto):
        return False
    if "BOVESPA" in texto:
        return False
    return (
        "OPCAO DE" in texto
        or " PN" in texto
        or RE_CODIGO_OPCAO.search(texto) is not None
        or RE_STRIKE.search(texto) is not None
    )


def agrupar_linhas_negocios(linhas: list[str]) -> list[str]:
    """Junta linhas multi-linha de opções em uma única string para parsing."""
    agrupadas: list[str] = []

    for indice, linha in enumerate(linhas):
        if not _eh_linha_bovespa(linha):
            continue

        partes: list[str] = []
        if indice > 0 and _eh_especificacao(linhas[indice - 1]):
            partes.append(linhas[indice - 1].strip())
        partes.append(linha.strip())

        if indice + 1 < len(linhas):
            proxima = linhas[indice + 1].strip()
            if (
                RE_STRIKE.search(proxima)
                and not _eh_rodape(proxima)
                and not _eh_linha_bovespa(proxima)
            ):
                partes.append(proxima)

        agrupadas.append(" ".join(partes))

    return agrupadas
