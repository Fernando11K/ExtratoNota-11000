import logging

from model.operacao import Operacao
from parsing.decimal_utils import converte_decimal, normaliza_string_decimal
from parsing.patterns import (
    RE_ATIVO,
    RE_CODIGO_OPCAO,
    RE_QUANTIDADE,
    RE_STRIKE,
    RE_TIPO_OPERACAO,
    RE_TRECHO_BOVESPA,
    RE_VALOR_MONETARIO,
)

log = logging.getLogger(__name__)


class NegocioParser:
    def parse(self, linha: str, data_pregao: str) -> Operacao | None:
        match_bovespa = RE_TRECHO_BOVESPA.search(linha)
        if match_bovespa is None:
            return None

        trecho_bovespa = match_bovespa.group()

        match_tipo = RE_TIPO_OPERACAO.search(trecho_bovespa)
        match_quantidade = RE_QUANTIDADE.search(trecho_bovespa)
        if not match_tipo or not match_quantidade:
            log.warning(
                "Linha ignorada (pregão %s): %s",
                data_pregao,
                linha.strip(),
            )
            return None

        match_opcao = RE_CODIGO_OPCAO.search(linha)
        match_ativo = RE_ATIVO.search(linha)
        if match_opcao:
            ativo = match_opcao.group(1)
        elif match_ativo:
            ativo = match_ativo.group(1) or match_ativo.group(2) or match_ativo.group(3)
        else:
            log.warning(
                "Linha ignorada (pregão %s): %s",
                data_pregao,
                linha.strip(),
            )
            return None

        valores = RE_VALOR_MONETARIO.findall(trecho_bovespa)
        if not valores:
            log.warning(
                "Linha ignorada (pregão %s): %s",
                data_pregao,
                linha.strip(),
            )
            return None

        valor = converte_decimal(
            normaliza_string_decimal(valores[-2] if len(valores) >= 2 else valores[-1]),
        )

        strike = None
        match_strike = RE_STRIKE.search(linha)
        if match_strike:
            bruto = next(grupo for grupo in match_strike.groups() if grupo)
            strike = converte_decimal(normaliza_string_decimal(bruto))

        return Operacao.from_codigo(
            data_pregao,
            match_tipo.group(1),
            ativo,
            int(match_quantidade.group(1)),
            valor,
            strike,
        )
