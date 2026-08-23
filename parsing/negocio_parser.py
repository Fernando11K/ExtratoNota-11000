import logging

from model.operacao import Operacao
from parsing.decimal_utils import converte_decimal, normaliza_string_decimal
from parsing.patterns import (
    RE_ATIVO,
    RE_QUANTIDADE,
    RE_TIPO_OPERACAO,
    RE_VALORES_MONETARIOS,
)

log = logging.getLogger(__name__)


class NegocioParser:
    def parse(self, linha: str, data_pregao: str) -> Operacao | None:
        match_tipo = RE_TIPO_OPERACAO.search(linha)
        match_ativo = RE_ATIVO.search(linha)
        match_quantidade = RE_QUANTIDADE.search(linha)
        valores = RE_VALORES_MONETARIOS.findall(linha)

        if not all([match_tipo, match_ativo, match_quantidade, valores]):
            log.warning(
                "Linha ignorada (pregão %s): %s",
                data_pregao,
                linha.strip(),
            )
            return None

        ativo = match_ativo.group(1) or match_ativo.group(2)
        quantidade = int(match_quantidade.group(1))

        if len(valores) > 1:
            strike = converte_decimal(normaliza_string_decimal(valores[0]))
            valor = converte_decimal(normaliza_string_decimal(valores[1]))
        else:
            strike = None
            valor = converte_decimal(normaliza_string_decimal(valores[0]))

        return Operacao.from_codigo(
            data_pregao,
            match_tipo.group(1),
            ativo,
            quantidade,
            valor,
            strike,
        )
